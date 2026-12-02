"""Contrat, exploration et publication Gold depuis un Silver scellé."""
import copy
from datetime import datetime,timezone
import hashlib
import json
import shutil
from pathlib import Path
from uuid import UUID,uuid4
import sqlalchemy as sa
import yaml
from fastapi import HTTPException
from sqlalchemy.dialects.postgresql import insert
from indusense_ingestion import gold
from indusense_ingestion.silver_contracts import digest
from indusense_ingestion.silver_engine import safe
from .. import catalog as db
from . import silver_v2,bronze_storage,model_database,execution_logs,gold_storage as storage,gold_publication
from .workflow import locked_version,record
from .bronze_assessment import atomic


def context(engine,version_id):
    version,bronze,_,silver,target=silver_v2.context(engine,version_id);target.dispose()
    if not silver or silver['state']!='complete' or not silver['final_seal']:raise HTTPException(409,'Valider Silver avec son sceau final avant de préparer Gold')
    with engine.connect() as connection:prep=connection.execute(sa.select(db.gold_preparations).where(db.gold_preparations.c.model_version_id==version_id)).mappings().first()
    from indusense_ingestion.silver_privacy import output_columns
    catalog={table['name']:[column['target_name'] for column in output_columns(table)] for table in silver['config']['tables']}
    return dict(version),dict(bronze),silver,catalog,dict(prep) if prep else None


def guard(connection,version_id,*,draft=False):
    version=locked_version(connection,version_id)
    if version['status']!='ingestion-gold':raise HTTPException(409,'Gold est en consultation seule')
    if connection.scalar(sa.select(db.gold_executions.c.id).where(db.gold_executions.c.model_version_id==version_id,db.gold_executions.c.status.in_(['QUEUED','RUNNING']))):raise HTTPException(409,'Une exécution Gold est en cours')
    prep=connection.execute(sa.select(db.gold_preparations).where(db.gold_preparations.c.model_version_id==version_id)).mappings().first()
    if draft and prep and prep['state']!='draft':raise HTTPException(409,'Gold est créé : créer une nouvelle version du modèle pour changer sa recette')
    return version,prep


def fingerprint(root):
    from importlib.metadata import version
    from indusense_ingestion import silver_engine
    from . import gold_report
    files=[Path(gold.__file__),Path(__file__),Path(storage.__file__),Path(gold_publication.__file__),Path(root)/'config/schema/gold.v1.schema.json']
    files.extend([Path(silver_engine.__file__),Path(gold_report.__file__)])
    return digest({'files':{str(index):hashlib.sha256(path.read_bytes()).hexdigest() for index,path in enumerate(files)},'dependencies':{name:version(name) for name in ('pandas','pyarrow','scikit-learn','dvc','sqlalchemy')}})


def workspace(engine,version_id,root):
    version,bronze,silver,catalog,prep=context(engine,version_id)
    with engine.connect() as connection:runs=[dict(row) for row in connection.execute(sa.select(db.gold_executions).where(db.gold_executions.c.model_version_id==version_id).order_by(db.gold_executions.c.created_at.desc())).mappings()]
    result={**(prep or {'revision':0,'config':None,'state':'draft','analysis':None,'migration':None,'publication':None}),
        'version_id':str(version_id),'readonly':version['status']!='ingestion-gold' or version['read_only'],'sources':catalog,'proposal':gold.proposal(),
        'database_name':bronze['database_name'],'schema_name':f"{version['number']}-gold",'silver_seal':silver['final_seal'],'runs':[{key:value for key,value in run.items() if key!='body'} for run in runs]}
    if result['analysis']:result['analysis']={key:value for key,value in result['analysis'].items() if key!='labels'}
    result['can_validate']=result['state']=='prepared' and not result['readonly'] and bool(runs) and runs[0]['status']=='REVIEW' and bool(result['publication'])
    return safe(result)


def save_contract(engine,version_id,config,revision,root):
    _,bronze,_,catalog,_=context(engine,version_id);gold.validate(config,catalog,root)
    with engine.begin() as connection:
        version,prep=guard(connection,version_id,draft=True)
        if (prep['revision'] if prep else 0)!=revision:raise HTTPException(409,'Contrat modifié ; rechargez la préparation Gold')
        if prep and prep['config_hash']==digest(config):return workspace(engine,version_id,root)
        if prep and tuple(map(int,config['version'].split('.')))<=tuple(map(int,prep['config']['version'].split('.'))):raise ValueError('Augmenter la version sémantique du contrat Gold avant de sauvegarder une modification')
        directory=Path(root)/bronze['archive_directory'];text=yaml.safe_dump(config,allow_unicode=True,sort_keys=False)
        atomic(directory/'gold/contracts'/f'gold-{config["version"]}.yml',text)
        common=directory.parent/'_contracts/gold'
        from .local_contracts import version_key
        previous=list(common.glob('gold-*.yml')) if common.exists() else []
        if not previous or version_key(config['version'])>=max(version_key(path.stem.removeprefix('gold-')) for path in previous):
            atomic(common/f'gold-{config["version"]}.yml',text)
            for path in previous:
                if path.name!=f'gold-{config["version"]}.yml':path.unlink()
        values={'model_version_id':version_id,'revision':revision+1,'config':config,'config_hash':digest(config),'analysis':None,'analysis_hash':None,'migration':None,'approved_hash':None,'decisions':{}}
        connection.execute(insert(db.gold_preparations).values(**values).on_conflict_do_update(index_elements=['model_version_id'],set_={key:value for key,value in values.items() if key!='model_version_id'}))
        record(connection,version_id,'gold_contract_saved',{'revision':revision+1,'version':config['version']})
    return workspace(engine,version_id,root)


def preview(engine,version_id,root):
    _,bronze,_,catalog,prep=context(engine,version_id)
    if not prep:raise HTTPException(409,'Enregistrer le contrat Gold avant l’exploration')
    config=copy.deepcopy(prep['config']);blockers=gold.validate(config,catalog,root)
    _,_,_,seal,records=silver_v2.sealed_sources(engine,version_id)
    o=config['observations']
    if o['source_table'] not in catalog or o['entity_column'] not in catalog[o['source_table']] or o['time_column'] not in catalog[o['source_table']]:raise ValueError('Définir d’abord les observations')
    for spec in config['features']:
        if spec['source_table'] not in catalog or not {spec['column'],spec['entity_column'],spec['time_column']}<=set(catalog[spec['source_table']]):raise ValueError('Compléter les sources des features avant l’exploration')
    if blockers:config['target']['method']='';config['partitions']['mode']=''
    result=gold.compute(config,records,decisions=prep['decisions'])
    native_target=bronze_storage.version_engine(engine,bronze['database_name'])
    try:
        with native_target.begin() as connection:
            connection.execute(sa.text('SET TRANSACTION READ ONLY'))
            invalid=storage.preflight(connection,config,result)
        if invalid:blockers.append(f'{len(invalid)} observations incompatibles avec les types PostgreSQL déclarés ; corriger le contrat avant ingestion')
    finally:native_target.dispose()
    if not blockers:
        if result['metrics']['labels'].get('pending-review'):blockers.append('Résoudre les rapprochements de labels en attente de revue')
        if not all(result['metrics']['partitions'].values()):blockers.append('Chaque partition doit contenir des observations éligibles')
    labels=[{key:row.get(key) for key in ('id','entity','at','label','label_status','label_available_at','reason','events','evidence_hash')} for row in result['rows']]
    analysis={'hash':result['hash'],'metrics':result['metrics'],'rows':result['rows'][:100],'labels':labels,'exclusions':result['exclusions'],
        'blockers':blockers,'silver_seal':seal['hash'],'code_hash':fingerprint(root),'preprocessing':result['preprocessing'],'config_hash':prep['config_hash']}
    with engine.begin() as connection:
        _,current=guard(connection,version_id,draft=True)
        if current['revision']!=prep['revision'] or current['decisions']!=prep['decisions']:raise HTTPException(409,'La recette ou une décision a changé pendant l’analyse')
        connection.execute(db.gold_preparations.update().where(db.gold_preparations.c.model_version_id==version_id).values(analysis=safe(analysis),analysis_hash=digest(analysis),migration=None,approved_hash=None))
        atomic(Path(root)/bronze['archive_directory']/'gold/artifacts/analysis.json',json.dumps(safe(analysis),ensure_ascii=False,indent=2))
        record(connection,version_id,'gold_analyzed',{'metrics':result['metrics'],'blockers':blockers})
    return workspace(engine,version_id,root)


def labels(engine,version_id,status='all',offset=0,limit=20):
    *_,prep=context(engine,version_id)
    rows=(prep or {}).get('analysis') or {};rows=rows.get('labels',[])
    rows=[row for row in rows if status=='all' or row['label_status']==status]
    return {'rows':rows[offset:offset+limit],'total':len(rows)}


def decide(engine,version_id,row_id,action,reason,revision,analysis_hash,root):
    if action not in ('confirm','exclude') or not reason.strip():raise ValueError('Décision et justification obligatoires')
    with engine.begin() as connection:
        _,prep=guard(connection,version_id,draft=True)
        if not prep or prep['revision']!=revision or not prep['analysis'] or prep['analysis_hash']!=analysis_hash:raise HTTPException(409,'Recharger l’analyse Gold')
        row=next((row for row in prep['analysis']['labels'] if row['id']==str(row_id)),None)
        if row is None:raise HTTPException(404,'Observation inconnue')
        if action=='confirm' and row['label_status']!='pending-review':raise HTTPException(409,'Seul un rapprochement mûr et documenté peut être confirmé')
        decisions=dict(prep['decisions']);decisions[str(row_id)]={'action':action,'reason':reason,'evidence_hash':row['evidence_hash'],'at':datetime.now(timezone.utc).isoformat()}
        connection.execute(db.gold_preparations.update().where(db.gold_preparations.c.model_version_id==version_id).values(decisions=decisions,analysis_hash=None,migration=None,approved_hash=None))
        record(connection,version_id,'gold_label_reviewed',{'row_id':str(row_id),'action':action,'reason':reason})
    return preview(engine,version_id,root)


def plan(engine,version_id,root):
    version,_,silver,catalog,prep=context(engine,version_id)
    if not prep or not prep['analysis'] or not prep['analysis_hash'] or prep['analysis']['blockers']:raise HTTPException(409,'Compléter le contrat, analyser les données et résoudre les labels avant la migration')
    gold.validate(prep['config'],catalog,root,complete=True)
    if prep['analysis']['code_hash']!=fingerprint(root) or prep['analysis']['silver_seal']!=silver['final_seal']['hash']:raise HTTPException(409,'Sources ou code modifiés ; relancer l’analyse Gold')
    value={'schema':f"{version['number']}-gold",'sql':storage.sql(prep['config'],f"{version['number']}-gold"),'config_hash':prep['config_hash'],'analysis_hash':prep['analysis_hash'],'silver_seal':silver['final_seal']['hash']}
    return {**value,'hash':digest(value)}


def migration(engine,version_id,root,approved=None):
    value=plan(engine,version_id,root)
    with engine.begin() as connection:
        _,prep=guard(connection,version_id,draft=True)
        if approved is not None and (approved!=value['hash'] or prep['migration']!=value):raise HTTPException(409,'Migration modifiée : nouvelle revue requise')
        connection.execute(db.gold_preparations.update().where(db.gold_preparations.c.model_version_id==version_id).values(migration=value,approved_hash=approved))
    return value


def enqueue(engine,version_id,revision,root):
    with engine.begin() as connection:
        version=locked_version(connection,version_id)
        if version['status']!='ingestion-gold':raise HTTPException(409,'Cette version n’est pas en préparation Gold')
        active=connection.scalar(sa.select(db.gold_executions.c.id).where(db.gold_executions.c.model_version_id==version_id,db.gold_executions.c.status.in_(['QUEUED','RUNNING'])))
        if active:return active
        prep=connection.execute(sa.select(db.gold_preparations).where(db.gold_preparations.c.model_version_id==version_id)).mappings().first()
        if not prep or prep['revision']!=revision or not prep['migration'] or prep['approved_hash']!=prep['migration']['hash']:raise HTTPException(409,'Contrat analysé et migration approuvée requis')
        if prep['state']!='draft':
            previous=connection.scalar(sa.select(db.gold_executions.c.status).where(db.gold_executions.c.id==prep['current_run']))
            if previous!='FAILED':return prep['current_run']
        run_id=uuid4();body={'revision':revision,'plan_hash':prep['approved_hash'],'config_hash':prep['config_hash'],'analysis_hash':prep['analysis_hash']}
        connection.execute(db.gold_executions.insert().values(id=run_id,model_version_id=version_id,status='QUEUED',phase='En attente',body=body))
        connection.execute(db.gold_preparations.update().where(db.gold_preparations.c.model_version_id==version_id).values(current_run=run_id))
        execution_logs.append(connection,version_id,'gold',run_id,'Préparation Gold acceptée','QUEUED')
        return run_id


def run(engine,root,run_id):
    with engine.connect() as lock:
        if not lock.scalar(sa.text('SELECT pg_try_advisory_lock(hashtextextended(:key,0))'),{'key':'gold:'+str(run_id)}):return
        lock.commit();version_id=None;model_id=None
        try:
            with engine.connect() as connection:execution=connection.execute(sa.select(db.gold_executions).where(db.gold_executions.c.id==run_id)).mappings().one()
            if execution['status'] not in ('QUEUED','RUNNING'):return
            version_id=execution['model_version_id']
            model_id=lock.scalar(sa.select(db.model_versions.c.model_id).where(db.model_versions.c.id==version_id))
            lock.execute(sa.text('SELECT pg_advisory_lock(hashtextextended(:key,0))'),{'key':'model:'+str(model_id)});lock.commit()
            def progress(phase):
                with engine.begin() as connection:
                    connection.execute(db.gold_executions.update().where(db.gold_executions.c.id==run_id).values(status='RUNNING',phase=phase))
                    execution_logs.append(connection,version_id,'gold',run_id,phase)
            progress('Vérification du Silver et de la recette approuvée')
            version,bronze,_,_,prep=context(engine,version_id)
            if any(prep[key]!=execution['body'][key] for key in ('revision','config_hash','analysis_hash')) or plan(engine,version_id,root)['hash']!=execution['body']['plan_hash']:raise ValueError('La recette approuvée a changé')
            _,_,_,seal,sources=silver_v2.sealed_sources(engine,version_id)
            progress('Calcul des features causales, des labels et des partitions')
            result=gold.compute(prep['config'],sources,decisions=prep['decisions'])
            target=bronze_storage.version_engine(engine,bronze['database_name']);schema=f"{version['number']}-gold"
            try:
                with target.begin() as connection:
                    connection.execute(sa.text('SET TRANSACTION READ ONLY'))
                    if storage.preflight(connection,prep['config'],result):raise ValueError('Le typage natif Gold ne correspond plus au contrat')
                if result['hash']!=prep['analysis']['hash']:raise ValueError('Le résultat diffère de la simulation approuvée')
                progress('Application de la migration et ingestion Gold')
                with target.begin() as connection:storage.ensure_schema(connection,prep['config'],schema)
                with target.begin() as connection:
                    storage.write(connection,prep['config'],schema,result,execution['body']['plan_hash']);storage.verify(connection,prep['config'],schema)
            except Exception:
                with target.begin() as connection:
                    errors=storage.tables(prep['config'],schema)['ingestion_errors']
                    if sa.inspect(connection).has_table(errors.name,schema=schema):
                        for row in result['rows']:connection.execute(insert(errors).values(id=f'{run_id}:{row["id"]}',payload={'row_id':row['id'],'run_id':str(run_id),'message':'Insertion Gold annulée : vérifier les types et contraintes du contrat'}).on_conflict_do_nothing())
                raise
            finally:target.dispose()
            manifest={'version_id':str(version_id),'run_id':str(run_id),'silver_seal':seal,'config_hash':prep['config_hash'],'code_hash':prep['analysis']['code_hash'],'content_hash':result['hash'],'metrics':result['metrics'],'preprocessing':result['preprocessing']}
            progress('Export Parquet et versionnement DVC local')
            publication=gold_publication.publish(root,version['model_id'],version['number'],run_id,prep['config'],result['rows'],manifest)
            directory=Path(root)/bronze['archive_directory']/'gold/artifacts'/str(run_id)
            directory.mkdir(parents=True,exist_ok=True)
            publication['dvc_parquet_path']=publication['parquet_path']
            archive=directory/'gold.parquet'
            if archive.exists():
                if hashlib.sha256(archive.read_bytes()).hexdigest()!=publication['parquet_sha256']:raise ValueError('Archive Parquet existante avec une autre empreinte')
            else:
                temporary=directory/'gold.parquet.tmp';shutil.copyfile(Path(root)/publication['parquet_path'],temporary);temporary.replace(archive)
            publication['parquet_path']=str((directory/'gold.parquet').relative_to(root))
            for filename,value in [('manifest.json',manifest),('publication.json',publication),('partitions.json',{name:[row['id'] for row in result['rows'] if row['split']==name] for name in ('train','validation','test')}),('labels.json',[{key:row.get(key) for key in ('id','entity','at','label','label_status','reason','events','label_available_at')} for row in result['rows']]),('exclusions.json',result['exclusions'])]:atomic(directory/filename,json.dumps(safe(value),ensure_ascii=False,indent=2))
            from .gold_report import markdown
            atomic(directory/'dataset-card.md',markdown(prep['config'],result,manifest,publication))
            with engine.begin() as connection:
                connection.execute(db.gold_preparations.update().where(db.gold_preparations.c.model_version_id==version_id).values(state='prepared',publication=publication))
                connection.execute(db.gold_executions.update().where(db.gold_executions.c.id==run_id).values(status='REVIEW',phase='Gold ingéré — revue requise',report=manifest,completed_at=sa.func.now()))
                execution_logs.append(connection,version_id,'gold',run_id,'Gold ingéré, Parquet et DVC publiés','REVIEW')
                record(connection,version_id,'gold_prepared',{'run_id':str(run_id),'metrics':result['metrics']})
            model_database.synchronize(engine,version_id)
        except Exception as error:
            if version_id:
                with engine.begin() as connection:
                    connection.execute(db.gold_executions.update().where(db.gold_executions.c.id==run_id).values(status='FAILED',phase='Échec de préparation Gold',error=str(error) if isinstance(error,ValueError) else 'Traitement interrompu ; les sources restent conservées. Vérifier le diagnostic et relancer.',completed_at=sa.func.now()))
                    execution_logs.append(connection,version_id,'gold',run_id,'Préparation interrompue','FAILED')
        finally:
            if model_id:
                lock.execute(sa.text('SELECT pg_advisory_unlock(hashtextextended(:key,0))'),{'key':'model:'+str(model_id)});lock.commit()
            lock.execute(sa.text('SELECT pg_advisory_unlock(hashtextextended(:key,0))'),{'key':'gold:'+str(run_id)});lock.commit()


def validate_stage(engine,version_id,root):
    state=workspace(engine,version_id,root)
    if not state['can_validate']:raise HTTPException(409,'Ingestion Gold et publication Parquet/DVC réussies requises')
    with engine.begin() as connection:
        version,prep=guard(connection,version_id)
        if prep['state']!='prepared':raise HTTPException(409,'Gold déjà validé')
        _,bronze,_,_,_=context(engine,version_id);silver_v2.sealed_sources(engine,version_id)
        if prep['analysis']['code_hash']!=fingerprint(root):raise HTTPException(409,'Le code a changé : nouvelle version du modèle requise')
        target=bronze_storage.version_engine(engine,bronze['database_name'])
        try:
            with target.connect() as destination:
                _,receipt=storage.verify(destination,prep['config'],f"{version['number']}-gold")
                if receipt!=prep['approved_hash']:raise HTTPException(409,'Le sceau Gold ne correspond pas à la migration approuvée')
        finally:target.dispose()
        publication=prep['publication'];file=Path(root)/publication['parquet_path']
        if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=publication['parquet_sha256']:raise HTTPException(409,'Export Parquet absent ou modifié')
        gold_publication.verify(root,publication)
        connection.execute(db.gold_preparations.update().where(db.gold_preparations.c.model_version_id==version_id).values(state='complete'))
        connection.execute(db.gold_executions.update().where(db.gold_executions.c.id==prep['current_run']).values(status='SUCCESS'))
        connection.execute(db.model_versions.update().where(db.model_versions.c.id==version_id).values(status='training'))
        record(connection,version_id,'stage_validated',{'stage':'gold','run_id':str(prep['current_run'])});record(connection,version_id,'status_changed',{'from_status':'ingestion-gold','to_status':'training'})
    model_database.synchronize(engine,version_id)
    return workspace(engine,version_id,root)


def rows(engine,version_id,offset=0,limit=20):
    version,bronze,_,_,prep=context(engine,version_id)
    if not prep or prep['state']=='draft':return {'rows':[],'total':0}
    target=bronze_storage.version_engine(engine,bronze['database_name'])
    try:
        with target.connect() as connection:
            table=storage.tables(prep['config'],f"{version['number']}-gold")['dataset']
            return {'rows':safe([dict(row) for row in connection.execute(sa.select(table).order_by(table.c._entity,table.c._observed_at).offset(offset).limit(limit)).mappings()]),'total':connection.scalar(sa.select(sa.func.count()).select_from(table))}
    finally:target.dispose()
