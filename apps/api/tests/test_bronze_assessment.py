import copy
import hashlib
import json
import unittest
from unittest.mock import patch
from uuid import UUID,uuid4
import sqlalchemy as sa
import yaml

from test_bronze import PostgresWorkflowCase
from test_bronze_v2 import BronzeV2Tests
from indusense_api import catalog as db
from indusense_api.services import bronze_storage,bronze_assessment


class FrequencyEligibilityTests(unittest.TestCase):
    def test_excluded_types_and_unique_values(self):
        column={'target_name':'value','type':'TEXT'}
        def rows(values):return [{'data':{'value':value}} for value in values]
        for kind in ('IDENTIFIER','DATE','TIME','TIMESTAMP','TIMESTAMPTZ','BOOLEAN'):
            with self.subTest(kind=kind):
                self.assertFalse(bronze_assessment.frequency_applicable({**column,'type':kind},rows(['a','a'])))
        self.assertFalse(bronze_assessment.frequency_applicable(column,rows(['a','b'])))
        self.assertFalse(bronze_assessment.frequency_applicable(column,rows(['a'])))
        self.assertFalse(bronze_assessment.frequency_applicable(column,[]))
        self.assertTrue(bronze_assessment.frequency_applicable(column,rows(['a','a','b'])))
        # Les NULL ne comptent pas parmi les distinctes, comme dans les métriques du rapport.
        self.assertTrue(bronze_assessment.frequency_applicable(column,rows(['a',None])))


class BronzeAssessmentTests(PostgresWorkflowCase):
    legacy_fixture=False
    state=BronzeV2Tests.state
    stage=BronzeV2Tests.stage
    save=BronzeV2Tests.save
    create=BronzeV2Tests.create
    remove_target=BronzeV2Tests.remove_target

    def setUp(self):
        super().setUp();self.model_name='bronze_v2_test_profile_'+uuid4().hex[:10]
        with self.engine.begin() as connection:connection.execute(db.models.update().where(db.models.c.id==UUID(self.model['id'])).values(name=self.model_name))
        self.base=f'/api/model-versions/{self.version}/bronze';self.target_name=bronze_storage.normalized_name(self.model_name)
        self.addCleanup(self.remove_target)
        self.stage();self.save();response=self.create();self.assertEqual(response.status_code,200,response.text)

    def analyze(self):
        response=self.client.post(self.base+'/deep-analysis',json={})
        self.assertEqual(response.status_code,200,response.text)
        return response.json()

    def test_analysis_is_required_and_counts_distinct_values_and_preserves_bronze(self):
        before=self.state();self.assertFalse(before['can_validate'])
        self.assertEqual(self.client.post(self.base+'/validate').status_code,409)
        state=self.analyze();report=state['report'];table=report['tables']['mesures']
        self.assertEqual((table['rows'],table['raw_distinct_rows'],table['distinct_rows'],table['exact_duplicate_rows']),(4,3,3,1))
        self.assertEqual(table['columns']['value']['raw_distinct'],3)
        self.assertEqual(table['columns']['value']['distinct'],1)
        self.assertFalse(any(method['column']=='id' and method['method']=='rare-frequency' for method in report['methods']))
        self.assertFalse(any(question['column']=='id' and question['reason']=='rare-frequency' for question in report['questions']))
        self.assertTrue(any(method['column']=='value' and method['method']=='rare-frequency' for method in report['methods']))
        self.assertTrue(report['questions']);self.assertTrue(state['ready']);self.assertTrue(self.state()['can_validate'])
        self.assertEqual(before['files'][0]['saved_yaml'],self.state()['files'][0]['saved_yaml'])
        self.assertEqual(self.client.get(self.base+'/deep-analysis/export').status_code,200)
        self.assertEqual(self.client.post(self.base+'/validate').status_code,200)

    def test_reanalysis_replaces_files_and_removes_legacy_analysis_archives(self):
        first=self.analyze()
        directory=self.root/self.state()['archive_directory']/'bronze/artifacts'
        ingestions={str(path.relative_to(directory)):path.read_bytes() for path in (directory/'ingestions').rglob('*') if path.is_file()}
        # Simuler les sorties de l’ancien stockage par UUID et empreinte.
        legacy=directory/'analyses'/first['report']['id'];legacy.mkdir(exist_ok=True)
        (legacy/'report.json').write_text(json.dumps(first['report']))
        (legacy/'report.md').write_text('Ancien rapport')
        raw=json.dumps(first['report']).encode()
        (directory/'final-reports'/f'report-{hashlib.sha256(raw).hexdigest()}.json').write_bytes(raw)
        other=self.root/'datas/ingestion/autre/2/bronze/artifacts/analyses'
        other.mkdir(parents=True);(other/'report.json').write_text('Autre version')
        second=self.analyze()
        self.assertNotEqual(first['report']['id'],second['report']['id'])
        self.assertEqual({path.name for path in (directory/'analyses').iterdir()},{'report.json','report.md'})
        self.assertEqual({path.name for path in (directory/'final-reports').iterdir()},{'report.json','report.md'})
        for area in ('analyses','final-reports'):
            self.assertEqual(json.loads((directory/area/'report.json').read_text())['id'],second['report']['id'])
        self.assertEqual((other/'report.json').read_text(),'Autre version')
        self.assertEqual({str(path.relative_to(directory)):path.read_bytes() for path in (directory/'ingestions').rglob('*') if path.is_file()},ingestions)
        with self.engine.connect() as connection:
            events=connection.execute(sa.select(db.history.c.details).where(db.history.c.model_version_id==UUID(self.version),db.history.c.action=='bronze_deep_analysis_completed').order_by(db.history.c.id)).scalars().all()
        self.assertEqual([event['analysis_id'] for event in events],[first['report']['id'],second['report']['id']])

    def test_failed_reanalysis_preserves_previous_files_and_catalog_analysis(self):
        first=self.analyze()
        directory=self.root/self.state()['archive_directory']/'bronze/artifacts'
        before={str(path.relative_to(directory)):path.read_bytes() for path in directory.rglob('*') if path.is_file()}
        with patch.object(bronze_assessment.silver_analysis,'analyze',side_effect=ValueError('Analyse interrompue')):
            with self.assertRaisesRegex(ValueError,'Analyse interrompue'):
                bronze_assessment.run(self.engine,UUID(self.version),{},self.root)
        self.assertEqual({str(path.relative_to(directory)):path.read_bytes() for path in directory.rglob('*') if path.is_file()},before)
        self.assertEqual(self.client.get(self.base+'/deep-analysis').json()['report']['id'],first['report']['id'])

    def test_unique_numeric_column_skips_frequency_but_keeps_other_analyses(self):
        target=bronze_storage.version_engine(self.engine,self.target_name)
        try:
            with target.begin() as connection:connection.execute(sa.text('UPDATE "1-bronze".mesures SET value=_row_number'))
        finally:target.dispose()
        report=self.analyze()['report']
        self.assertEqual(report['tables']['mesures']['columns']['value']['distinct'],4)
        methods={method['method'] for method in report['methods'] if method['column']=='value'}
        self.assertNotIn('rare-frequency',methods)
        self.assertTrue({'iqr','mad','zscore'}<=methods)
        self.assertTrue(any(method['method']=='missing-values' for method in report['methods']))

    def test_derived_declarations_remain_editable_until_silver_creation(self):
        state=self.analyze();frozen=self.state()['files'][0]['saved_yaml'];files=state['files']
        config=files[0]['configs'][0];version=config['version']
        config['derived_columns']=[{'target_name':'future_combined','operation':'MERGE','operate_on_columns':['id','value'],'silver_type':'TEXT','parameters':{'method':'concat','separator':'_'}}]
        config['derived_columns'][0]['description']='Relier l’identifiant et la mesure pour faciliter les contrôles métier.'
        payload={'revision':state['revision'],'files':[{'id':file['id'],'configs':file['configs']} for file in files]}
        response=self.client.post(self.base+'/contract-enrichment',json=payload)
        self.assertEqual(response.status_code,200,response.text);updated=response.json()
        self.assertTrue(updated['ready']);self.assertEqual(updated['files'][0]['configs'][0]['version'],version)
        self.assertEqual(self.state()['files'][0]['saved_yaml'],frozen)
        reloaded=self.client.get(self.base+'/deep-analysis').json()
        self.assertEqual(reloaded['files'][0]['configs'][0]['derived_columns'],config['derived_columns'])
        snapshots=list(self.root.glob('datas/ingestion/*/1/bronze/contracts/*.yml'))
        self.assertTrue(snapshots)
        self.assertTrue(any('future_combined' in path.read_text() for path in snapshots))
        self.assertEqual(self.client.post(self.base+'/contract-enrichment',json=payload).status_code,409)
        self.assertEqual(self.client.post(self.base+'/validate').status_code,200)
        silver=self.client.get(f'/api/model-versions/{self.version}/silver/v2').json()
        self.assertEqual(silver['bronze_declarations']['mesures'][0]['target_name'],'future_combined')
        self.assertEqual(silver['bronze_declarations']['mesures'][0]['description'],config['derived_columns'][0]['description'])
        payload['revision']=updated['revision']
        config['derived_columns'][0]['target_name']='future_updated'
        with self.engine.begin() as connection:
            connection.execute(db.silver_preparations.insert().values(model_version_id=UUID(self.version),state='draft',analysis={'previous':True},analysis_hash='old',migration={'old':True},approved_hash='old'))
        response=self.client.post(self.base+'/contract-enrichment',json=payload)
        self.assertEqual(response.status_code,200,response.text)
        with self.engine.connect() as connection:
            preparation=connection.execute(sa.select(db.silver_preparations).where(db.silver_preparations.c.model_version_id==UUID(self.version))).mappings().one()
            for key in ('analysis','analysis_hash','migration','approved_hash'):self.assertIsNone(preparation[key])
        payload['revision']=response.json()['revision']
        self.assertTrue(response.json()['metadata_editable'])
        for status in ('QUEUED','RUNNING'):
            with self.subTest(status=status):
                with self.engine.begin() as connection:
                    connection.execute(db.silver_executions.insert().values(id=uuid4(),model_version_id=UUID(self.version),status=status,phase='test',body={}))
                self.assertFalse(self.client.get(self.base+'/deep-analysis').json()['metadata_editable'])
                self.assertEqual(self.client.post(self.base+'/contract-enrichment',json=payload).status_code,409)
                with self.engine.begin() as connection:connection.execute(db.silver_executions.delete().where(db.silver_executions.c.model_version_id==UUID(self.version)))
        with self.engine.begin() as connection:
            connection.execute(db.silver_preparations.update().where(db.silver_preparations.c.model_version_id==UUID(self.version)).values(state='prepared'))
        self.assertFalse(self.client.get(self.base+'/deep-analysis').json()['metadata_editable'])
        self.assertEqual(self.client.post(self.base+'/contract-enrichment',json=payload).status_code,409)

    def test_structural_contract_changes_are_rejected_and_data_tampering_blocks_final_validation(self):
        state=self.analyze()
        for change in ('version','type','target','table_description','column_description'):
            files=copy.deepcopy(state['files']);config=files[0]['configs'][0]
            if change=='version':config['version']='1.0.1'
            elif change=='type':config['columns'][0]['type']='TEXT'
            elif change=='target':config['target']['natural_key']=['value']
            elif change=='table_description':config['description']='Interdit'
            else:config['columns'][0]['description']='Interdit'
            response=self.client.post(self.base+'/contract-enrichment',json={'revision':0,'files':[{'id':file['id'],'configs':file['configs']} for file in files]})
            self.assertEqual(response.status_code,422,response.text)
        target=bronze_storage.version_engine(self.engine,self.target_name)
        try:
            with target.begin() as connection:connection.execute(sa.text('UPDATE "1-bronze".mesures SET value=77 WHERE _row_number=1'))
        finally:target.dispose()
        self.assertEqual(self.client.post(self.base+'/validate').status_code,409)
        self.assertEqual(self.state()['status'],'ingestion-bronze')

    def test_table_description_must_be_text(self):
        state=self.analyze();files=state['files'];files[0]['configs'][0]['description']={'invalid':'value'}
        response=self.client.post(self.base+'/contract-enrichment',json={'revision':0,'files':[{'id':file['id'],'configs':file['configs']} for file in files]})
        self.assertEqual(response.status_code,422,response.text)
        unchanged=self.client.get(self.base+'/deep-analysis').json()
        self.assertNotIn('description',unchanged['files'][0]['configs'][0])

    def test_business_answers_json_roundtrip_conflicts_and_reanalysis(self):
        state=self.analyze();question=state['report']['questions'][0]
        payload={'analysis_id':state['report']['id'],'answers':[{'id':question['id'],'answer':'Cas métier légitime : conserver la donnée.','revision':0}]}
        response=self.client.post(self.base+'/questions/answers',json=payload)
        self.assertEqual(response.status_code,200,response.text)
        updated=response.json()['report']['questions'][0]
        self.assertEqual(updated['answer'],payload['answers'][0]['answer'])
        self.assertEqual(updated['answer_revision'],1)
        self.assertEqual(self.client.post(self.base+'/questions/answers',json=payload).status_code,409)
        document=self.client.get(self.base+'/questions/export').json()
        pdf=self.client.get(self.base+'/questions/export?format=pdf')
        self.assertEqual(pdf.status_code,200,pdf.text[:200] if pdf.status_code!=200 else '')
        self.assertEqual(pdf.headers['content-type'],'application/pdf')
        self.assertTrue(pdf.content.startswith(b'%PDF-'))
        document['questions'][0]['answer']='Réponse complétée depuis le fichier JSON.'
        def upload(value):return self.client.post(self.base+'/questions/import',files={'file':('questions.json',json.dumps(value),'application/json')})
        tampered=copy.deepcopy(document);tampered['model_version_id']=str(uuid4())
        self.assertEqual(upload(tampered).status_code,422)
        tampered=copy.deepcopy(document);tampered['questions'][0]['question']='Question modifiée'
        self.assertEqual(upload(tampered).status_code,422)
        response=upload(document);self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['report']['questions'][0]['answer'],document['questions'][0]['answer'])
        self.assertEqual(upload(document).status_code,409)
        final=self.client.get(self.base+'/deep-analysis/export?format=md')
        self.assertIn(document['questions'][0]['answer'],final.text)
        repeated=self.analyze()
        retained=next(item for item in repeated['report']['questions'] if item['id']==question['id'])
        self.assertEqual(retained['answer'],document['questions'][0]['answer'])
        self.assertEqual(upload(document).status_code,422)
        report_path=next(self.root.glob('datas/ingestion/*/1/bronze/artifacts/final-reports/report.json'))
        self.assertIn(document['questions'][0]['answer'],report_path.read_text())

    def test_markdown_questions_roundtrip_validates_structure_and_conflicts(self):
        state=self.analyze();question=state['report']['questions'][0]
        exported=self.client.get(self.base+'/questions/export?format=md')
        self.assertEqual(exported.status_code,200,exported.text)
        self.assertTrue(exported.headers['content-type'].startswith('text/markdown'))
        start=f"<!-- indusense-answer:{question['id']} -->\n"
        end=f"\n<!-- /indusense-answer:{question['id']} -->"
        answer='Le métier confirme **ce cas**.\n\n- Conserver les mesures.\n- Vérifier l’unité.\n\n```text\nExemple accepté\n```'
        completed=exported.text.replace(start+end,start+answer+end)
        self.assertNotEqual(completed,exported.text)
        def upload(value):return self.client.post(self.base+'/questions/import',files={'file':('questions.md',value,'text/markdown')})
        self.assertEqual(upload(completed.replace(question['question'],'Question altérée')).status_code,422)
        self.assertEqual(upload(completed.replace(end,'')).status_code,422)
        self.assertEqual(upload(completed+'\n'+start+answer+end).status_code,422)
        response=upload(('\ufeff'+completed).replace('\n','\r\n').encode())
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['report']['questions'][0]['answer'],answer)
        self.assertEqual(upload(completed).status_code,409)
        updated=self.client.get(self.base+'/questions/export?format=md')
        self.assertIn(answer,updated.text)
        self.analyze()
        self.assertEqual(upload(updated.text).status_code,422)

    def test_business_question_samples_show_only_matching_rows(self):
        state=self.analyze()
        for question in state['report']['questions']:
            response=self.client.get(self.base+f"/questions/{question['id']}/samples?limit=1")
            self.assertEqual(response.status_code,200,response.text)
            rows=response.json()['rows'];self.assertLessEqual(len(rows),1)
            if question['reason']=='Valeurs manquantes':
                self.assertTrue(rows)
                self.assertIsNone(rows[0]['values'][question['column']])
            if question['reason']=='Incompatibilités de conversion':self.assertTrue(rows)
        self.assertEqual(self.client.get(self.base+'/questions/unknown/samples').status_code,404)

    def test_fillable_pdf_answers_roundtrip_and_conflict_detection(self):
        from io import BytesIO
        from pypdf import PdfReader,PdfWriter
        self.analyze()
        response=self.client.get(self.base+'/questions/export?format=pdf')
        self.assertEqual(response.status_code,200)
        reader=PdfReader(BytesIO(response.content));fields=reader.get_fields()
        document=self.client.get(self.base+'/questions/export').json()
        question=document['questions'][0];name='answer_'+question['id']
        self.assertTrue(fields[name]['/Ff'] & (1<<12))
        self.assertTrue(fields['_indusense_manifest']['/Ff'] & 1)
        answer='Réponse métier : l’équipe confirme.\nConserver les événements concernés.'
        writer=PdfWriter(clone_from=reader)
        for page in writer.pages:
            if page.get('/Annots'):writer.update_page_form_field_values(page,{name:answer},auto_regenerate=False)
        output=BytesIO();writer.write(output)
        def upload(content):return self.client.post(self.base+'/questions/import',files={'file':('reponses.pdf',content,'application/pdf')})
        imported=upload(output.getvalue());self.assertEqual(imported.status_code,200,imported.text)
        self.assertEqual(imported.json()['report']['questions'][0]['answer'],answer)
        self.assertEqual(upload(output.getvalue()).status_code,409)
        fresh=self.client.get(self.base+'/questions/export?format=pdf')
        self.assertEqual(PdfReader(BytesIO(fresh.content)).get_form_text_fields()[name],answer)
        self.assertEqual(upload(b'%PDF-not-a-document').status_code,422)
        flattened=PdfWriter();flattened.add_blank_page(width=100,height=100)
        output=BytesIO();flattened.write(output)
        self.assertEqual(upload(output.getvalue()).status_code,422)
        encrypted=PdfWriter(clone_from=PdfReader(BytesIO(fresh.content)));encrypted.encrypt('password')
        output=BytesIO();encrypted.write(output)
        self.assertEqual(upload(output.getvalue()).status_code,422)

    def test_dismissing_a_question_requires_and_preserves_justification(self):
        from io import BytesIO
        from pypdf import PdfReader
        state=self.analyze();question=state['report']['questions'][0]
        answer={'id':question['id'],'answer':'   ','revision':0,'dismissed':True}
        payload={'analysis_id':state['report']['id'],'answers':[answer]}
        self.assertEqual(self.client.post(self.base+'/questions/answers',json=payload).status_code,422)
        answer['answer']='Hors périmètre : le métier confirme que ces copies sont attendues.'
        response=self.client.post(self.base+'/questions/answers',json=payload)
        self.assertEqual(response.status_code,200,response.text)
        saved=response.json()['report']['questions'][0]
        self.assertTrue(saved['dismissed']);self.assertEqual(saved['answer'],answer['answer'])
        self.assertEqual(self.client.post(self.base+'/questions/answers',json=payload).status_code,409)
        reloaded=self.analyze();saved=next(item for item in reloaded['report']['questions'] if item['id']==question['id'])
        self.assertTrue(saved['dismissed']);self.assertEqual(saved['answer'],answer['answer'])
        pdf=self.client.get(self.base+'/questions/export?format=pdf')
        field=PdfReader(BytesIO(pdf.content)).get_fields()['answer_'+question['id']]
        self.assertTrue(field['/Ff'] & 1)
        self.assertEqual(field['/V'],answer['answer'])
        document=self.client.get(self.base+'/questions/export').json()
        document['questions'][0]['dismissed']=False
        imported=self.client.post(self.base+'/questions/import',files={'file':('questions.json',json.dumps(document),'application/json')})
        self.assertEqual(imported.status_code,200,imported.text)
        self.assertTrue(imported.json()['report']['questions'][0]['dismissed'])


    def test_manual_question_creation_validates_analysis_table_column_and_duplicates(self):
        payload={'analysis_id':'unknown','table':'mesures','column':None,'question':'Quelle est la cadence attendue ?'}
        self.assertEqual(self.client.post(self.base+'/questions',json=payload).status_code,409)
        state=self.analyze();payload['analysis_id']=state['report']['id']
        for change in ({'table':'inconnue'},{'column':'inconnue'},{'question':'   '},{'question':'x'*4001},{'origin':'manual'}):
            with self.subTest(change=list(change)):
                self.assertEqual(self.client.post(self.base+'/questions',json={**payload,**change}).status_code,422)
        self.assertEqual(self.client.post(self.base+'/questions',json={**payload,'analysis_id':'ancienne'}).status_code,409)
        response=self.client.post(self.base+'/questions',json=payload)
        self.assertEqual(response.status_code,201,response.text)
        questions=response.json()['report']['questions']
        manual=next(item for item in questions if item.get('origin')=='manual')
        self.assertEqual((manual['table'],manual['column'],manual['count'],manual['answer_revision']),('mesures','—',None,0))
        self.assertEqual({item['id'] for item in questions if item.get('origin')!='manual'},{item['id'] for item in state['report']['questions']})
        self.assertEqual(response.json()['report']['id'],state['report']['id'])
        self.assertTrue(response.json()['ready'])
        self.assertEqual(self.client.post(self.base+'/questions',json=payload).status_code,409)
        samples=self.client.get(self.base+f"/questions/{manual['id']}/samples?limit=2")
        self.assertEqual(samples.status_code,200,samples.text)
        self.assertEqual(samples.json()['scope'],'table-preview');self.assertEqual(len(samples.json()['rows']),2)
        self.assertIsNone(samples.json()['anomaly_count'])
        with self.engine.connect() as connection:
            event=connection.execute(sa.select(db.history.c.details).where(db.history.c.model_version_id==UUID(self.version),db.history.c.action=='bronze_business_question_added')).scalar_one()
        self.assertEqual(event['question_id'],manual['id'])

    def test_manual_questions_survive_reanalysis_and_all_answer_exchange_formats(self):
        from indusense_api.services import business_questions_markdown,business_questions_pdf
        state=self.analyze()
        response=self.client.post(self.base+'/questions',json={'analysis_id':state['report']['id'],'table':'mesures','column':'value','question':'Pourquoi ces mesures sont-elles constantes ?\nPeut-on confirmer leur unité ?'})
        self.assertEqual(response.status_code,201,response.text)
        manual=next(item for item in response.json()['report']['questions'] if item.get('origin')=='manual')
        identity=manual['id']
        for format in ('json','md','pdf'):
            exported=self.client.get(self.base+'/questions/export?format='+format)
            self.assertEqual(exported.status_code,200)
            document=exported.json() if format=='json' else (business_questions_markdown.read(exported.content) if format=='md' else business_questions_pdf.read(exported.content))
            question=next(item for item in document['questions'] if item['id']==identity)
            self.assertEqual(question['question'],manual['question']);self.assertIsNone(question['count'])
            if format=='md':self.assertNotIn('**Observations :** None',exported.text)
            # Réimporter réellement chaque format avec une nouvelle réponse.
            question['answer']='Réponse importée depuis '+format
            if format=='json':content=json.dumps(document)
            elif format=='md':content=business_questions_markdown.export(document)
            else:content=business_questions_pdf.export(document)
            imported=self.client.post(self.base+'/questions/import',files={'file':('questions.'+format,content)})
            self.assertEqual(imported.status_code,200,imported.text)
            updated=next(item for item in imported.json()['report']['questions'] if item['id']==identity)
            self.assertEqual(updated['answer'],question['answer'])
        repeated=self.analyze()
        retained=next(item for item in repeated['report']['questions'] if item['id']==identity)
        self.assertEqual(retained['answer'],'Réponse importée depuis pdf')
        self.assertEqual(retained['question'],manual['question']);self.assertEqual(retained['origin'],'manual')
        self.assertEqual(retained['answer_revision'],3)
        payload={'analysis_id':repeated['report']['id'],'answers':[{'id':identity,'answer':'Question déjà résolue en atelier métier.','revision':3,'dismissed':True}]}
        dismissed=self.client.post(self.base+'/questions/answers',json=payload)
        self.assertEqual(dismissed.status_code,200,dismissed.text)
        saved=next(item for item in self.analyze()['report']['questions'] if item['id']==identity)
        self.assertTrue(saved['dismissed']);self.assertEqual(saved['answer'],payload['answers'][0]['answer'])
        root=self.root/self.state()['archive_directory']/'bronze/artifacts'
        for area in ('analyses','final-reports'):
            report=json.loads((root/area/'report.json').read_text())
            self.assertEqual(next(item for item in report['questions'] if item['id']==identity)['answer'],saved['answer'])
            self.assertIn(manual['question'],(root/area/'report.md').read_text())
        self.assertEqual(self.client.post(self.base+'/validate').status_code,200)

    def test_manual_questions_require_writable_version_and_do_not_change_bronze(self):
        state=self.analyze();before=self.state()
        target=bronze_storage.version_engine(self.engine,self.target_name)
        try:
            with target.connect() as connection:rows_before=connection.execute(sa.text('SELECT * FROM "1-bronze".mesures ORDER BY _row_number')).all()
            response=self.client.post(self.base+'/questions',json={'analysis_id':state['report']['id'],'table':'mesures','column':'value','question':'Cette unité est-elle confirmée ?'})
            self.assertEqual(response.status_code,201,response.text)
            with target.connect() as connection:self.assertEqual(connection.execute(sa.text('SELECT * FROM "1-bronze".mesures ORDER BY _row_number')).all(),rows_before)
        finally:target.dispose()
        self.assertEqual(self.state()['files'][0]['saved_yaml'],before['files'][0]['saved_yaml'])
        with self.engine.begin() as connection:connection.execute(db.model_versions.update().where(db.model_versions.c.id==UUID(self.version)).values(read_only=True))
        self.assertEqual(self.client.post(self.base+'/questions',json={'analysis_id':state['report']['id'],'table':'mesures','question':'Nouvelle question interdite'}).status_code,409)


class BronzeTableAssessmentTests(PostgresWorkflowCase):
    legacy_fixture=False
    state=BronzeV2Tests.state
    create=BronzeV2Tests.create
    remove_target=BronzeV2Tests.remove_target

    def setUp(self):
        super().setUp();self.model_name='bronze_v2_test_tables_'+uuid4().hex[:10]
        with self.engine.begin() as connection:connection.execute(db.models.update().where(db.models.c.id==UUID(self.model['id'])).values(name=self.model_name))
        self.base=f'/api/model-versions/{self.version}/bronze';self.target_name=bronze_storage.normalized_name(self.model_name)
        self.addCleanup(self.remove_target)
        response=self.client.post(self.base+'/files',files=[('files',('first.csv',b'id,value\n001,2\n002,2\n003,7\n')),('files',('second.csv',b'id,value\n001,3\n002,3\n003,8\n'))],data={'manifest':json.dumps([{'dataset_name':'premiere'},{'dataset_name':'seconde'}])})
        self.assertEqual(response.status_code,200,response.text)
        response=self.client.post(self.base+'/contracts/load',json={'files':[{'id':file['id'],'mode':'generate'} for file in self.state()['files']]})
        self.assertEqual(response.status_code,200,response.text)
        entries=[]
        for file in self.state()['files']:
            config=yaml.safe_load(file['loaded_yaml']);config['target']['natural_key']=['id']
            config['columns']=[{'source_name':'id','target_name':'id','type':'IDENTIFIER','silver_type':'TEXT'},{'source_name':'value','target_name':'value','type':'INTEGER','silver_type':'BIGINT'}]
            entries.append({'id':file['id'],'yaml':yaml.safe_dump(config),'revision':file['revision']})
        response=self.client.post(self.base+'/contracts/save',json={'files':entries});self.assertEqual(response.status_code,200,response.text)
        for endpoint in ('/identities/generate','/identities/confirm'):
            response=self.client.post(self.base+endpoint);self.assertEqual(response.status_code,200,response.text)
        response=self.client.post(self.base+'/migrations/generate');self.assertEqual(response.status_code,200,response.text)
        response=self.client.post(self.base+'/migrations/approve',json={'hash':response.json()['hash']});self.assertEqual(response.status_code,200,response.text)
        response=self.create();self.assertEqual(response.status_code,200,response.text)

    def analyze_table(self,name,settings):
        response=self.client.post(self.base+'/deep-analysis',json={'table':name,'options':settings})
        self.assertEqual(response.status_code,200,response.text)
        return response.json()

    def test_table_runs_accumulate_and_column_settings_override_only_their_column(self):
        settings={'tables':{'premiere':{'methods':['iqr'],'iqr':2,'columns':{'value':{'methods':['mad'],'mad':4}}},'seconde':{'methods':['zscore'],'zscore':5}}}
        first=self.analyze_table('premiere',settings)
        self.assertEqual(set(first['report']['tables']),{'premiere'});self.assertFalse(first['ready'])
        self.assertEqual(self.client.post(self.base+'/validate').status_code,409)
        methods=[method for method in first['report']['methods'] if method['method']!='missing-values']
        self.assertEqual([(method['column'],method['method'],method['parameters']['threshold']) for method in methods],[('value','mad',4)])
        second=self.analyze_table('seconde',settings)
        self.assertTrue(second['ready']);self.assertEqual(set(second['current_tables']),{'premiere','seconde'})
        self.assertTrue(any(method['table']=='seconde' and method['method']=='zscore' and method['parameters']['threshold']==5 for method in second['report']['methods']))
        self.assertEqual(self.client.post(self.base+'/validate').status_code,200)

    def test_changed_settings_invalidate_only_affected_table_results(self):
        settings=self.client.get(self.base+'/deep-analysis').json()['defaults']
        self.analyze_table('premiere',settings);self.analyze_table('seconde',settings)
        settings['tables']['premiere']['iqr']=9
        state=self.analyze_table('seconde',settings)
        self.assertFalse(state['ready']);self.assertEqual(state['current_tables'],['seconde'])
        self.assertTrue(self.analyze_table('premiere',settings)['ready'])

    def test_unknown_tables_columns_and_invalid_parameters_are_rejected(self):
        for payload in ({'table':'unknown'},{'options':{'tables':{'unknown':{}}}},{'options':{'tables':{'premiere':{'columns':{'unknown':{}}}}}},{'options':{'tables':{'premiere':{'columns':{'value':{'iqr':0}}}}}}):
            with self.subTest(payload=payload):self.assertEqual(self.client.post(self.base+'/deep-analysis',json=payload).status_code,422)

    def test_suggestions_profile_one_table_without_changing_data_or_saved_settings(self):
        before=self.state()
        response=self.client.post(self.base+'/deep-analysis/suggestions',json={'table':'premiere'})
        self.assertEqual(response.status_code,200,response.text);proposal=response.json()
        self.assertEqual(proposal['table'],'premiere');self.assertEqual(proposal['profile']['rows'],3)
        self.assertEqual(set(proposal['columns']),{'id','value'})
        self.assertFalse(proposal['columns']['id']['methods']['rare-frequency']['applicable'])
        self.assertEqual(self.state()['files'][0]['saved_yaml'],before['files'][0]['saved_yaml'])
        self.assertIsNone(self.client.get(self.base+'/deep-analysis').json()['report'])
        self.assertFalse(self.state()['can_validate'])
        analyzed=self.analyze_table('premiere',{'tables':{'premiere':proposal['settings']}})
        self.assertEqual(analyzed['report']['settings']['tables']['premiere'],proposal['settings'])
        self.assertEqual(self.client.post(self.base+'/deep-analysis/suggestions',json={'table':'unknown'}).status_code,422)
