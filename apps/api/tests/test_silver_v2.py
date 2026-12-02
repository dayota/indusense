"""Parcours relationnel Silver sur PostgreSQL isolé, du contrat à la publication."""
import copy
import time
from uuid import UUID,uuid4

import sqlalchemy as sa

from test_bronze import PostgresWorkflowCase
from test_bronze_v2 import BronzeV2Tests
from indusense_api.services import bronze_storage as storage,silver_execution
from indusense_api import catalog as db


class SilverV2Tests(PostgresWorkflowCase):
    legacy_fixture=False
    def setUp(self):
        super().setUp()
        self.model_name='bronze_v2_test_'+uuid4().hex[:12]
        with self.engine.begin() as connection:
            connection.execute(db.models.update().where(db.models.c.id==UUID(self.model['id'])).values(name=self.model_name))
        self.base=f'/api/model-versions/{self.version}/bronze'
        self.target_name=storage.normalized_name(self.model_name)
        self.addCleanup(self.remove_target)
    remove_target=BronzeV2Tests.remove_target
    state=BronzeV2Tests.state
    stage=BronzeV2Tests.stage
    save=BronzeV2Tests.save
    create=BronzeV2Tests.create

    def bronze(self):
        self.stage();self.save();self.assertEqual(self.create().status_code,200)
        self.assertEqual(self.client.post(self.base+'/deep-analysis',json={}).status_code,200)
        self.assertEqual(self.client.post(self.base+'/validate').status_code,200)
        self.silver=f'/api/model-versions/{self.version}/silver/v2'

    def contract(self):
        state=self.client.get(self.silver).json();config=state['proposal']
        config['justification']='Mesures interprétables et traçables pour la maintenance'
        table=config['tables'][0];table['primary_key']=['id'];table['justification']='Une ligne par relevé identifié'
        table['deduplication']={'method':'exact-copies','compare_columns':['id','value'],'justification':'Les copies exactes du même identifiant représentent le même relevé'}
        for column in table['columns']:
            column.update(nullable=column['target_name']!='id',null_values=[''],justification='Conserver la mesure et sa provenance')
            column['conversion']={'method':'identity','parameters':{},'justification':'La source utilise le format déclaré'}
            column['privacy']={'action':'none','justification':'Mesure ou identifiant machine, sans opérateur'}
        return config

    def test_contract_files_follow_stage_layout_and_model_keeps_latest(self):
        self.bronze();config=self.contract()
        response=self.client.post(self.silver+'/contracts',json={'config':config,'revision':0})
        self.assertEqual(response.status_code,200,response.text)
        directory=self.root/self.state()['archive_directory']
        self.assertTrue((directory/'silver/contracts/silver-1.0.0.yml').is_file())
        config['version']='1.0.1';config['justification']+=' — précision'
        response=self.client.post(self.silver+'/contracts',json={'config':config,'revision':1})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(sorted(path.name for path in (directory.parent/'_contracts/silver').glob('*.yml')),['silver-1.0.1.yml'])
        self.assertEqual(len(list((directory/'silver/contracts').glob('*.yml'))),2)

    def test_bronze_prefill_is_evidence_based_without_overwriting_saved_contracts(self):
        self.bronze();state=self.client.get(self.silver).json()
        self.assertTrue(state['bronze_prefill']['ready'])
        table=state['proposal']['tables'][0];by_name={column['target_name']:column for column in table['columns']}
        self.assertEqual(by_name['id']['conversion']['method'],'identity')
        self.assertEqual(by_name['value']['conversion']['method'],'')  # incompatibilité réellement présente
        self.assertEqual(table['deduplication']['compare_columns'],['id','value'])
        self.assertEqual(table['primary_key'],[]);self.assertEqual(table['deduplication']['method'],'')
        self.assertTrue(all(column['privacy']['action']=='' for column in table['columns']))
        self.assertIsNone(by_name['id']['nullable'])  # absence de NULL ne définit pas NOT NULL
        self.assertEqual(state['bronze_prefill']['tables']['mesures']['columns']['value']['conversion_errors'],1)
        saved=self.contract();saved['tables'][0]['columns'][0]['description']='Description saisie manuellement'
        self.assertEqual(self.client.post(self.silver+'/contracts',json={'config':saved,'revision':0}).status_code,200)
        self.assertEqual(self.client.get(self.silver).json()['config'],saved)
        with self.engine.begin() as connection:connection.execute(db.bronze_assessments.update().where(db.bronze_assessments.c.model_version_id==UUID(self.version)).values(analysis_signature='obsolete'))
        stale=self.client.get(self.silver).json()
        self.assertFalse(stale['bronze_prefill']['ready']);self.assertEqual(stale['bronze_prefill']['tables'],{})
        self.assertEqual(stale['config'],saved)
        self.assertEqual(stale['proposal']['tables'][0]['columns'][0]['conversion']['method'],'')

    def test_final_seal_and_nonblocking_questions_survive_reconnection(self):
        from indusense_api.services import silver_v2
        self.bronze();state,_=self.prepare(self.contract())
        for issue in self.client.get(self.silver+'/quarantine').json()['rows']:
            self.assertEqual(self.client.post(self.silver+f"/quarantine/{issue['row_id']}/resolve",json={'action':'exclude','reason':'Valeur source non confirmée'}).status_code,200)
        options={'methods':[{'table':'mesures','column':'value','method':'missing-values','parameters':{'compare_columns':['id'],'null_markers':[],'max_examples':10},'group_by':[]}],'correlations':[]}
        response=self.client.post(self.silver+'/analysis/retained',json=options);self.assertEqual(response.status_code,200,response.text)
        self.assertIsNotNone(self.client.get(self.silver).json()['post_analysis'])
        response=self.client.get(self.silver+'/questions');self.assertEqual(response.status_code,200,response.text)
        questions=response.json();self.assertTrue(questions['report']['questions'])
        self.assertTrue(self.client.get(self.silver).json()['can_validate'])
        first=questions['report']['questions'][0]
        response=self.client.post(self.silver+'/questions/answers',json={'analysis_id':questions['report']['id'],'answers':[{'id':first['id'],'answer':'Absence expliquée par le métier','revision':0}]})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.get(self.silver+'/questions/export?format=md').status_code,200)
        response=self.client.post(self.silver+'/validate');self.assertEqual(response.status_code,200,response.text)
        self.assertTrue(response.json()['final_seal']['hash'])
        silver_v2.sealed_sources(self.engine,UUID(self.version))
        target=storage.version_engine(self.engine,self.target_name)
        try:
            with target.begin() as connection:connection.execute(sa.text('UPDATE "1-silver".mesures SET value=99'))
        finally:target.dispose()
        from fastapi import HTTPException
        with self.assertRaises(HTTPException):silver_v2.sealed_sources(self.engine,UUID(self.version))

    def prepare(self,config,options=None):
        response=self.client.post(self.silver+'/contracts',json={'config':config,'revision':0})
        self.assertEqual(response.status_code,200,response.text)
        if options is None:options={'methods':[{'table':'mesures','column':'value','method':'histogram','parameters':{'bins':4},'group_by':[],'justification':'Observer la distribution'}],'correlations':[]}
        response=self.client.post(self.silver+'/analysis',json=options)
        self.assertEqual(response.status_code,200,response.text)
        response=self.client.post(self.silver+'/migrations/generate');self.assertEqual(response.status_code,200,response.text)
        plan=response.json();self.assertIn('"1-silver"',plan['sql'])
        self.assertEqual(self.client.post(self.silver+'/migrations/approve',json={'hash':plan['hash']}).status_code,200)
        response=self.client.post(self.silver+'/executions',json={'revision':1});self.assertEqual(response.status_code,202,response.text)
        run_id=response.json()['id']
        return self.wait_run(run_id)

    def test_exploration_before_contract_does_not_unlock_migration(self):
        self.bronze()
        response=self.client.post(self.silver+'/analysis/bronze',json={'methods':[{
            'table':'mesures','column':'value','method':'histogram','parameters':{'bins':4},
            'group_by':[],'justification':'Observer Bronze pour définir le contrat'}],'correlations':[]})
        self.assertEqual(response.status_code,200,response.text)
        report=response.json()
        self.assertEqual(report['scope'],'bronze')
        self.assertEqual(report['tables']['mesures']['rows'],4)
        self.assertEqual(report['tables']['mesures']['exact_duplicate_rows'],1)
        self.assertEqual(report['tables']['mesures']['columns']['value']['conversion_errors'],1)
        self.assertEqual(report['tables']['mesures']['columns']['value']['empty_strings'],1)
        self.assertEqual(sum(bin['count'] for bin in report['methods'][0]['groups'][0]['bins']),2)
        missing=self.client.post(self.silver+'/analysis/bronze',json={'methods':[{
            'table':'mesures','column':'value','method':'missing-values',
            'parameters':{'compare_columns':['id'],'null_markers':[],'max_examples':10},'group_by':[]}],'correlations':[]})
        self.assertEqual(missing.status_code,200,missing.text)
        group=missing.json()['methods'][0]['groups'][0]
        self.assertEqual(group['affected_rows'],2)
        self.assertEqual(group['missing_columns'][0]['conversion_errors'],1)
        self.assertEqual(group['missing_columns'][0]['empty_strings'],1)
        self.assertEqual(group['missing_columns'][0]['nulls'],2)
        self.assertEqual(len(group['missing_examples']),2)
        self.assertTrue(group['missing_examples'][0]['sources'][0]['batch_id'])
        state=self.client.get(self.silver).json()
        self.assertIsNone(state['config']);self.assertIsNone(state['analysis'])
        self.assertEqual(self.client.post(self.silver+'/migrations/generate').status_code,409)
        self.assertEqual(self.client.post(self.silver+'/executions',json={'revision':1}).status_code,422)
        config=self.contract()
        self.assertEqual(self.client.post(self.silver+'/contracts',json={'config':config,'revision':0}).status_code,200)
        self.assertEqual(self.client.post(self.silver+'/migrations/generate').status_code,409)
        invalid={'methods':[{'table':'mesures','column':'unknown','method':'histogram',
            'parameters':{'bins':4},'group_by':[],'justification':'Contrôle'}],'correlations':[]}
        self.assertEqual(self.client.post(self.silver+'/analysis/bronze',json=invalid).status_code,422)

    def wait_run(self,run_id):
        deadline=time.monotonic()+20
        while time.monotonic()<deadline:
            state=self.client.get(self.silver).json()
            if state['runs'] and state['runs'][0]['status'] not in ('QUEUED','RUNNING'):return state,run_id
            time.sleep(.02)
        self.fail('Préparation non terminée')

    def test_contract_analysis_quarantine_correction_and_publication_preserve_bronze(self):
        self.bronze();config=self.contract()
        invalid=copy.deepcopy(config);invalid['tables'][0]['columns'][0]['privacy']['justification']=''
        self.assertEqual(self.client.post(self.silver+'/contracts',json={'config':invalid,'revision':0}).status_code,422)
        state,run_id=self.prepare(config,{'methods':[{'table':'mesures','column':'value','method':'missing-values',
            'parameters':{'compare_columns':['id'],'null_markers':[],'max_examples':10},'group_by':[]}],'correlations':[]})
        self.assertEqual(state['analysis']['methods'][0]['groups'][0]['affected_rows'],2)
        after=state['runs'][0]['report']['analysis_after']['methods'][0]['groups'][0]
        self.assertEqual(after['missing_columns'][0]['empty_strings'],1)
        self.assertEqual(state['runs'][0]['status'],'REVIEW',state['runs'])
        self.assertEqual(state['metrics']['mesures']['received'],4)
        self.assertEqual(state['metrics']['mesures']['copies'],1)
        self.assertEqual(state['metrics']['mesures']['pending'],1)
        self.assertFalse(state['can_validate'])
        self.assertEqual(self.client.post(self.silver+'/validate').status_code,409)
        issue=self.client.get(self.silver+'/quarantine').json()['rows'][0]
        invalid=self.client.post(self.silver+f"/quarantine/{issue['row_id']}/resolve",json={'action':'reintegrate','reason':'Correction vérifiée','values':{'value':'encore faux'}})
        self.assertFalse(invalid.json()['resolved'])
        fixed=self.client.post(self.silver+f"/quarantine/{issue['row_id']}/resolve",json={'action':'reintegrate','reason':'Valeur confirmée à la source','values':{'value':'3'}})
        self.assertEqual(fixed.status_code,200,fixed.text);self.assertTrue(fixed.json()['resolved'])
        self.assertEqual(self.client.get(self.silver).json()['metrics']['mesures']['retained'],3)
        response=self.client.post(self.silver+'/validate');self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['status'],'ingestion-gold')
        import io,zipfile
        response=self.client.get(self.silver+'/export');self.assertEqual(response.status_code,200,response.text if response.status_code!=200 else '')
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            prefix=self.state()['archive_directory']+'/silver/'
            self.assertTrue(all(name.startswith(prefix) for name in archive.namelist()))
            self.assertIn(prefix+'contracts/silver-1.0.0.yml',archive.namelist())
        self.assertEqual(self.client.post(self.silver+'/contracts',json={'config':config,'revision':1}).status_code,409)
        target=storage.version_engine(self.engine,self.target_name)
        try:
            with target.connect() as connection:
                self.assertEqual(connection.scalar(sa.text('SELECT value_raw FROM "1-bronze".mesures WHERE _row_number=2')),'abc')
                self.assertEqual(connection.scalar(sa.text('SELECT value FROM "1-silver".mesures WHERE id=\'002\'')),3)
                self.assertEqual(connection.scalar(sa.text('SELECT count(*) FROM "1-silver"._decisions')),1)
                self.assertEqual(connection.scalar(sa.text('SELECT metrics FROM versionning.model_versions'))['silver']['mesures']['retained'],3)
        finally:target.dispose()

    def test_relational_projection_foreign_keys_and_readonly_review(self):
        self.bronze();config=self.contract()
        parent=copy.deepcopy(config['tables'][0]);parent['name']='machines';parent['columns']=parent['columns'][:1]
        parent['rules']=[{'column':'id','method':'allowed','parameters':{'values':['001','003']},'action':'quarantine','justification':'Identifiants autorisés par le référentiel validé'}]
        config['tables'].insert(0,parent)
        child=config['tables'][1]
        child['foreign_keys']=[{'columns':['id'],'references_table':'machines','references_columns':['id'],'match':'full','on_missing':'quarantine','justification':'Chaque relevé doit désigner une machine connue'}]
        state,run_id=self.prepare(config)
        self.assertEqual(state['runs'][0]['status'],'REVIEW',state['runs'])
        self.assertEqual(state['metrics']['machines']['pending'],1)
        response=self.client.get(self.silver+'/tables');self.assertEqual(response.status_code,200,response.text)
        self.assertIn('_quarantine',[table['name'] for table in response.json()['tables']])
        self.assertEqual(self.client.get(self.silver+'/rows',params={'table':'versionning.model_versions'}).status_code,404)
        target=storage.version_engine(self.engine,self.target_name)
        try:
            with target.connect() as connection:
                self.assertTrue(sa.inspect(connection).get_foreign_keys('mesures',schema='1-silver'))
                orphans=connection.scalar(sa.text('SELECT count(*) FROM "1-silver".mesures c LEFT JOIN "1-silver".machines p ON p.id=c.id WHERE p.id IS NULL'))
                self.assertEqual(orphans,0)
        finally:target.dispose()
        for issue in self.client.get(self.silver+'/quarantine').json()['rows']:
            response=self.client.post(self.silver+f"/quarantine/{issue['row_id']}/resolve",json={'action':'exclude','reason':'Référence non confirmée, exclusion explicitement validée'})
            self.assertTrue(response.json()['resolved'],response.text)
        self.assertTrue(self.client.get(self.silver).json()['can_validate'])
        validation=self.client.post(self.silver+'/validate');self.assertEqual(validation.status_code,200,validation.text)

    def test_missing_secret_blocks_analysis_and_replay_preserves_human_decisions(self):
        from unittest.mock import patch
        self.bronze();config=self.contract()
        config['tables'][0]['columns'][0]['privacy']={'action':'hmac','secret_ref':'INDUSENSE_ANON_TEST','justification':'Pseudonyme stable demandé pour ce test'}
        response=self.client.post(self.silver+'/contracts',json={'config':config,'revision':0})
        self.assertEqual(response.status_code,200,response.text)
        missing=self.client.post(self.silver+'/analysis',json={'methods':[],'correlations':[]})
        self.assertEqual(missing.status_code,422);self.assertIn('Secret serveur absent',missing.text)
        # Reuse prepare() without a second contract save by resetting the helper's initial revision.
        with self.engine.begin() as connection:
            connection.execute(db.silver_preparations.delete().where(db.silver_preparations.c.model_version_id==UUID(self.version)))
        with patch.dict('os.environ',{'INDUSENSE_ANON_TEST':'test-secret'}):
            state,run_id=self.prepare(config)
            self.assertEqual(state['runs'][0]['status'],'REVIEW',state['runs'])
            issue=self.client.get(self.silver+'/quarantine').json()['rows'][0]
            result=self.client.post(self.silver+f"/quarantine/{issue['row_id']}/resolve",json={'action':'exclude','reason':'Valeur non confirmée'})
            self.assertTrue(result.json()['resolved'])
            with self.engine.begin() as connection:
                connection.execute(sa.text('SELECT pg_advisory_xact_lock(hashtextextended(:id,0))'),{'id':'silver:'+run_id})
                connection.execute(db.silver_executions.update().where(db.silver_executions.c.id==UUID(run_id)).values(status='RUNNING'))
            silver_execution.run(self.engine,self.root,UUID(run_id))
            state=self.client.get(self.silver).json()
            self.assertEqual(state['runs'][0]['status'],'REVIEW',state['runs'])
            self.assertEqual(state['metrics']['mesures']['excluded'],1)
            self.assertEqual(state['metrics']['mesures']['retained'],2)
        target=storage.version_engine(self.engine,self.target_name)
        try:
            with target.connect() as connection:
                values=connection.scalars(sa.text('SELECT id FROM "1-silver".mesures')).all()
                self.assertTrue(all(len(value)==64 for value in values))
                self.assertEqual(connection.scalar(sa.text('SELECT count(*) FROM "1-silver"._decisions')),1)
        finally:target.dispose()

    def test_numeric_precision_and_replay_keep_the_explicit_human_value(self):
        self.stage(b'id,value\n001,2.345\n');self.save();self.assertEqual(self.create().status_code,200)
        self.assertEqual(self.client.post(self.base+'/deep-analysis',json={}).status_code,200)
        self.assertEqual(self.client.post(self.base+'/validate').status_code,200)
        self.silver=f'/api/model-versions/{self.version}/silver/v2'
        config=self.contract();config['tables'][0]['columns'][1].update(type='DECIMAL',silver_type='NUMERIC(6,2)')
        state,run_id=self.prepare(config)
        self.assertEqual(state['metrics']['mesures']['pending'],1)
        issue=self.client.get(self.silver+'/quarantine').json()['rows'][0]
        response=self.client.post(self.silver+f"/quarantine/{issue['row_id']}/resolve",json={'action':'reintegrate','reason':'Valeur décimale vérifiée','values':{'value':'2.34'}})
        self.assertTrue(response.json()['resolved'],response.text)
        with self.engine.begin() as connection:
            connection.execute(sa.text('SELECT pg_advisory_xact_lock(hashtextextended(:id,0))'),{'id':'silver:'+run_id})
            connection.execute(db.silver_executions.update().where(db.silver_executions.c.id==UUID(run_id)).values(status='RUNNING'))
        silver_execution.run(self.engine,self.root,UUID(run_id))
        state=self.client.get(self.silver).json();self.assertEqual(state['runs'][0]['status'],'REVIEW',state['runs'])
        rows=self.client.get(self.silver+'/rows',params={'table':'mesures'}).json()['rows']
        self.assertEqual(rows[0]['value'],'2.34')
        response=self.client.get(self.silver+'/export');self.assertEqual(response.status_code,200,response.text[:200])
        import io,zipfile
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            decisions=next(name for name in archive.namelist() if name.endswith('/tables/_decisions.jsonl'))
            measures=next(name for name in archive.namelist() if name.endswith('/tables/mesures.jsonl'))
            self.assertTrue(decisions.startswith(self.state()['archive_directory']+'/silver/artifacts/'))
            self.assertIn('2.34',archive.read(measures).decode())

    def test_bronze_tampering_after_analysis_blocks_migration_execution(self):
        self.bronze();config=self.contract()
        self.assertEqual(self.client.post(self.silver+'/contracts',json={'config':config,'revision':0}).status_code,200)
        self.assertEqual(self.client.post(self.silver+'/analysis',json={'methods':[],'correlations':[]}).status_code,200)
        plan=self.client.post(self.silver+'/migrations/generate').json()
        self.assertEqual(self.client.post(self.silver+'/migrations/approve',json={'hash':plan['hash']}).status_code,200)
        target=storage.version_engine(self.engine,self.target_name)
        try:
            with target.begin() as connection:connection.execute(sa.text('UPDATE "1-bronze".mesures SET value_raw=\'99\' WHERE _row_number=1'))
            response=self.client.post(self.silver+'/executions',json={'revision':1})
            state,_=self.wait_run(response.json()['id'])
            self.assertEqual(state['runs'][0]['status'],'FAILED');self.assertIn('Bronze ont changé',state['runs'][0]['error'])
            with target.connect() as connection:self.assertFalse(sa.inspect(connection).has_schema('1-silver'))
        finally:target.dispose()

    def test_null_correction_keeps_original_missing_and_invalid_states_distinct(self):
        self.bronze();state,_=self.prepare(self.contract())
        stats=state['analysis']['tables']['mesures']['columns']['value']
        self.assertEqual((stats['missing'],stats['output_nulls'],stats['conversion_errors']),(1,2,1))
        issue=self.client.get(self.silver+'/quarantine').json()['rows'][0]
        response=self.client.post(self.silver+f"/quarantine/{issue['row_id']}/resolve",json={'action':'reintegrate','reason':'Absence confirmée humainement','values':{'value':None}})
        self.assertTrue(response.json()['resolved'],response.text)
        report=self.client.get(self.silver).json()['runs'][0]['report']
        after=report['analysis_after']['tables']['mesures']['columns']['value']
        self.assertEqual((after['missing'],after['output_nulls']),(1,2))
