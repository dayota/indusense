"""Exports Parquet immuables et dépôt de données DVC séparé du code."""
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import re
from uuid import uuid4
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq
from indusense_ingestion.silver_engine import typed

def command(repo,*args):
    argv=[sys.executable,'-m','dvc',*args[1:]] if args[0]=='dvc' else list(args)
    # Compose peut utiliser un UID sans entrée passwd ; DVC interroge getpass.getuser().
    result=subprocess.run(argv,cwd=repo,text=True,capture_output=True,timeout=180,env={**os.environ,'DVC_NO_ANALYTICS':'1','DO_NOT_TRACK':'1','LOGNAME':'indusense-dataset-publisher'})
    if result.returncode:raise ValueError('Publication DVC/Git interrompue ; les données Gold restent conservées pour un rejeu')
    return result.stdout.strip()

def publish(root,model_id,number,run_id,config,rows,manifest):
    root=Path(root).resolve();store=(root/'datas/dvc-store').resolve()
    if not store.is_relative_to(root):raise ValueError('Réserve DVC hors du projet')
    store.mkdir(parents=True,exist_ok=True)
    repository=store/'repository';reserve=store/'reserve';repository.mkdir(exist_ok=True);reserve.mkdir(exist_ok=True)
    if repository==root or repository.is_symlink() or reserve.is_symlink() or (repository/'.git').is_symlink():raise ValueError('Dépôt de données DVC invalide')
    with (store/'publication.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if not (repository/'.git').exists():
            command(repository,'git','init','-b','datasets')
            command(repository,'git','config','user.name','InduSense dataset publisher')
            command(repository,'git','config','user.email','dataset-publisher@indusense.local')
            command(repository,'dvc','init')
            (repository/'.indusense-data-repository').write_text('Gold canonical artifacts\n')
        if not (repository/'.indusense-data-repository').exists():raise ValueError('Ce répertoire n’est pas un dépôt de données InduSense')
        command(repository,'dvc','remote','add','--local','-f','-d','reserve',str(reserve))
        folder=repository/'models'/str(model_id)/str(number)/str(run_id);folder.mkdir(parents=True,exist_ok=True)
        file=folder/'gold.parquet'
        records=[{**{spec['name']:typed(row['data'][spec['name']],{'type':spec['type'],'silver_type':spec['sql_type']}) for spec in config['features']},'_row_id':row['id'],'_entity':row['entity'],'_observed_at':pd.Timestamp(row['at']),
            '_label':row['label'],'_label_status':row['label_status'],'_split':row['split'],'_lineage':json.dumps(row['lineage'],ensure_ascii=False,sort_keys=True)} for row in rows]
        frame=pd.DataFrame(records)
        for spec in config['features']:
            if spec['type']=='NUMBER':frame[spec['name']]=pd.to_numeric(frame[spec['name']],errors='raise')
            if spec['type']=='INTEGER':frame[spec['name']]=pd.array(frame[spec['name']],dtype='Int64')
            if spec['type']=='BOOLEAN':frame[spec['name']]=pd.array(frame[spec['name']],dtype='boolean')
            if spec['type']=='TIMESTAMPTZ':frame[spec['name']]=pd.to_datetime(frame[spec['name']],utc=True)
        temporary=folder/(str(uuid4())+'.parquet');table=pa.Table.from_pandas(frame,preserve_index=False)
        for spec in config['features']:
            native=spec['sql_type'];kind={'SMALLINT':pa.int16(),'INT2':pa.int16(),'INTEGER':pa.int32(),'INT':pa.int32(),'INT4':pa.int32(),'BIGINT':pa.int64(),'INT8':pa.int64(),'REAL':pa.float32(),'FLOAT4':pa.float32(),'DOUBLE PRECISION':pa.float64(),'FLOAT8':pa.float64()}.get(native)
            decimal=re.fullmatch(r'(?:NUMERIC|DECIMAL)\(\s*(\d+)\s*,\s*(-?\d+)\s*\)',native)
            if decimal:kind=pa.decimal128(int(decimal[1]),int(decimal[2])) if int(decimal[1])<=38 else pa.decimal256(int(decimal[1]),int(decimal[2]))
            if kind is not None:
                index=table.schema.get_field_index(spec['name']);table=table.set_column(index,pa.field(spec['name'],kind),table.column(index).cast(kind,safe=True))
        pq.write_table(table,temporary)
        if not pq.read_table(temporary).equals(table):raise ValueError('La relecture Parquet diffère du dataset canonique')
        checksum=hashlib.sha256(temporary.read_bytes()).hexdigest()
        if file.exists() and hashlib.sha256(file.read_bytes()).hexdigest()!=checksum:raise ValueError('Export existant avec un contenu différent')
        temporary.replace(file)
        relative=file.relative_to(repository).as_posix();command(repository,'dvc','add',relative);command(repository,'dvc','push',relative+'.dvc')
        (folder/'manifest.json').write_text(json.dumps({**manifest,'parquet_sha256':checksum,'physical_schema':str(pq.read_schema(file))},ensure_ascii=False,indent=2))
        command(repository,'git','add','--','.dvc','.dvcignore','.indusense-data-repository',str(folder.relative_to(repository)))
        status=command(repository,'git','diff','--cached','--name-only')
        if status:command(repository,'git','commit','-m',f'Gold {model_id} version {number} run {run_id}')
        commit=command(repository,'git','rev-parse','HEAD');tag='gold-'+str(model_id)+'-'+str(number)+'-'+str(run_id)
        if not command(repository,'git','tag','--list',tag):command(repository,'git','tag',tag)
        pointer=Path(str(file)+'.dvc')
        return {'parquet_path':str(file.relative_to(root)),'parquet_sha256':checksum,'dvc_pointer':str(pointer.relative_to(root)),'dvc_pointer_sha256':hashlib.sha256(pointer.read_bytes()).hexdigest(),'git_commit':commit,'git_tag':tag,'reserve':str(reserve.relative_to(root))}

def verify(root,publication):
    import yaml
    root=Path(root).resolve();repo=root/'datas/dvc-store/repository';pointer=(root/publication['dvc_pointer']).resolve()
    if not pointer.is_relative_to(repo) or not pointer.is_file() or hashlib.sha256(pointer.read_bytes()).hexdigest()!=publication['dvc_pointer_sha256']:raise ValueError('Pointeur DVC absent ou modifié')
    commit=publication['git_commit'];tag=publication['git_tag']
    if not re.fullmatch('[a-f0-9]{40,64}',commit) or not re.fullmatch('gold-[a-f0-9-]+-[0-9]+-[a-f0-9-]+',tag):raise ValueError('Référence Git de données invalide')
    relative=pointer.relative_to(repo).as_posix()
    if command(repo,'git','rev-parse','refs/tags/'+tag)!=commit:raise ValueError('Tag de dataset modifié')
    if yaml.safe_load(command(repo,'git','show',commit+':'+relative))!=yaml.safe_load(pointer.read_text()):raise ValueError('La version Git ne correspond plus au pointeur DVC')
    if json.loads(command(repo,'dvc','status','--cloud','--json',relative)):raise ValueError('Les octets du dataset ne sont plus présents dans la réserve DVC')
