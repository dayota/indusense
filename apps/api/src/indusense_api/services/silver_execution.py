"""Exécutions Silver persistantes, publication transactionnelle et reprise idempotente."""
import logging
from uuid import UUID,uuid4

import sqlalchemy as sa

from indusense_ingestion.silver_engine import transform,safe,token
from indusense_ingestion.silver_contracts import digest,validate
from .. import catalog as db
from . import silver_v2 as service,silver_storage as store,model_database,execution_logs
from .workflow import locked_version,record

logger=logging.getLogger(__name__)


def enqueue(engine,version_id,revision):
    with engine.begin() as connection:
        version=locked_version(connection,version_id)
        if version['status']!='ingestion-silver':raise ValueError('Cette version n’est pas en préparation Silver')
        active=connection.scalar(sa.select(db.silver_executions.c.id).where(db.silver_executions.c.model_version_id==version_id,db.silver_executions.c.status.in_(['QUEUED','RUNNING'])))
        if active:return active
        prep=connection.execute(sa.select(db.silver_preparations).where(db.silver_preparations.c.model_version_id==version_id)).mappings().first()
        if not prep or prep['revision']!=revision or not prep['migration'] or prep['approved_hash']!=prep['migration']['hash']:raise ValueError('Contrat à jour et migration approuvée requis')
        if prep['state']!='draft':
            status=connection.scalar(sa.select(db.silver_executions.c.status).where(db.silver_executions.c.id==prep['current_run']))
            if status!='FAILED':return prep['current_run']
        run_id=uuid4()
        body={'revision':revision,'config_hash':prep['config_hash'],'analysis_hash':prep['analysis_hash'],'migration_hash':prep['approved_hash']}
        connection.execute(db.silver_executions.insert().values(id=run_id,model_version_id=version_id,status='QUEUED',phase='En attente',body=body))
        execution_logs.append(connection,version_id,'silver',run_id,'Préparation acceptée, en attente du worker.','QUEUED')
        connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==version_id).values(current_run=run_id))
        return run_id


def foreign_keys(config,results):
    changed=True
    while changed:
        changed=False
        for table in config['tables']:
            for relation in table['foreign_keys']:
                known={token([row['data'].get(key) for key in relation['references_columns']]) for row in results[relation['references_table']] if row['state']=='retained'}
                for row in results[table['name']]:
                    if row['state']!='retained':continue
                    values=[row['data'].get(key) for key in relation['columns']];absent=sum(value is None for value in values)
                    if absent and (relation['match']=='simple' or absent==len(values)):continue
                    if token(values) not in known:
                        row['state']='pending';row['errors'].append({'column':','.join(relation['columns']),'code':'foreign_key','message':'Référence absente du Silver retenu'})
                        changed=True


def build(engine,root,version_id,run_id,body,progress):
    version,bronze,_,prep,target=service.context(engine,version_id)
    schema=f"{version['number']}-silver"
    try:
        if prep['config_hash']!=body['config_hash'] or prep['revision']!=body['revision'] or prep['analysis_hash']!=body['analysis_hash'] or prep['approved_hash']!=body['migration_hash'] or service.plan(engine,version_id)['hash']!=body['migration_hash']:
            raise ValueError('La préparation a changé : nouvelle analyse et nouvelle approbation requises')
        progress('Vérification du Bronze scellé')
        catalog,manifest,records=service.sources(engine,version_id,read=True)
        if manifest!=prep['manifest']:raise ValueError('Les entrées Bronze ont changé depuis l’analyse')
        validate(prep['config'],{name:[column['target_name'] for column in columns] for name,columns in catalog.items()},root)
        if prep['analysis']['code_hash']!=service.code_fingerprint(root):raise ValueError('Le code de préparation a changé depuis l’analyse : nouvelle analyse et nouvelle revue requises')
        secrets=service.secret_values(prep['config'])
        if service.secret_fingerprints(secrets,version_id)!=prep['analysis']['secret_fingerprints']:raise ValueError('Un secret a changé depuis l’analyse : nouvelle analyse et nouvelle revue requises')
        seal=digest([body['config_hash'],manifest])
        progress('Application de la migration Silver approuvée')
        with target.begin() as connection:store.apply_migration(connection,prep['config'],schema)
        tech=store.technical(schema)
        with target.begin() as connection:
            receipt=connection.execute(sa.select(tech['receipt']).where(tech['receipt'].c.seal==seal)).mappings().first()
            if receipt is None:
                if connection.scalar(sa.select(sa.func.count()).select_from(tech['receipt'])):raise ValueError('Ce schéma Silver est scellé avec un autre contrat')
                progress('Conversions, dérivations et qualification des données')
                results=transform(prep['config'],records,secrets);metadata=sa.MetaData()
                tables={spec['name']:store.data_table(spec,metadata,schema) for spec in prep['config']['tables']}
                native={}
                for name,table in tables.items():
                    native[name]=store.native_rows(connection,table,results[name],run_id)
                    for row in results[name]:
                        if row['id'] in native[name]:row['data']={key:value for key,value in native[name][row['id']].items() if not key.startswith('_')}
                # Native types can canonicalize keys; conflicting rows must all be reviewed.
                for spec in prep['config']['tables']:
                    groups={}
                    for row in results[spec['name']]:
                        if row['state']=='retained':groups.setdefault(token([row['data'][key] for key in spec['primary_key']]),[]).append(row)
                    for group in groups.values():
                        if len(group)>1:
                            for row in group:row['state']='pending';row['errors'].append({'column':'','code':'conflict','message':'Conflit après conversion des types PostgreSQL'})
                foreign_keys(prep['config'],results)
                progress('Écriture des tables Silver et des registres')
                for name,table in tables.items():
                    accepted=[row for row in results[name] if row['state']=='retained']
                    for start in range(0,len(accepted),500):
                        chunk=accepted[start:start+500]
                        try:
                            with connection.begin_nested():connection.execute(table.insert(),[native[name][row['id']] for row in chunk])
                        except sa.exc.DBAPIError:
                            for row in chunk:
                                try:
                                    with connection.begin_nested():connection.execute(table.insert().values(**native[name][row['id']]))
                                except sa.exc.DBAPIError:
                                    row['state']='pending';row['errors'].append({'column':'','code':'insertion','message':'Insertion refusée par une contrainte PostgreSQL'})
                foreign_keys(prep['config'],results)
                for name,rows in results.items():
                    for start in range(0,len(rows),1000):
                        chunk=rows[start:start+1000]
                        connection.execute(tech['lineage'].insert(),[{'row_id':UUID(row['id']),'table_name':name,'sources':row['sources'],'state':row['state'],
                            'canonical_id':UUID(row['canonical_id']) if row.get('canonical_id') else None} for row in chunk])
                        pending=[row for row in chunk if row['state']=='pending']
                        if pending:
                            # Remove any child inserted before a parent failed a native constraint.
                            connection.execute(tables[name].delete().where(tables[name].c._row_id.in_([UUID(row['id']) for row in pending])))
                            connection.execute(tech['quarantine'].insert(),[{'row_id':UUID(row['id']),'table_name':name,'candidate':safe(row['data']),'errors':row['errors'],'state':'pending'} for row in pending])
                        changes=[{'id':uuid4(),'row_id':UUID(row['id']),'table_name':name,'changes':safe(row['changes'])} for row in chunk if row['changes']]
                        if changes:connection.execute(tech['transformations'].insert(),changes)
                connection.execute(sa.text('SET CONSTRAINTS ALL IMMEDIATE'))
                metrics=store.counts(connection,prep['config'],schema)
                if not all(item['reconciled'] for item in metrics.values()):raise ValueError('Volumes non réconciliés')
                connection.execute(tech['receipt'].insert().values(seal=seal,run_id=run_id,report={'metrics':metrics,'manifest':manifest,'config_hash':prep['config_hash']}))
        with engine.begin() as connection:
            connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==version_id).values(state='prepared',current_run=run_id))
        progress('Publication du rapport et du dictionnaire Silver')
        return service.publish_artifacts(engine,version_id,run_id,root)
    finally:target.dispose()


def run(engine,root,run_id):
    with engine.connect() as lock:
        if not lock.scalar(sa.text('SELECT pg_try_advisory_lock(hashtextextended(:id,0))'),{'id':'silver:'+str(run_id)}):return
        lock.commit()
        version_id=None
        try:
            with engine.connect() as connection:
                run=connection.execute(sa.select(db.silver_executions).where(db.silver_executions.c.id==run_id)).mappings().one()
            if run['status'] not in ('QUEUED','RUNNING'):return
            version_id=run['model_version_id']
            model_id=lock.scalar(sa.select(db.model_versions.c.model_id).where(db.model_versions.c.id==version_id))
            lock.execute(sa.text('SELECT pg_advisory_lock(hashtextextended(:id,0))'),{'id':'model:'+str(model_id)});lock.commit()
            def progress(phase):
                with engine.begin() as connection:
                    connection.execute(db.silver_executions.update().where(db.silver_executions.c.id==run_id).values(status='RUNNING',phase=phase))
                    execution_logs.append(connection,version_id,'silver',run_id,phase)
            try:
                progress('Vérification du contrat Silver')
                report=build(engine,root,version_id,run_id,run['body'],progress)
                with engine.begin() as connection:
                    connection.execute(db.silver_executions.update().where(db.silver_executions.c.id==run_id).values(status='REVIEW',phase='Préparation terminée — revue requise',report=safe(report),completed_at=sa.func.now(),error=None))
                    record(connection,version_id,'silver_prepared',{'run_id':str(run_id),'metrics':report['metrics']})
                    execution_logs.append(connection,version_id,'silver',run_id,'Préparation terminée — revue requise.','REVIEW')
            except Exception as error:
                logger.error('Silver execution %s failed (%s)',run_id,type(error).__name__)
                # SQL exceptions may include source parameters: only a generic diagnostic is public.
                with engine.begin() as connection:
                    connection.execute(db.silver_executions.update().where(db.silver_executions.c.id==run_id).values(status='FAILED',phase='Échec de préparation',error=str(error) if isinstance(error,ValueError) else 'Préparation interrompue. Vérifier le contrat, les secrets et l’intégrité du Bronze ; le rejeu conserve les décisions déjà enregistrées.',completed_at=sa.func.now()))
                    execution_logs.append(connection,version_id,'silver',run_id,'Échec de préparation — consulter le diagnostic de l’exécution.','FAILED')
            finally:
                try:model_database.synchronize(engine,version_id)
                finally:
                    lock.execute(sa.text('SELECT pg_advisory_unlock(hashtextextended(:id,0))'),{'id':'model:'+str(model_id)});lock.commit()
        finally:
            lock.execute(sa.text('SELECT pg_advisory_unlock(hashtextextended(:id,0))'),{'id':'silver:'+str(run_id)});lock.commit()


def resume(engine,root,executor):
    with engine.connect() as connection:ids=connection.scalars(sa.select(db.silver_executions.c.id).where(db.silver_executions.c.status.in_(['QUEUED','RUNNING']))).all()
    for run_id in ids:executor.submit(run,engine,root,run_id)
