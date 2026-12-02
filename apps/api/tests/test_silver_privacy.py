"""Drop ne publie aucune valeur supprimée, y compris lors de la revue humaine."""
import copy
import io
import json
from uuid import UUID,uuid4
import zipfile
import yaml
import sqlalchemy as sa
from test_bronze import PostgresWorkflowCase
from test_bronze_v2 import BronzeV2Tests
from test_silver_v2 import SilverV2Tests
from indusense_api import catalog as db
from indusense_api.services import bronze_storage as storage,silver_v2

SECRET='PRIVATE-DROP-IDENTITE-UNIQUE'


class SilverDropWorkflowTests(PostgresWorkflowCase):
    legacy_fixture=False
    stage=BronzeV2Tests.stage
    state=BronzeV2Tests.state
    create=BronzeV2Tests.create
    remove_target=BronzeV2Tests.remove_target
    contract=SilverV2Tests.contract
    wait_run=SilverV2Tests.wait_run

    def setUp(self):
        super().setUp();self.model_name='bronze_v2_test_drop_'+uuid4().hex[:12]
        with self.engine.begin() as connection:connection.execute(db.models.update().where(db.models.c.id==UUID(self.model['id'])).values(name=self.model_name))
        self.base=f'/api/model-versions/{self.version}/bronze';self.target_name=storage.normalized_name(self.model_name);self.addCleanup(self.remove_target)
        file=self.stage(f'id,value\n001,{SECRET}\n,{SECRET}\n002,{SECRET}\n001,{SECRET}-other\n'.encode())
        config=yaml.safe_load(file['loaded_yaml']);config['target']['natural_key']=['id'];config['derived_columns']=[]
        config['columns']=[{'source_name':'id','target_name':'id','type':'IDENTIFIER','silver_type':'TEXT'}, {'source_name':'value','target_name':'value','type':'TEXT','silver_type':'TEXT'}]
        response=self.client.post(self.base+'/contracts/save',json={'files':[{'id':file['id'],'yaml':yaml.safe_dump(config),'revision':file['revision']}]});self.assertEqual(response.status_code,200,response.text)
        for endpoint in ('/identities/generate','/identities/confirm','/migrations/generate'):
            response=self.client.post(self.base+endpoint);self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.post(self.base+'/migrations/approve',json={'hash':response.json()['hash']}).status_code,200)
        self.assertEqual(self.create().status_code,200)
        self.assertEqual(self.client.post(self.base+'/deep-analysis',json={}).status_code,200)
        self.assertEqual(self.client.post(self.base+'/validate').status_code,200)
        self.silver=f'/api/model-versions/{self.version}/silver/v2'

    def drop_contract(self):
        config=self.contract();table=config['tables'][0]
        table['columns'][1]['privacy']={'action':'drop','justification':'Identité sans utilité dans le dataset Silver'}
        table['deduplication']['compare_columns']=['id']
        table['derived_columns']=[{'target_name':'removed_derived','operation':'MERGE','operate_on_columns':['id','id'],'type':'TEXT','silver_type':'TEXT','nullable':False,'parameters':{'method':'concat','separator':'|'},'justification':'Ancienne concaténation non publiée','privacy':{'action':'drop','justification':'Colonne inutile dans Silver'}}]
        return config

    def test_drop_survives_quarantine_exports_and_final_seal_without_copying_values(self):
        target=storage.version_engine(self.engine,self.target_name)
        try:
            with target.connect() as connection:bronze_before=connection.execute(sa.text('SELECT * FROM "1-bronze".mesures ORDER BY _row_number')).all()
            exploration={'methods':[{'table':'mesures','column':'value','method':'rare-frequency','parameters':{'threshold':1},'group_by':[]}],'correlations':[]}
            response=self.client.post(self.silver+'/analysis/bronze',json=exploration);self.assertEqual(response.status_code,200,response.text);self.assertIn(SECRET,response.text)
            with self.engine.begin() as connection:
                legacy_id=uuid4()
                connection.execute(db.silver_executions.insert().values(id=legacy_id,model_version_id=UUID(self.version),status='FAILED',phase='Ancienne tentative',body={'config_hash':'ancienne'},report={'secret':SECRET},error=SECRET))
            legacy=self.root/self.state()['archive_directory']/'silver/artifacts'/str(legacy_id)/'report.json'
            legacy.parent.mkdir(parents=True);legacy.write_text(json.dumps({'secret':SECRET}))
            resources=self.client.get(f'/api/model-versions/{self.version}/dashboard').json()['resources']
            legacy_resource=next(item for item in resources if str(legacy_id) in (item['path'] or ''))
            config=self.drop_contract()
            response=self.client.post(self.silver+'/contracts',json={'config':config,'revision':0});self.assertEqual(response.status_code,200,response.text);self.assertNotIn(SECRET,response.text)
            self.assertIsNone(response.json()['bronze_report']);self.assertIsNone(response.json()['exploration'])
            self.assertEqual(self.client.get('/api'+legacy_resource['download_path']).status_code,404)
            resources=self.client.get(f'/api/model-versions/{self.version}/dashboard').json()['resources']
            self.assertFalse(any(str(legacy_id) in (item['path'] or '') for item in resources))
            self.assertEqual(self.client.post(self.silver+'/analysis/bronze',json=exploration).status_code,422)
            options={'methods':[],'correlations':[]}
            response=self.client.post(self.silver+'/analysis',json=options);self.assertEqual(response.status_code,200,response.text)
            self.assertNotIn('value',response.json()['tables']['mesures']['columns']);self.assertNotIn(SECRET,response.text)
            plan=self.client.post(self.silver+'/migrations/generate').json()
            self.assertNotIn('removed_derived',plan['sql']);self.assertNotIn('\n    value ',plan['sql'])
            self.assertEqual(self.client.post(self.silver+'/migrations/approve',json={'hash':plan['hash']}).status_code,200)
            response=self.client.post(self.silver+'/executions',json={'revision':1});self.assertEqual(response.status_code,202,response.text)
            state,run_id=self.wait_run(response.json()['id']);self.assertEqual(state['runs'][0]['status'],'REVIEW',state['runs'])
            self.assertNotIn(SECRET,json.dumps(state));self.assertEqual(state['metrics']['mesures']['pending'],1)
            issue=self.client.get(self.silver+'/quarantine').json()['rows'][0]
            self.assertNotIn('value',issue['candidate']);self.assertNotIn('removed_derived',issue['candidate'])
            invalid=self.client.post(self.silver+f"/quarantine/{issue['row_id']}/resolve",json={'action':'reintegrate','reason':'Correction','values':{'value':'secret interdit','id':'003'}})
            self.assertEqual(invalid.status_code,422,invalid.text);self.assertNotIn('secret interdit',invalid.text)
            response=self.client.post(self.silver+f"/quarantine/{issue['row_id']}/resolve",json={'action':'reintegrate','reason':'Identifiant confirmé','values':{'id':'003'}})
            self.assertEqual(response.status_code,200,response.text);self.assertTrue(response.json()['resolved'])
            review=self.client.get(self.silver+'/tables').json();columns=next(table['columns'] for table in review['tables'] if table['name']=='mesures')
            self.assertFalse({'value','removed_derived'} & {column['name'] for column in columns})
            for endpoint in ('','/rows?table=mesures','/quarantine?state=all','/analysis/retained','/questions'):
                response=self.client.post(self.silver+endpoint,json=options) if endpoint=='/analysis/retained' else self.client.get(self.silver+endpoint)
                self.assertEqual(response.status_code,200,response.text);self.assertNotIn(SECRET,response.text)
            response=self.client.post(self.silver+'/validate');self.assertEqual(response.status_code,200,response.text)
            version,bronze,stored,seal,rows=silver_v2.sealed_sources(self.engine,UUID(self.version))
            self.assertTrue(seal['hash']);self.assertEqual(stored,config);self.assertNotIn(SECRET,json.dumps(rows))
            gold=self.client.get(f'/api/model-versions/{self.version}/gold/v1')
            self.assertEqual(gold.status_code,200,gold.text);self.assertEqual(gold.json()['sources']['mesures'],['id'])
            response=self.client.get(self.silver+'/export');self.assertEqual(response.status_code,200)
            with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
                for name in archive.namelist():
                    content=archive.read(name).decode();self.assertNotIn(SECRET,content,name)
                    if name.endswith('dictionary.json'):
                        specs=json.loads(content);self.assertEqual([col['target_name'] for col in specs[0]['columns']],['id']);self.assertEqual(specs[0]['derived_columns'],[])
            directory=self.root/self.state()['archive_directory']/'silver'
            for path in directory.rglob('*'):
                if path.is_file() and path!=legacy:self.assertNotIn(SECRET,path.read_text(),str(path))
            self.assertIn(SECRET,legacy.read_text())
            with target.connect() as connection:
                self.assertEqual(connection.execute(sa.text('SELECT * FROM "1-bronze".mesures ORDER BY _row_number')).all(),bronze_before)
                for name in sa.inspect(connection).get_table_names(schema='1-silver'):
                    table=sa.Table(name,sa.MetaData(),schema='1-silver',autoload_with=connection)
                    self.assertNotIn(SECRET,str(connection.execute(sa.select(table)).all()),name)
            self.assertEqual(self.client.post(self.silver+'/contracts',json={'config':config,'revision':1}).status_code,409)
        finally:target.dispose()

    def test_drop_dependency_messages_and_old_contract_compatibility(self):
        config=self.drop_contract()
        invalid=copy.deepcopy(config);invalid['tables'][0]['primary_key']=['value']
        response=self.client.post(self.silver+'/contracts/validate',json={'config':invalid,'revision':0});self.assertEqual(response.status_code,422);self.assertIn('clé primaire',response.text)
        invalid=copy.deepcopy(config);invalid['tables'][0]['columns'][1]['conversion']['method']='trim'
        response=self.client.post(self.silver+'/contracts/validate',json={'config':invalid,'revision':0});self.assertEqual(response.status_code,422);self.assertIn('conversion',response.text)
        self.assertEqual(self.client.post(self.silver+'/contracts/validate',json={'config':self.contract(),'revision':0}).status_code,200)

    def test_exploration_cannot_publish_after_a_concurrent_privacy_change(self):
        from unittest.mock import patch
        original=silver_v2.sources;changed=False
        def sources(*args,**kwargs):
            nonlocal changed
            result=original(*args,**kwargs)
            if kwargs.get('typed') and not changed:
                changed=True
                silver_v2.save_contract(self.engine,UUID(self.version),self.drop_contract(),0,self.root)
            return result
        options={'methods':[{'table':'mesures','column':'value','method':'rare-frequency','parameters':{'threshold':1},'group_by':[]}],'correlations':[]}
        with patch.object(silver_v2,'sources',side_effect=sources):response=self.client.post(self.silver+'/analysis/bronze',json=options)
        self.assertEqual(response.status_code,409,response.text);self.assertNotIn(SECRET,response.text)
        state=self.client.get(self.silver).json();self.assertIsNone(state['exploration']);self.assertNotIn(SECRET,json.dumps(state))
