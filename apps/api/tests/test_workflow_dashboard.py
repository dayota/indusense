import hashlib
from uuid import UUID,uuid4

from test_bronze import PostgresWorkflowCase
from indusense_api import catalog as db
from indusense_api.services.workflow import record
from indusense_api.services.workflow_dashboard import TEXT_PREVIEW_LIMIT


class WorkflowDashboardTests(PostgresWorkflowCase):
    legacy_fixture=False

    def setUp(self):
        super().setUp()
        self.directory='datas/ingestion/dashboard/1'
        with self.engine.begin() as connection:
            connection.execute(db.preparations.update().where(db.preparations.c.model_version_id==UUID(self.version)).values(archive_directory=self.directory))

    def add_file(self,stage,area,name,content=b'fixture'):
        path=self.root/self.directory/stage/area/name
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(content)
        return path

    def get_model(self):
        response=self.client.get(f'/api/models/{self.model["id"]}/dashboard')
        self.assertEqual(response.status_code,200,response.text)
        return response.json()

    def test_resources_are_classified_and_downloadable_without_exposing_inputs(self):
        self.add_file('bronze','contracts','mesures-1.0.0.yml',b'version: 1.0.0\n')
        self.add_file('bronze','artifacts','ingestion-report.json',b'{"rows":3}')
        self.add_file('bronze','artifacts','migrations/create.sql',b'CREATE SCHEMA bronze;')
        self.add_file('silver','artifacts','tables/mesures.csv',b'value\n2\n')
        self.add_file('bronze','inputs','private.csv',b'raw source')
        state=self.get_model()
        self.assertEqual(state['scope'],'model');self.assertEqual(state['model']['id'],self.model['id'])
        self.assertEqual(state['resource_counts'],{'contract':1,'report':1,'artifact':1,'deliverable':1})
        self.assertEqual(len(state['resources']),4)
        self.assertTrue(all(not any(key.startswith('_') for key in item) for item in state['resources']))
        for item in state['resources']:
            response=self.client.get('/api'+item['download_path'])
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.content,(self.root/item['path']).read_bytes())
            self.assertIn('attachment',response.headers['content-disposition'])

    def test_model_aggregates_versions_and_version_dashboard_is_scoped(self):
        self.add_file('bronze','artifacts','report.md',b'first version')
        second=uuid4()
        with self.engine.begin() as connection:
            connection.execute(db.model_versions.insert().values(id=second,model_id=UUID(self.model['id']),number=2))
            connection.execute(db.preparations.insert().values(model_version_id=second,archive_directory='datas/ingestion/dashboard/2'))
            record(connection,second,'version_created',{'number':2})
        path=self.root/'datas/ingestion/dashboard/2/bronze/artifacts/report.md';path.parent.mkdir(parents=True);path.write_text('second version')
        state=self.get_model()
        self.assertEqual([version['number'] for version in state['versions']],[2,1])
        self.assertEqual({item['version_number'] for item in state['resources']},{1,2})
        self.assertEqual(state['history_total'],2)
        response=self.client.get(f'/api/model-versions/{second}/dashboard',params={'model_id':self.model['id']})
        self.assertEqual(response.status_code,200,response.text);version=response.json()
        self.assertEqual(version['scope'],'version');self.assertEqual(len(version['versions']),1)
        self.assertTrue(all(item['version_number']==2 for item in version['resources']))
        self.assertTrue(all(event['model_version_id']==str(second) for event in version['history']))
        first_resource=next(item for item in state['resources'] if item['version_number']==1)
        self.assertEqual(self.client.get(f'/api/model-versions/{second}/resources/{first_resource["id"]}').status_code,404)
        self.assertEqual(self.client.get(f'/api/model-versions/{second}/resources/{first_resource["id"]}/preview').status_code,404)

    def test_missing_or_mismatched_model_and_version_are_rejected(self):
        other=self.client.post('/api/models',json={'name':'Autre modèle'}).json()
        self.assertEqual(self.client.get(f'/api/models/{uuid4()}/dashboard').status_code,404)
        self.assertEqual(self.client.get(f'/api/model-versions/{uuid4()}/dashboard').status_code,404)
        self.assertEqual(self.client.get(f'/api/model-versions/{self.version}/dashboard',params={'model_id':other['id']}).status_code,404)

    def test_inventory_skips_symlinks_hidden_files_and_stays_read_only(self):
        self.add_file('bronze','artifacts','visible.md',b'visible')
        hidden=self.add_file('bronze','artifacts','.temporary',b'hidden')
        outside=self.root/'secret.txt';outside.write_text('secret')
        (hidden.parent/'leak.md').symlink_to(outside)
        (hidden.parent/'outside').symlink_to(self.root/'config',target_is_directory=True)
        before=self.count(db.history)
        state=self.get_model()
        self.assertEqual([item['filename'] for item in state['resources']],['visible.md'])
        self.assertEqual(before,self.count(db.history))
        item=state['resources'][0];(self.root/item['path']).unlink();(self.root/item['path']).symlink_to(outside)
        self.assertEqual(self.client.get('/api'+item['download_path']).status_code,404)

    def test_catalog_only_contracts_and_identity_reports_remain_available(self):
        with self.engine.begin() as connection:
            connection.execute(db.preparations.update().where(db.preparations.c.model_version_id==UUID(self.version)).values(protocol=1))
            for index in range(2):
                content=f'id\n{index}\n'.encode()
                connection.execute(db.preparation_files.insert().values(id=uuid4(),model_version_id=UUID(self.version),dataset_name=f'data{index}',filename=f'file{index}.csv',format='csv',sha256=hashlib.sha256(content).hexdigest(),content=content,saved_yaml=f'version: {index}',report=f'# Identity {index}',summary={'rows':1}))
        state=self.get_model()
        self.assertEqual(state['resource_counts'],{'report':2,'contract':2})
        self.assertEqual(state['versions'][0]['file_count'],2);self.assertEqual(state['versions'][0]['source_rows'],2)
        for item in state['resources']:self.assertEqual(self.client.get('/api'+item['download_path']).status_code,200)

    def test_text_previews_and_unsupported_formats(self):
        for filename,content in [('report.md',b'# Rapport\n'),('contract.yml',b'version: 1.0.0\n'),('report.json',b'{"rows":3}'),('migration.sql',b'SELECT 1;'),('data.parquet',b'PAR1')]:
            self.add_file('bronze','artifacts',filename,content)
        state=self.get_model()
        kinds={'report.md':'markdown','contract.yml':'text','report.json':'json','migration.sql':'text','data.parquet':None}
        for item in state['resources']:
            self.assertEqual(item['preview_type'],kinds[item['filename']])
            if item['preview_path']:
                response=self.client.get('/api'+item['preview_path'])
                self.assertEqual(response.status_code,200,response.text)
                self.assertFalse(response.json()['truncated'])
                self.assertEqual(response.json()['text'],(self.root/item['path']).read_text())
            else:self.assertEqual(self.client.get('/api'+item['download_path']+'/preview').status_code,415)

    def test_text_preview_is_bounded_and_preserves_utf8(self):
        content=('x'+'é'*TEXT_PREVIEW_LIMIT).encode()
        self.add_file('bronze','artifacts','large.md',content)
        item=self.get_model()['resources'][0]
        result=self.client.get('/api'+item['preview_path']).json()
        self.assertTrue(result['truncated']);self.assertNotIn('\ufffd',result['text'])
        self.assertLessEqual(len(result['text'].encode()),TEXT_PREVIEW_LIMIT)
        self.assertEqual(self.client.get('/api'+item['download_path']).content,content)

    def test_images_and_pdf_have_inline_preview_and_svg_stays_text(self):
        fixtures={'image.png':(b'\x89PNG\r\n\x1a\n','image','image/png'),'document.pdf':(b'%PDF-1.7\n','pdf','application/pdf'),'diagram.svg':(b'<svg><script>alert(1)</script></svg>','text',None)}
        for name,(content,_,_) in fixtures.items():self.add_file('bronze','artifacts',name,content)
        for item in self.get_model()['resources']:
            content,kind,media_type=fixtures[item['filename']]
            self.assertEqual(item['preview_type'],kind)
            response=self.client.get('/api'+item['preview_path'])
            self.assertEqual(response.status_code,200,response.text)
            if media_type:
                self.assertEqual(response.content,content);self.assertEqual(response.headers['content-type'],media_type)
                self.assertEqual(response.headers['x-content-type-options'],'nosniff')
            else:self.assertEqual(response.json()['format'],'text')
