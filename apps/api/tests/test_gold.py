"""Gold de bout en bout : Silver scellé, SQL, Parquet, DVC et Entraînement."""
import time
from uuid import UUID,uuid4
import sqlalchemy as sa
import yaml
from test_bronze import PostgresWorkflowCase
from test_bronze_v2 import BronzeV2Tests
from test_silver_v2 import SilverV2Tests
from indusense_api import catalog as db
from indusense_api.services import bronze_storage
from indusense_ingestion.gold import proposal

class GoldWorkflowTests(PostgresWorkflowCase):
    legacy_fixture=False
    state=BronzeV2Tests.state
    stage=BronzeV2Tests.stage
    create=BronzeV2Tests.create
    remove_target=BronzeV2Tests.remove_target
    wait_run=SilverV2Tests.wait_run

    def setUp(self):
        super().setUp();name='bronze_v2_test_gold_'+uuid4().hex[:10]
        with self.engine.begin() as connection:connection.execute(db.models.update().where(db.models.c.id==UUID(self.model['id'])).values(name=name))
        self.base=f'/api/model-versions/{self.version}/bronze';self.target_name=bronze_storage.normalized_name(name);self.addCleanup(self.remove_target)
        content='id,value,at,available\n'+''.join(f'{i:03},{i},2026-01-01T{i:02}:00:00Z,2026-01-01T{i:02}:30:00Z\n' for i in range(12))
        file=self.stage(content.encode());config=yaml.safe_load(file['loaded_yaml']);config['target']['natural_key']=['id'];config['max_cast_error_ratio']=0;config['derived_columns']=[]
        config['columns']=[{'source_name':key,'target_name':key,'type':kind,'silver_type':sql} for key,kind,sql in [('id','IDENTIFIER','TEXT'),('value','INTEGER','BIGINT'),('at','TIMESTAMPTZ','TIMESTAMPTZ'),('available','TIMESTAMPTZ','TIMESTAMPTZ')]]
        response=self.client.post(self.base+'/contracts/save',json={'files':[{'id':file['id'],'yaml':yaml.safe_dump(config),'revision':file['revision']}]});self.assertEqual(response.status_code,200,response.text)
        for endpoint in ('/identities/generate','/identities/confirm','/migrations/generate'):
            response=self.client.post(self.base+endpoint);self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.post(self.base+'/migrations/approve',json={'hash':response.json()['hash']}).status_code,200)
        self.assertEqual(self.create().status_code,200)
        self.assertEqual(self.client.post(self.base+'/deep-analysis',json={}).status_code,200)
        self.assertEqual(self.client.post(self.base+'/validate').status_code,200)
        self.silver=f'/api/model-versions/{self.version}/silver/v2'
        config=self.client.get(self.silver).json()['proposal'];config['justification']='Mesures temporelles traçables'
        table=config['tables'][0];table.update(primary_key=['id'],justification='Une mesure identifiée')
        table['deduplication']={'method':'exact-copies','compare_columns':['id','value','at','available'],'justification':'Copies strictes'}
        for column in table['columns']:column.update(nullable=False,justification='Mesure et disponibilité connues',conversion={'method':'identity','parameters':{},'justification':'Format déclaré'},privacy={'action':'none','justification':'Champ technique non personnel'})
        SilverV2Tests.prepare(self,config)
        response=self.client.post(self.silver+'/validate');self.assertEqual(response.status_code,200,response.text)
        self.gold=f'/api/model-versions/{self.version}/gold/v1'

    def config(self):
        config=proposal();config['purpose']='Historique causal pour détection non supervisée'
        config['observations'].update(source_table='mesures',entity_column='id',time_column='at',justification='Mesures identifiées, répartition chronologique')
        config['features']=[{'name':'current_value','source_table':'mesures','entity_column':'id','time_column':'at','available_column':'available','availability':'column','availability_justification':'','column':'value','segment_column':'','justification':'Valeur réellement connue','type':'INTEGER','sql_type':'BIGINT','method':'last','window_seconds':3600,'lag_seconds':0,'min_points':1,'include_current':True}]
        config['target'].update(method='none',justification='Aucune panne n’est présumée ; usage non supervisé')
        config['partitions'].update(mode='chronological',purge_seconds=0,justification='Futur distinct du passé')
        for name,start,end in [('train',0,4),('validation',4,8),('test',8,12)]:config['partitions'][name].update(start=f'2026-01-01T{start:02}:00:00Z',end=f'2026-01-01T{end:02}:00:00Z')
        return config

    def test_gold_publication_roundtrip_and_validation(self):
        response=self.client.post(self.gold+'/contracts',json={'config':self.config(),'revision':0});self.assertEqual(response.status_code,200,response.text)
        response=self.client.post(self.gold+'/analysis');self.assertEqual(response.status_code,200,response.text);self.assertFalse(response.json()['analysis']['blockers'])
        response=self.client.post(self.gold+'/migrations/generate');self.assertEqual(response.status_code,200,response.text);plan=response.json();self.assertIn('"1-gold"',plan['sql'])
        self.assertEqual(self.client.post(self.gold+'/migrations/approve',json={'hash':plan['hash']}).status_code,200)
        response=self.client.post(self.gold+'/executions',json={'revision':1});self.assertEqual(response.status_code,202,response.text)
        run_id=response.json()['id'];deadline=time.monotonic()+120
        while time.monotonic()<deadline:
            state=self.client.get(self.gold).json()
            if state['runs'][0]['status'] not in ('QUEUED','RUNNING'):break
            time.sleep(.1)
        self.assertEqual(state['runs'][0]['status'],'REVIEW',state['runs'])
        self.assertTrue(state['publication']['git_commit']);self.assertTrue(state['publication']['git_tag'])
        self.assertEqual(self.client.get(self.gold+'/rows').json()['total'],12)
        export=self.client.get(self.gold+'/export');self.assertEqual(export.status_code,200,export.text[:200] if export.status_code!=200 else '')
        self.assertTrue(export.content.startswith(b'PAR1'))
        self.assertEqual(self.client.post(self.gold+'/executions',json={'revision':1}).json()['id'],run_id)
        response=self.client.post(self.gold+'/validate');self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.get(f'/api/model-versions/{self.version}').json()['status'],'training')
        self.assertEqual(self.client.post(self.gold+'/contracts',json={'config':self.config(),'revision':1}).status_code,409)

    def test_feature_draft_can_be_explored_but_cannot_be_ingested(self):
        config=self.config();config['target']=proposal()['target'];config['features'][0]['availability']=''
        response=self.client.post(self.gold+'/contracts',json={'config':config,'revision':0});self.assertEqual(response.status_code,200,response.text)
        response=self.client.post(self.gold+'/analysis');self.assertEqual(response.status_code,200,response.text)
        self.assertTrue(response.json()['analysis']['rows']);self.assertTrue(response.json()['analysis']['blockers'])
        self.assertEqual(self.client.post(self.gold+'/migrations/generate').status_code,409)
        self.assertEqual(self.client.post(self.gold+'/executions',json={'revision':1}).status_code,409)
        self.assertEqual(self.client.post(self.gold+'/validate').status_code,409)

    def test_native_type_errors_block_before_ddl_and_unsafe_type_is_rejected(self):
        config=self.config();feature=config['features'][0]
        feature.update(availability='event-time-assumption',availability_justification='Hypothèse validée pour le jeu de test',sql_type='UUID')
        response=self.client.post(self.gold+'/contracts',json={'config':config,'revision':0});self.assertEqual(response.status_code,200,response.text)
        response=self.client.post(self.gold+'/analysis');self.assertEqual(response.status_code,200,response.text)
        self.assertTrue(any('PostgreSQL' in item for item in response.json()['analysis']['blockers']))
        self.assertEqual(self.client.post(self.gold+'/migrations/generate').status_code,409)
        target=bronze_storage.version_engine(self.engine,self.target_name)
        try:
            with target.connect() as connection:self.assertFalse(sa.inspect(connection).has_schema('1-gold'))
        finally:target.dispose()
        config['version']='1.0.1';feature['sql_type']='TEXT); DROP SCHEMA bronze CASCADE; --'
        self.assertEqual(self.client.post(self.gold+'/contracts',json={'config':config,'revision':1}).status_code,422)

    def test_failed_publication_can_retry_without_duplicate_rows(self):
        from unittest.mock import patch
        config=self.config()
        self.assertEqual(self.client.post(self.gold+'/contracts',json={'config':config,'revision':0}).status_code,200)
        self.assertEqual(self.client.post(self.gold+'/analysis').status_code,200)
        plan=self.client.post(self.gold+'/migrations/generate').json()
        self.assertEqual(self.client.post(self.gold+'/migrations/approve',json={'hash':plan['hash']}).status_code,200)
        def wait():
            deadline=time.monotonic()+120
            while time.monotonic()<deadline:
                state=self.client.get(self.gold).json()
                if state['runs'][0]['status'] not in ('QUEUED','RUNNING'):return state
                time.sleep(.1)
            self.fail('Exécution Gold non terminée')
        with patch('indusense_api.services.gold_publication.publish',side_effect=ValueError('Réserve locale temporairement indisponible')):
            response=self.client.post(self.gold+'/executions',json={'revision':1});self.assertEqual(response.status_code,202,response.text)
            state=wait();self.assertEqual(state['runs'][0]['status'],'FAILED')
        self.assertEqual(self.client.post(self.gold+'/validate').status_code,409)
        response=self.client.post(self.gold+'/executions',json={'revision':1});self.assertEqual(response.status_code,202,response.text)
        state=wait();self.assertEqual(state['runs'][0]['status'],'REVIEW',state['runs'])
        self.assertEqual(self.client.get(self.gold+'/rows').json()['total'],12)
        file=self.root/state['publication']['parquet_path'];content=file.read_bytes();file.write_bytes(content+b'corrupt')
        self.assertEqual(self.client.post(self.gold+'/validate').status_code,409)
        file.write_bytes(content)
        response=self.client.post(self.gold+'/validate');self.assertEqual(response.status_code,200,response.text)
