"""Validation détaillée des contrats en cours, sans ingestion, sur PostgreSQL temporaire."""
import copy
from uuid import UUID,uuid4

import sqlalchemy as sa

from test_bronze import PostgresWorkflowCase
from test_bronze_v2 import BronzeV2Tests
from indusense_api import catalog as db
from indusense_api.services import bronze_storage
from indusense_ingestion.bronze_contracts import parse_contracts


class BronzeValidationTests(PostgresWorkflowCase):
    legacy_fixture=False
    state=BronzeV2Tests.state
    stage=BronzeV2Tests.stage
    save=BronzeV2Tests.save
    remove_target=BronzeV2Tests.remove_target

    def setUp(self):
        super().setUp()
        self.model_name='bronze_v2_test_validation_'+uuid4().hex[:10]
        with self.engine.begin() as connection:connection.execute(db.models.update().where(db.models.c.id==UUID(self.model['id'])).values(name=self.model_name))
        self.base=f'/api/model-versions/{self.version}/bronze'
        self.target_name=bronze_storage.normalized_name(self.model_name)
        self.addCleanup(self.remove_target)
        self.stage();self.save()

    def payload(self):
        return {'files':[{'id':file['id'],'configs':parse_contracts(file['saved_yaml'] or file['loaded_yaml'])} for file in self.state()['files']]}

    def run_validation(self,payload=None,file_id=None):
        payload=payload or self.payload();file_id=file_id or payload['files'][0]['id']
        response=self.client.post(self.base+f'/files/{file_id}/validate',json=payload)
        self.assertEqual(response.status_code,200,response.text)
        return response.json()

    def test_ten_checks_are_persistent_and_do_not_ingest_or_modify_recipes(self):
        file=self.state()['files'][0];frozen=file['saved_yaml']
        self.assertIsNone(self.client.get(self.base+'/contracts/validations').json()['files'][file['id']])
        report=self.run_validation()
        self.assertEqual(len(report['checks']),10);self.assertTrue(report['valid'])
        self.assertEqual([check['status'] for check in report['checks'][7:9]],['not_applicable','not_applicable'])
        restored=self.client.get(self.base+'/contracts/validations').json()['files'][file['id']]
        self.assertEqual(restored['validated_at'],report['validated_at']);self.assertFalse(restored['stale'])
        state=self.state();self.assertIsNone(state['database_name']);self.assertEqual(state['files'][0]['saved_yaml'],frozen)
        path=self.root/state['archive_directory']/'bronze/artifacts/validations'/f"{file['id']}.json"
        self.assertTrue(path.is_file())

    def test_schema_failure_blocks_other_checks_and_reports_pointer(self):
        payload=self.payload();payload['files'][0]['configs'][0]['timezone']='Europe/Paris'
        report=self.run_validation(payload)
        self.assertFalse(report['valid']);self.assertEqual(report['checks'][0]['status'],'failed')
        self.assertTrue(any('timezone' in error['location'] for error in report['checks'][0]['errors']))
        self.assertTrue(all(check['status']=='blocked' for check in report['checks'][1:]))

    def test_semantic_failures_are_assigned_to_the_matching_validators(self):
        for rule,modify in [
            (2,lambda config:config['columns'][1].update(target_name='id')),
            (3,lambda config:config.update(derived_columns=[{'target_name':'combined','operation':'MERGE','operate_on_columns':['id','ghost'],'silver_type':'TEXT','parameters':{'method':'concat','separator':'_'}}])),
            (4,lambda config:config['columns'][1].update(target_name='id_raw')),
            (5,lambda config:config['target'].update(natural_key=['ghost'])),
            (6,lambda config:config['columns'][1].update(silver_type='UUID')),
            (7,lambda config:config['columns'][1].update(source_name='valu')),
        ]:
            with self.subTest(rule=rule):
                payload=copy.deepcopy(self.payload());modify(payload['files'][0]['configs'][0])
                report=self.run_validation(payload)
                self.assertEqual(report['checks'][rule-1]['status'],'failed',report)

    def test_sql_checks_cover_all_tables_and_distinguish_missing_insert_columns_and_empty_tables(self):
        initial=self.payload()['files'][0]
        sql=b"CREATE TABLE missing(id TEXT, omitted TEXT DEFAULT 'x'); INSERT INTO missing(id) VALUES ('a'); CREATE TABLE empty(id TEXT);"
        response=self.client.post(self.base+'/files',files=[('files',('sources.sql',sql))],data={'manifest':'[{"dataset_name":"sql"}]'})
        self.assertEqual(response.status_code,200,response.text)
        state=self.state();file=next(file for file in state['files'] if file['format']=='sql')
        config=copy.deepcopy(initial['configs'][0])
        config['source']={'path':'/'+state['archive_directory']+'/bronze/inputs/sources.sql','format':'SQL','encoding':'utf-8','table':'missing'}
        config['target']['table']='missing'
        config['columns']=[{'source_name':name,'target_name':name,'type':'TEXT','silver_type':'TEXT'} for name in ('id','omitted')]
        empty=copy.deepcopy(config);empty['source']['table']='empty';empty['target']['table']='empty';empty['columns']=empty['columns'][:1]
        report=self.run_validation({'files':[initial,{'id':file['id'],'configs':[config,empty]}]},file['id'])
        self.assertEqual(report['checks'][0]['status'],'passed',report)
        self.assertEqual(report['checks'][7]['status'],'failed',report)
        self.assertEqual(report['checks'][8]['status'],'failed',report)
        self.assertTrue(any('omitted' in error['message'] for error in report['checks'][7]['errors']))

    def test_cross_file_target_collisions_fail_for_both_files(self):
        initial=self.payload()['files'][0]
        response=self.client.post(self.base+'/files',files=[('files',('other.csv',b'id,value\n004,9\n'))],data={'manifest':'[{"dataset_name":"other"}]'})
        self.assertEqual(response.status_code,200,response.text)
        state=self.state();other=next(file for file in state['files'] if file['id']!=initial['id'])
        config=copy.deepcopy(initial['configs'][0]);config['source']['path']='/'+state['archive_directory']+'/bronze/inputs/other.csv'
        payload={'files':[initial,{'id':other['id'],'configs':[config]}]}
        for file in payload['files']:
            report=self.run_validation(payload,file['id'])
            self.assertEqual(report['checks'][9]['status'],'failed')

    def test_changed_source_marks_report_stale_and_integrity_failure_is_visible(self):
        self.run_validation();state=self.state();archive=state['archives'][0]
        (self.root/archive['path']).write_bytes(b'id,value\n000,0\n')
        report=self.client.get(self.base+'/contracts/validations').json()['files'][state['files'][0]['id']]
        self.assertTrue(report['stale'])
        payload=self.payload()
        self.assertEqual(self.client.post(self.base+f"/files/{payload['files'][0]['id']}/validate",json=payload).status_code,409)
        payload['files'][0]['configs'][0]['version']='1.0.1'
        report=self.run_validation(payload)
        self.assertEqual(report['checks'][6]['status'],'failed')
        self.assertIn('intégrité',report['checks'][6]['errors'][0]['message'])

    def test_success_cannot_be_replayed_until_contract_changes(self):
        first=self.run_validation();payload=self.payload();file_id=payload['files'][0]['id']
        response=self.client.post(self.base+f'/files/{file_id}/validate',json=payload)
        self.assertEqual(response.status_code,409)
        cached=self.client.get(self.base+'/contracts/validations').json()['files'][file_id]
        self.assertEqual(cached['validated_at'],first['validated_at'])
        payload['files'][0]['configs'][0]['version']='1.0.1'
        second=self.run_validation(payload)
        self.assertTrue(second['valid']);self.assertNotEqual(first['validated_at'],second['validated_at'])

    def test_failed_validation_can_be_replayed_without_modifying_contract(self):
        payload=self.payload();payload['files'][0]['configs'][0]['timezone']='Europe/Paris'
        first=self.run_validation(payload);second=self.run_validation(payload)
        self.assertFalse(first['valid']);self.assertFalse(second['valid'])
        self.assertNotEqual(first['validated_at'],second['validated_at'])
