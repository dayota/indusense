"""Contrat, diagnostic et publication relationnelle Silver dans la base du modèle."""
import copy
from contextlib import nullcontext
import hashlib
import hmac
import json
import os
from pathlib import Path
from uuid import UUID,uuid4

import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
import yaml

from indusense_ingestion.bronze_contracts import parse_contracts
from indusense_ingestion.silver_contracts import validate,digest
from indusense_ingestion.silver_engine import transform,safe,token,prepare_record,derived_values,qualify,joined
from indusense_ingestion.silver_analysis import analyze
from indusense_ingestion.silver_privacy import dropped,published,dropped_sources,decisions
from .. import catalog as db
from . import bronze_storage,model_database,silver_storage as store
from .workflow import locked_version,record


def code_fingerprint(root):
    from importlib.util import find_spec
    modules=('indusense_ingestion.silver_contracts','indusense_ingestion.silver_engine','indusense_ingestion.silver_analysis',
             'indusense_ingestion.operation_methods','indusense_ingestion.bronze_engine','indusense_ingestion.silver_privacy',
             'indusense_api.services.silver_v2','indusense_api.services.silver_storage','indusense_api.services.silver_execution')
    files={name:hashlib.sha256(Path(find_spec(name).origin).read_bytes()).hexdigest() for name in modules}
    files['schema']=hashlib.sha256((Path(root)/'config/schema/silver.v1.schema.json').read_bytes()).hexdigest()
    return digest(files)


def context(engine,version_id,*,control=None):
    with (engine.connect() if control is None else nullcontext(control)) as connection:
        version=connection.execute(sa.select(db.model_versions).where(db.model_versions.c.id==version_id)).mappings().first()
        if version is None:raise HTTPException(404,'Version inconnue')
        bronze=connection.execute(sa.select(db.preparations).where(db.preparations.c.model_version_id==version_id)).mappings().first()
        if not bronze or bronze['protocol']!=2 or bronze['state']!='complete':raise HTTPException(409,'Valider le dataset Bronze v2 avant Silver')
        files=connection.execute(sa.select(db.preparation_files.c.id,db.preparation_files.c.saved_yaml).where(db.preparation_files.c.model_version_id==version_id).order_by(db.preparation_files.c.created_at,db.preparation_files.c.id)).mappings().all()
        enrichment=connection.scalar(sa.select(db.bronze_assessments.c.enrichment).where(db.bronze_assessments.c.model_version_id==version_id)) or {}
        prep=connection.execute(sa.select(db.silver_preparations).where(db.silver_preparations.c.model_version_id==version_id)).mappings().first()
    configs=[config for file in files for config in (enrichment.get(str(file['id'])) or parse_contracts(file['saved_yaml']))]
    target=bronze_storage.version_engine(engine,bronze['database_name'])
    return version,bronze,configs,dict(prep) if prep else None,target


def guard(connection,version_id,*,draft=False):
    version=locked_version(connection,version_id)
    if version['status']!='ingestion-silver':raise HTTPException(409,'Cette préparation Silver est en consultation seule')
    if connection.scalar(sa.select(db.silver_executions.c.id).where(db.silver_executions.c.model_version_id==version_id,db.silver_executions.c.status.in_(['QUEUED','RUNNING']))):raise HTTPException(409,'Une préparation Silver est en cours')
    prep=connection.execute(sa.select(db.silver_preparations).where(db.silver_preparations.c.model_version_id==version_id)).mappings().first()
    if draft and prep and prep['state']!='draft':raise HTTPException(409,'La préparation est créée : nouvelle version du modèle requise pour modifier le contrat')
    return version,prep


def sources(engine,version_id,*,read=False,typed=False,control=None):
    version,bronze,configs,_,target=context(engine,version_id,control=control)
    schema=model_database.schema_for(bronze,version['number'])
    manifest={'version_id':str(version_id),'database':bronze['database_name'],'schema':schema,'tables':[]}
    catalog={};records={};content=hashlib.sha256()
    try:
        with target.connect() as connection:
            connection.execute(sa.text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
            for config in configs:
                name=config['target']['table'];table=sa.Table(name,sa.MetaData(),schema=schema,autoload_with=connection)
                catalog[name]=config['columns']
                manifest['tables'].append({'name':name,'rows':connection.scalar(sa.select(sa.func.count()).select_from(table)),'contract_hash':digest(config),
                    'batch_ids':sorted(str(value) for value in connection.scalars(sa.select(table.c._batch_id).distinct()))})
                if read:
                    data=[]
                    for row in connection.execute(sa.select(table).order_by(table.c._source_hash,table.c._row_number).execution_options(stream_results=True)).mappings():
                        raw={column['target_name']:row[column['target_name']+'_raw'] for column in config['columns']}
                        origin={'schema':schema,'table':name,'source_hash':row['_source_hash'],'row_number':row['_row_number'],'batch_id':str(row['_batch_id'])}
                        content.update(token([raw,origin]).encode())
                        item={'raw':raw,'sources':[origin]}
                        if typed:
                            item['data']={column['target_name']:safe(row[column['target_name']]) for column in config['columns']}
                            item['cast_errors']=row['_cast_errors']
                        data.append(item)
                    records[name]=data
            if read:manifest['content_hash']=content.hexdigest()
    finally:target.dispose()
    return catalog,manifest,records


def proposal(catalog):
    tables=[]
    for name,columns in catalog.items():
        tables.append({'name':name,'source_table':name,'justification':'','primary_key':[],
            'deduplication':{'method':'','compare_columns':[],'justification':''},'joins':[],'foreign_keys':[],'rules':[],'derived_columns':[],
            'columns':[{'source_name':column['target_name'],'target_name':column['target_name'],'type':column['type'],
                'silver_type':column['silver_type'],'nullable':column.get('nullable'), 'null_values':[],
                'unit':column.get('unit',''),'description':column.get('description',''),'justification':'',
                'conversion':{'method':'','parameters':{},'justification':''},'privacy':{'action':'','justification':''}} for column in columns]})
    return {'version':'1.0.0','kind':'SILVER','description':'','tables':tables,'excluded_columns':[]}


def secret_values(config):
    result={}
    for table in config['tables']:
        for column in table['columns']+table['derived_columns']:
            policy=column['privacy']
            if policy['action']=='hmac':
                reference=policy['secret_ref'];value=os.environ.get(reference,'')
                if not value.strip():raise ValueError(f'Secret serveur absent : {reference}. Aucun secret ne doit être saisi dans le contrat.')
                result[reference]=value.encode()
    return result


def secret_fingerprints(secrets,version_id):
    return {name:hmac.new(value,('indusense-silver-key-check:'+str(version_id)).encode(),hashlib.sha256).hexdigest() for name,value in secrets.items()}


def workspace(engine,version_id):
    version,bronze,configs,prep,target=context(engine,version_id);target.dispose()
    catalog,manifest,_=sources(engine,version_id)
    with engine.connect() as connection:
        runs=[{key:value for key,value in row.items() if key!='body'} for row in connection.execute(sa.select(db.silver_executions).where(db.silver_executions.c.model_version_id==version_id).order_by(db.silver_executions.c.created_at.desc())).mappings()]
        # A terminal run is committed after its preparation. Re-read the preparation so
        # a GET spanning that commit cannot show REVIEW with an earlier draft snapshot.
        current=connection.execute(sa.select(db.silver_preparations).where(db.silver_preparations.c.model_version_id==version_id)).mappings().first()
        if current:prep=dict(current)
    has_drops=bool(prep and prep['config'] and decisions(prep['config']))
    if has_drops:
        # Une ancienne tentative peut appartenir à un contrat antérieur sans drop.
        for run in runs:
            if (run['report'] or {}).get('config_hash')!=prep['config_hash']:
                run['report']=None
                if run.get('error'):run['error']='Ancienne tentative : diagnostic non repris dans les sorties du contrat courant.'
    result={**(prep or {'revision':0,'config':None,'state':'draft','analysis':None,'migration':None,'approved_hash':None}),
        'version_id':str(version_id),'schema_name':f"{version['number']}-silver",'database_name':bronze['database_name'],
        'readonly':version['status']!='ingestion-silver' or version['read_only'],'status':version['status'],
        'sources':catalog,'proposal':proposal(catalog),'manifest':manifest,'runs':runs,'metrics':{},'can_validate':False}
    result['bronze_declarations']={config['target']['table']:config.get('derived_columns',[]) for config in configs}
    with engine.connect() as connection:
        assessment=connection.execute(sa.select(db.bronze_assessments).where(db.bronze_assessments.c.model_version_id==version_id)).mappings().first()
        result['bronze_report']=assessment['analysis'] if assessment else None
        from .bronze_assessment import assessment_ready
        from .preparation import files_for
        ready=assessment_ready(assessment,files_for(connection,version_id,include_content=False),bronze)
    from .silver_prefill import enrich
    result['proposal'],result['bronze_prefill']=enrich(result['proposal'],configs,result['bronze_report'] or {},ready=ready,privacy_config=(prep or {}).get('config'))
    if has_drops:
        result['bronze_report']=None
        if (result.get('exploration') or {}).get('privacy_config_hash')!=prep['config_hash']:result['exploration']=None
        result['privacy_notice']='Les rapports Bronze restent consultables dans le palier Bronze. Ils ne sont pas incorporés aux sorties Silver de ce contrat.'
    if prep and prep['state']!='draft':
        target=bronze_storage.version_engine(engine,bronze['database_name'])
        try:
            with target.connect() as connection:
                result['metrics']=store.counts(connection,prep['config'],result['schema_name'])
            result['can_validate']=not result['readonly'] and all(item['pending']==0 and item['reconciled'] for item in result['metrics'].values()) and bool(runs) and runs[0]['status'] in ('REVIEW','SUCCESS')
        finally:target.dispose()
    return result


def save_contract(engine,version_id,config,revision,root,*,check=False):
    catalog,manifest,_=sources(engine,version_id)
    validate(config,{name:[column['target_name'] for column in columns] for name,columns in catalog.items()},root)
    if check:return {'valid':True,'config_hash':digest(config)}
    with engine.begin() as connection:
        version,prep=guard(connection,version_id,draft=True)
        if (prep['revision'] if prep else 0)!=revision:raise HTTPException(409,'Le contrat a changé : recharge la page')
        if prep and prep['config_hash']==digest(config):return workspace(engine,version_id)
        if prep and prep['config'] and tuple(map(int,config['version'].split('.')))<=tuple(map(int,prep['config']['version'].split('.'))):raise ValueError('Augmenter explicitement la version du contrat avant de sauvegarder une modification')
        from .source_archive import version_directory,checked_path
        directory=Path(version_directory(connection,version,root))
        from .local_contracts import write_yaml,version_key
        common=checked_path(root,str(directory.parent/'_contracts/silver'))
        connection.execute(sa.text('SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))'),{'key':'model-contracts:'+str(directory.parent)})
        if not prep or not prep['config']:
            from .silver_contract_editor import latest
            current=latest(root,str(directory))
            if current and version_key(config['version'])<version_key(current['config']['version']):
                raise ValueError('Seule la version la plus récente du contrat Silver peut être réutilisée ; créez une version supérieure pour la modifier')
        previous=[]
        if common.exists():
            for candidate in common.glob('silver-*.yml'):
                try:key=version_key(candidate.stem.removeprefix('silver-'))
                except ValueError:continue
                checked_path(root,str(candidate.relative_to(root)))
                previous.append((key,candidate))
        legacy=common/'silver.yml'
        if legacy.exists():
            checked_path(root,str(legacy.relative_to(root)))
            from .silver_contract_editor import read
            previous.append((version_key(read(legacy,root)['version']),legacy))
        promote=not previous or version_key(config['version'])>=max(key for key,_ in previous)
        destinations=[]
        for folder in ([directory/'silver/contracts',directory.parent/'_contracts/silver'] if promote else [directory/'silver/contracts']):
            destination=checked_path(root,str(folder))/f"silver-{config['version']}.yml"
            destinations.append(destination)
            if destination.exists():
                from .silver_contract_editor import read
                if read(destination,root,config['version'])!=config:raise ValueError('Cette version du contrat existe déjà avec un autre contenu')
        for destination in destinations:
            if not destination.exists():write_yaml(destination,config)
        if promote:
            for _,candidate in previous:
                if candidate.name!=f"silver-{config['version']}.yml":candidate.unlink()
        values={'model_version_id':version_id,'revision':revision+1,'config':config,'config_hash':digest(config),'manifest':manifest,
            'analysis':None,'analysis_hash':None,'migration':None,'approved_hash':None,'state':'draft'}
        if decisions(config):values.update(exploration=None,post_analysis=None,discussion=None,final_seal=None)
        statement=insert(db.silver_preparations).values(**values)
        connection.execute(statement.on_conflict_do_update(index_elements=['model_version_id'],set_={key:value for key,value in values.items() if key!='model_version_id'}))
        record(connection,version_id,'silver_contract_saved',{'revision':revision+1,'version':config['version'],'hash':digest(config)})
    return workspace(engine,version_id)


def explore_bronze(engine,version_id,options):
    """Diagnostic des valeurs déjà présentes en Bronze, sans politique Silver implicite."""
    from collections import Counter
    with engine.begin() as connection:
        _,prep=guard(connection,version_id,draft=True)
        hidden=dropped_sources(prep['config']) if prep and prep['config'] else set()
    catalog,manifest,records=sources(engine,version_id,read=True,typed=True)
    description={'tables':[]};results={}
    for name,columns in catalog.items():
        columns=[column for column in columns if (name,column['target_name']) not in hidden]
        kept={column['target_name'] for column in columns}
        description['tables'].append({'name':name,'columns':[
            {'target_name':column['target_name'],'type':column['type'],'privacy':{'action':'none'}}
            for column in columns],'derived_columns':[]})
        results[name]=[{'id':str(index),'data':{key:value for key,value in row['data'].items() if key in kept},'state':'retained','analysis_inputs':{key:value for key,value in row['raw'].items() if key in kept},'sources':row['sources'],
            'quality':{key:[{'was_missing':value is None}] for key,value in row['raw'].items() if key in kept},
            'errors':[{'column':key,'message':value,'code':'conversion'} for key,value in row['cast_errors'].items() if key in kept]}
            for index,row in enumerate(records[name])]
    report=analyze(description,results,options)
    for name,rows in records.items():
        counts=Counter(token({key:value for key,value in row['raw'].items() if (name,key) not in hidden}) for row in rows)
        report['tables'][name]['exact_duplicate_rows']=sum(count-1 for count in counts.values())
        for column,metric in report['tables'][name]['columns'].items():
            metric['empty_strings']=sum(row['raw'][column]=='' for row in rows)
    report.update(scope='bronze',manifest=manifest,options=options)
    if prep and prep['config']:report['privacy_config_hash']=prep['config_hash']
    with engine.begin() as connection:
        _,current=guard(connection,version_id,draft=True)
        if (current or {}).get('config_hash')!=(prep or {}).get('config_hash'):
            raise HTTPException(409,'Le contrat ou sa confidentialité a changé pendant l’exploration ; relancez l’analyse')
        values={'model_version_id':version_id,'exploration':report}
        connection.execute(insert(db.silver_preparations).values(**values).on_conflict_do_update(index_elements=['model_version_id'],set_={'exploration':report}))
    return report


def simulate(engine,version_id,options,root):
    version,bronze,_,prep,target=context(engine,version_id)
    if not prep or not prep['config']:target.dispose();raise HTTPException(409,'Sauvegarde le contrat Silver avant l’analyse')
    catalog,manifest,records=sources(engine,version_id,read=True)
    validate(prep['config'],{name:[column['target_name'] for column in columns] for name,columns in catalog.items()},root)
    secrets=secret_values(prep['config']);results=transform(prep['config'],records,secrets)
    # Source inputs are only used for diagnostic counts, never emitted in the report.
    for spec in prep['config']['tables']:
        for row,source in zip(results[spec['name']],joined(spec,records)):
            row['analysis_inputs']={column['target_name']:source['raw'].get(column['source_name']) for column in spec['columns'] if not dropped(column)}
    try:
        with target.begin() as connection:
            connection.execute(sa.text('SET TRANSACTION READ ONLY'))
            for spec in prep['config']['tables']:
                native=store.native_rows(connection,store.data_table(spec,sa.MetaData(),f"{version['number']}-silver"),results[spec['name']],UUID(int=0))
                for row in results[spec['name']]:
                    if row['id'] in native:row['data']={key:value for key,value in native[row['id']].items() if not key.startswith('_')}
    finally:target.dispose()
    report=analyze(published(prep['config']),results,options)
    report['manifest']=manifest;report['options']=options;report['code_hash']=code_fingerprint(root);report['secret_fingerprints']=secret_fingerprints(secrets,version_id)
    with engine.begin() as connection:
        _,current=guard(connection,version_id,draft=True)
        if current['config_hash']!=prep['config_hash']:raise HTTPException(409,'Le contrat a changé pendant l’analyse')
        connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==version_id).values(analysis=report,analysis_hash=digest(report),manifest=manifest,migration=None,approved_hash=None))
        record(connection,version_id,'silver_analyzed',{'hash':digest(report)})
    return report


def plan(engine,version_id):
    version,_,_,prep,target=context(engine,version_id);target.dispose()
    if not prep or not prep['config']:raise HTTPException(409,'Sauvegarde les contrats Silver de toutes les tables avant la migration')
    if not prep['analysis_hash']:raise HTTPException(409,'Exécute une analyse complète avant de générer la migration')
    schema=f"{version['number']}-silver";sql=store.sql_plan(prep['config'],schema)
    value={'schema':schema,'sql':sql,'config_hash':prep['config_hash'],'analysis_hash':prep['analysis_hash'],'manifest_hash':digest(prep['manifest'])}
    value['hash']=digest(value)
    return value


def migration(engine,version_id,*,approved=None):
    value=plan(engine,version_id)
    with engine.begin() as connection:
        _,prep=guard(connection,version_id,draft=True)
        if approved is not None:
            if approved!=value['hash'] or prep['migration']!=value:raise HTTPException(409,'Migration modifiée : nouvelle revue requise')
            connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==version_id).values(approved_hash=approved))
            record(connection,version_id,'silver_migration_approved',{'hash':approved})
        else:
            connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==version_id).values(migration=value,approved_hash=None))
    return value


def publish_artifacts(engine,version_id,run_id,root):
    version,bronze,_,prep,target=context(engine,version_id)
    try:
        with target.begin() as connection:
            connection.execute(sa.text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
            metrics=store.counts(connection,prep['config'],f"{version['number']}-silver")
            retained={}
            for spec in prep['config']['tables']:
                table=store.data_table(spec,sa.MetaData(),f"{version['number']}-silver")
                retained[spec['name']]=[{'id':str(row['_row_id']),'data':{key:value for key,value in row.items() if not key.startswith('_')},'state':'retained','errors':[],'quality':row['_quality']} for row in connection.execute(sa.select(table).order_by(*table.primary_key.columns)).mappings()]
                fingerprint=hashlib.sha256()
                for row in retained[spec['name']]:fingerprint.update(token([row['id'],row['data'],row['quality']]).encode())
                metrics[spec['name']]['output_hash']=fingerprint.hexdigest()
            after=analyze(published(prep['config']),retained,prep['analysis']['options'])
    finally:target.dispose()
    report={'run_id':str(run_id),'schema':f"{version['number']}-silver",'config_hash':prep['config_hash'],
        'manifest':prep['manifest'],'metrics':metrics,'code_hash':prep['analysis']['code_hash'],'analysis':prep['analysis'],'analysis_after':after,'transformations':published(prep['config']),
        'privacy_decisions':decisions(prep['config'])}
    directory=Path(root)/bronze['archive_directory']/'silver/artifacts'/str(run_id)
    directory.mkdir(parents=True,exist_ok=True)
    dictionary={'tables':published(prep['config'])['tables'],'transformations':published(prep['config'])['tables'],'privacy_decisions':decisions(prep['config']),'config_hash':prep['config_hash']}
    for name,value in (('report.json',report),('contract.yml',prep['config']),('manifest.json',prep['manifest']),('dictionary.json',dictionary)):
        path=directory/name;temporary=path.with_suffix(path.suffix+'.tmp')
        temporary.write_text(json.dumps(safe(value),ensure_ascii=False,indent=2,allow_nan=False) if name.endswith('.json') else yaml.safe_dump(value,allow_unicode=True,sort_keys=False),encoding='utf-8')
        temporary.replace(path)
        if name=='report.json':
            snapshot=directory/f'report-{digest(safe(value))}.json'
            if not snapshot.exists():snapshot.write_text(path.read_text(),encoding='utf-8')
    from .bronze_assessment import atomic
    lines=['# Rapport Silver',f'\nExécution : {run_id}',f'\nContrat : {prep["config_hash"]}',
           '\n| Table | Reçues | Retenues | Copies | En attente | Exclues |','| --- | ---: | ---: | ---: | ---: | ---: |']
    for name,metric in metrics.items():lines.append(f'| {name} | {metric["received"]} | {metric["retained"]} | {metric["copies"]} | {metric["pending"]} | {metric["excluded"]} |')
    lines.extend(['\nLes NULL expliqués et les observations suspectes ne sont pas automatiquement supprimés.','\nLes références aux sources, les transformations et les décisions sont conservées dans les registres du schéma Silver.'])
    atomic(directory/'report.md','\n'.join(lines)+'\n')
    return report


def schema_review(engine,version_id,table_name=None,offset=0,limit=20):
    version,_,_,prep,target=context(engine,version_id);schema=f"{version['number']}-silver"
    try:
        with target.begin() as connection:
            connection.execute(sa.text('SET TRANSACTION READ ONLY'))
            names=sa.inspect(connection).get_table_names(schema=schema)
            if table_name is not None:
                if table_name not in names:raise HTTPException(404,'Table Silver inconnue')
                table=sa.Table(table_name,sa.MetaData(),schema=schema,autoload_with=connection)
                records=connection.execute(sa.select(table).order_by(*table.primary_key.columns).offset(offset).limit(limit)).mappings()
                return {'rows':[safe({key:str(value) if isinstance(value,UUID) else value for key,value in row.items()}) for row in records]}
            return {'schema':schema,'tables':[{'name':name,'columns':[{'name':column['name'],'type':str(column['type'])} for column in sa.inspect(connection).get_columns(name,schema=schema)],
                'rows':connection.scalar(sa.select(sa.func.count()).select_from(sa.Table(name,sa.MetaData(),schema=schema,autoload_with=connection)))} for name in sorted(names)]}
    finally:target.dispose()


def quarantine(engine,version_id,offset=0,limit=20,state='pending'):
    version,_,_,prep,target=context(engine,version_id);schema=f"{version['number']}-silver"
    try:
        if not prep or prep['state']=='draft':return {'rows':[],'total':0}
        with target.connect() as connection:
            tech=store.technical(schema);table=tech['quarantine'];lineage=tech['lineage']
            condition=[] if state=='all' else [table.c.state==state]
            total=connection.scalar(sa.select(sa.func.count()).select_from(table).where(*condition))
            rows=connection.execute(sa.select(table,lineage.c.sources).join(lineage,lineage.c.row_id==table.c.row_id).where(*condition).order_by(table.c.table_name,table.c.row_id).offset(offset).limit(limit)).mappings()
            return {'rows':[safe({**dict(row),'row_id':str(row['row_id'])}) for row in rows],'total':total}
    finally:target.dispose()


def resolve(engine,version_id,row_id,action,reason,values,root):
    if action not in ('reintegrate','exclude') or not reason.strip():raise ValueError('Décision et justification obligatoires')
    with engine.begin() as control:
        _,prep=guard(control,version_id)
        if not prep or prep['state']!='prepared':raise HTTPException(409,'Préparation Silver requise')
        if prep['analysis']['code_hash']!=code_fingerprint(root):raise HTTPException(409,'Le code de préparation a changé : créer une nouvelle version du modèle')
        if prep['analysis']['secret_fingerprints']!=secret_fingerprints(secret_values(prep['config']),version_id):raise HTTPException(409,'Un secret a changé depuis l’analyse ; nouvelle version requise')
        version,_,_,_,target=context(engine,version_id);schema=f"{version['number']}-silver"
        try:
            with target.begin() as connection:
                tech=store.technical(schema);q=tech['quarantine'];lineage=tech['lineage']
                issue=connection.execute(sa.select(q,lineage.c.sources).join(lineage,lineage.c.row_id==q.c.row_id).where(q.c.row_id==row_id).with_for_update()).mappings().first()
                if issue is None:raise HTTPException(404,'Anomalie inconnue')
                if issue['state']!='pending':raise HTTPException(409,'Cette anomalie est déjà résolue')
                spec=next(item for item in prep['config']['tables'] if item['name']==issue['table_name'])
                candidate=issue['candidate'];changes=[]
                if action=='reintegrate':
                    _,manifest,records=sources(engine,version_id,read=True)
                    if manifest!=prep['manifest']:raise ValueError('Le Bronze source a changé')
                    allowed=set(column['source_name'] for column in spec['columns'] if not dropped(column))|set(key for join in spec['joins'] for key in join['left_columns'])
                    if not isinstance(values,dict) or values.keys()-allowed:raise ValueError('Corriger seulement les colonnes sources déclarées')
                    origin=issue['sources'][0]
                    original_record=next(item for item in records[spec['source_table']] if item['sources'][0]==origin)
                    original_context=joined(spec,{**records,spec['source_table']:[original_record]})[0]
                    for item in records[spec['source_table']]:
                        if item['sources'][0]==origin:item['raw'].update({key:value for key,value in values.items() if '.' not in key})
                    contexts=joined(spec,records)
                    source=next(item for item in contexts if item['sources'][0]==origin)
                    secrets=secret_values(prep['config']);row=prepare_record(spec,source,secrets,values)
                    peers=[prepare_record(spec,item,secrets) if item['sources'][0]!=origin else row for item in contexts]
                    derived_values(spec,peers,secrets);qualify(spec,peers)
                    if row['errors']:return {'resolved':False,'errors':row['errors']}
                    row['id']=str(row_id)
                    for column in spec['columns']:
                        if dropped(column):continue
                        original=original_context['raw'].get(column['source_name'])
                        was_missing=original is None or original in column['null_values']
                        markers=row['quality'].setdefault(column['target_name'],[])
                        for marker in markers:
                            if 'was_missing' in marker:
                                marker['was_missing']=was_missing
                                if not was_missing:marker['reason']='human_correction'
                        if was_missing and not any(marker.get('was_missing') for marker in markers):markers.append({'was_missing':True,'reason':'source_missing'})
                    row['state']='retained';table=store.data_table(spec,sa.MetaData(),schema)
                    native=store.native_rows(connection,table,[row],prep['current_run'])
                    if row['id'] not in native:return {'resolved':False,'errors':row['errors']}
                    candidate=safe({key:value for key,value in native[row['id']].items() if not key.startswith('_')})
                    try:
                        with connection.begin_nested():
                            connection.execute(table.insert().values(**native[row['id']]))
                            connection.execute(sa.text('SET CONSTRAINTS ALL IMMEDIATE'))
                    except sa.exc.DBAPIError:
                        return {'resolved':False,'errors':[{'column':'','message':'Clé déjà présente, référence absente ou contrainte native non respectée'}]}
                    changes=row['changes'];state='reintegrated'
                else:
                    state='excluded'
                    connection.execute(lineage.update().where(lineage.c.canonical_id==row_id).values(state='excluded'))
                connection.execute(q.update().where(q.c.row_id==row_id).values(state=state,candidate=candidate,reason=reason,resolved_at=sa.func.now()))
                lineage_values={'state':state}
                if action=='reintegrate':
                    lineage_values['sources']=row['sources']
                    if issue['sources']!=row['sources']:changes.append({'method':'JOIN_CONTEXT','old':issue['sources'],'new':row['sources'],'justification':reason})
                connection.execute(lineage.update().where(lineage.c.row_id==row_id).values(**lineage_values))
                connection.execute(tech['decisions'].insert().values(id=uuid4(),row_id=row_id,table_name=issue['table_name'],action=state,reason=reason,changes=safe(changes)))
                if changes:connection.execute(tech['transformations'].insert().values(id=uuid4(),row_id=row_id,table_name=issue['table_name'],changes=safe(changes)))
            record(control,version_id,'silver_row_resolved',{'row_id':str(row_id),'decision':state,'reason':reason})
        finally:target.dispose()
    report=publish_artifacts(engine,version_id,prep['current_run'],root)
    with engine.begin() as connection:connection.execute(db.silver_executions.update().where(db.silver_executions.c.id==prep['current_run']).values(report=safe(report)))
    model_database.synchronize(engine,version_id)
    return {'resolved':True,'state':state}


def validate_stage(engine,version_id,root):
    state=workspace(engine,version_id)
    if not state['can_validate']:raise HTTPException(409,'Résoudre toutes les erreurs et vérifier les rapports avant de valider Silver')
    with engine.begin() as connection:
        _,prep=guard(connection,version_id)
        if prep['state']!='prepared':raise HTTPException(409,'Silver est déjà validé')
        if prep['analysis']['code_hash']!=code_fingerprint(root):raise HTTPException(409,'Le code de préparation a changé : créer une nouvelle version du modèle')
        version,_,_,_,target=context(engine,version_id)
        try:
            with target.connect() as destination:
                schema=f"{version['number']}-silver"
                store.verify_schema(destination,prep['config'],schema)
                receipt=destination.scalar(sa.select(store.technical(schema)['receipt'].c.seal))
                if receipt!=digest([prep['config_hash'],prep['manifest']]):raise ValueError('Le sceau Silver ne correspond plus au contrat et aux entrées')
        finally:target.dispose()
        report=publish_artifacts(engine,version_id,prep['current_run'],root)
        if any(item['pending'] or not item['reconciled'] for item in report['metrics'].values()):raise HTTPException(409,'Contrôles de sortie non satisfaits')
        seal={'run_id':str(prep['current_run']),'config_hash':prep['config_hash'],'manifest':prep['manifest'],
              'outputs':{name:metric['output_hash'] for name,metric in report['metrics'].items()}}
        seal['hash']=digest(seal)
        from .bronze_assessment import atomic
        _,bronze,_,_,destination=context(engine,version_id);destination.dispose()
        atomic(Path(root)/bronze['archive_directory']/'silver/artifacts/final-seal.json',json.dumps(safe(seal),ensure_ascii=False,indent=2))
        connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==version_id).values(state='complete',final_seal=seal))
        connection.execute(db.silver_executions.update().where(db.silver_executions.c.id==prep['current_run']).values(status='SUCCESS',report=safe(report)))
        connection.execute(db.model_versions.update().where(db.model_versions.c.id==version_id).values(status='ingestion-gold'))
        record(connection,version_id,'stage_validated',{'stage':'silver','run_id':str(prep['current_run'])})
        record(connection,version_id,'status_changed',{'from_status':'ingestion-silver','to_status':'ingestion-gold'})
    model_database.synchronize(engine,version_id)
    from .silver_discussion import publish
    publish(engine,version_id,root)
    return workspace(engine,version_id)


def analyze_retained(engine,version_id,options,root):
    version,_,_,prep,target=context(engine,version_id)
    try:
        if not prep or prep['state']=='draft':raise HTTPException(409,'Charger Silver avant son analyse')
        if version['status']!='ingestion-silver':raise HTTPException(409,'Silver est en consultation seule')
        retained={}
        with target.connect() as connection:
            for spec in prep['config']['tables']:
                table=store.data_table(spec,sa.MetaData(),f"{version['number']}-silver")
                retained[spec['name']]=[{'id':str(row['_row_id']),'data':{key:value for key,value in row.items() if not key.startswith('_')},'quality':row['_quality'],'errors':[],'state':'retained'} for row in connection.execute(sa.select(table).order_by(*table.primary_key.columns)).mappings()]
        report=analyze(published(prep['config']),retained,options);report.update(options=options)
        report['content_hash']=digest(retained)
        with engine.begin() as connection:
            _,current=guard(connection,version_id)
            if current['current_run']!=prep['current_run']:raise HTTPException(409,'La préparation a changé')
            connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==version_id).values(post_analysis=report))
        from .silver_discussion import publish
        publish(engine,version_id,root)
        return report
    finally:target.dispose()


def sealed_sources(engine,version_id):
    version,bronze,_,prep,target=context(engine,version_id)
    try:
        if not prep or prep['state']!='complete' or not prep['final_seal']:raise HTTPException(409,'Valider Silver avec son sceau final avant Gold')
        records={};outputs={}
        with target.begin() as connection:
            connection.execute(sa.text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
            for spec in prep['config']['tables']:
                table=store.data_table(spec,sa.MetaData(),f"{version['number']}-silver")
                rows=[dict(row) for row in connection.execute(sa.select(table).order_by(*table.primary_key.columns)).mappings()]
                fingerprint=hashlib.sha256()
                for row in rows:fingerprint.update(token([str(row['_row_id']),{key:value for key,value in row.items() if not key.startswith('_')},row['_quality']]).encode())
                outputs[spec['name']]=fingerprint.hexdigest();records[spec['name']]=safe(rows)
        if outputs!=prep['final_seal']['outputs']:raise HTTPException(409,'Le contenu Silver ne correspond plus au sceau validé')
        return dict(version),dict(bronze),prep['config'],prep['final_seal'],records
    finally:target.dispose()


def export(engine,version_id,root):
    import tempfile,zipfile
    state=workspace(engine,version_id)
    if state['state']=='draft':raise HTTPException(409,'Préparer Silver avant de l’exporter')
    version,bronze,_,prep,target=context(engine,version_id)
    prefix=bronze['archive_directory']+'/silver'
    artifacts=prefix+'/artifacts/'+str(prep['current_run'])
    output=tempfile.SpooledTemporaryFile(max_size=8*1024*1024,mode='w+b')
    try:
        with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED) as archive,target.begin() as connection:
            connection.execute(sa.text('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY'))
            archive.writestr(prefix+f"/contracts/silver-{prep['config']['version']}.yml",yaml.safe_dump(prep['config'],allow_unicode=True,sort_keys=False))
            archive.writestr(artifacts+'/manifest.json',json.dumps(prep['manifest'],ensure_ascii=False,indent=2))
            archive.writestr(prefix+'/artifacts/migrations/'+prep['migration']['hash']+'.sql',prep['migration']['sql'])
            latest=state['runs'][0]['report'] if state['runs'] else {}
            archive.writestr(artifacts+'/report.json',json.dumps(safe(latest),ensure_ascii=False,indent=2))
            archive.writestr(artifacts+'/dictionary.json',json.dumps(published(prep['config'])['tables'],ensure_ascii=False,indent=2))
            archive.writestr(artifacts+'/runs.json',json.dumps(safe([{key:str(value) if isinstance(value,UUID) else value for key,value in row.items()} for row in state['runs']]),ensure_ascii=False,indent=2))
            schema=f"{version['number']}-silver"
            for name in sa.inspect(connection).get_table_names(schema=schema):
                table=sa.Table(name,sa.MetaData(),schema=schema,autoload_with=connection)
                with archive.open(artifacts+f'/tables/{name}.jsonl','w') as stream:
                    for row in connection.execute(sa.select(table).execution_options(stream_results=True)).mappings():
                        stream.write((json.dumps(safe({key:str(value) if isinstance(value,UUID) else value for key,value in row.items()}),ensure_ascii=False,allow_nan=False)+'\n').encode())
        output.seek(0);return output
    except Exception:
        output.close();raise
    finally:target.dispose()
