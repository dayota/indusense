"""Même gestion de recettes qu’en Bronze, pour le contrat Silver global."""
import copy
from uuid import UUID,uuid4
import sqlalchemy as sa
import yaml
from test_bronze import PostgresWorkflowCase
from test_bronze_v2 import BronzeV2Tests
from test_silver_v2 import SilverV2Tests
from indusense_api import catalog as db
from indusense_api.services import bronze_storage as storage


class SilverContractEditorTests(PostgresWorkflowCase):
    legacy_fixture=False
    stage=BronzeV2Tests.stage
    save=BronzeV2Tests.save
    state=BronzeV2Tests.state
    create=BronzeV2Tests.create
    remove_target=BronzeV2Tests.remove_target
    bronze=SilverV2Tests.bronze
    contract=SilverV2Tests.contract
    prepare=SilverV2Tests.prepare
    wait_run=SilverV2Tests.wait_run

    def setUp(self):
        super().setUp();self.model_name='bronze_v2_test_editor_'+uuid4().hex[:12]
        with self.engine.begin() as connection:connection.execute(db.models.update().where(db.models.c.id==UUID(self.model['id'])).values(name=self.model_name))
        self.base=f'/api/model-versions/{self.version}/bronze';self.target_name=storage.normalized_name(self.model_name);self.addCleanup(self.remove_target)
        self.bronze()
        self.directory=self.root/self.state()['archive_directory']
        self.common=self.directory.parent/'_contracts/silver'

    def put(self,version):
        config=self.contract();config['version']=version
        self.common.mkdir(parents=True,exist_ok=True)
        path=self.common/f'silver-{version}.yml';path.write_text(yaml.safe_dump(config,allow_unicode=True,sort_keys=False))
        return config,path

    def test_new_contract_is_editable_proposal_without_writing_anything(self):
        response=self.client.get(self.silver+'/contracts/editor');self.assertEqual(response.status_code,200,response.text)
        editor=response.json();self.assertFalse(editor['existing']);self.assertFalse(editor['saved']);self.assertEqual(editor['config']['version'],'1.0.0')
        self.assertFalse((self.directory/'silver/contracts').exists());self.assertIsNone(self.client.get(self.silver).json()['config'])
        self.assertEqual(self.client.get(self.silver+'/contracts/download').status_code,404)

    def test_only_latest_semantic_version_is_loaded_and_reuse_creates_the_snapshot(self):
        self.put('1.9.9');config,path=self.put('1.10.0');before=path.read_bytes()
        response=self.client.get(self.silver+'/contracts/editor');self.assertEqual(response.status_code,200,response.text)
        editor=response.json();self.assertTrue(editor['existing']);self.assertFalse(editor['saved']);self.assertEqual(editor['config'],config)
        self.assertTrue(editor['path'].endswith('/_contracts/silver/silver-1.10.0.yml'))
        download=self.client.get(self.silver+'/contracts/download');self.assertEqual(download.status_code,200);self.assertEqual(yaml.safe_load(download.text),config)
        self.assertIsNone(self.client.get(self.silver).json()['config'])
        response=self.client.post(self.silver+'/contracts',json={'config':config,'revision':0});self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(path.read_bytes(),before)
        self.assertEqual(yaml.safe_load((self.directory/'silver/contracts/silver-1.10.0.yml').read_text()),config)
        editor=self.client.get(self.silver+'/contracts/editor').json();self.assertTrue(editor['saved']);self.assertTrue(editor['path'].endswith('/silver/contracts/silver-1.10.0.yml'))
        self.assertEqual([item.name for item in self.common.glob('*.yml')],['silver-1.10.0.yml'])

    def test_empty_optional_description_can_be_validated_saved_and_reloaded(self):
        proposal=self.client.get(self.silver+'/contracts/editor').json()['config']
        self.assertEqual(proposal['description'],'');self.assertNotIn('justification',proposal)
        config=self.contract();config.pop('justification');config['description']=''
        response=self.client.post(self.silver+'/contracts/validate',json={'config':config,'revision':0})
        self.assertEqual(response.status_code,200,response.text)
        response=self.client.post(self.silver+'/contracts',json={'config':config,'revision':0})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(self.client.get(self.silver+'/contracts/editor').json()['config'],config)
        self.assertEqual(yaml.safe_load((self.directory/'silver/contracts/silver-1.0.0.yml').read_text()),config)

    def test_older_contract_and_same_version_overwrite_are_refused(self):
        config,path=self.put('1.2.0');before=path.read_bytes()
        older=copy.deepcopy(config);older['version']='1.1.0'
        response=self.client.post(self.silver+'/contracts',json={'config':older,'revision':0});self.assertEqual(response.status_code,422,response.text);self.assertIn('plus récente',response.text)
        altered=copy.deepcopy(config);altered['justification']='Autre contenu sans nouvelle version'
        response=self.client.post(self.silver+'/contracts',json={'config':altered,'revision':0});self.assertEqual(response.status_code,422,response.text)
        self.assertEqual(path.read_bytes(),before);self.assertIsNone(self.client.get(self.silver).json()['config'])
        self.assertFalse((self.directory/'silver/contracts/silver-1.2.0.yml').exists())

    def test_new_patch_keeps_the_old_snapshot_and_cannot_reuse_a_stale_revision(self):
        config=self.contract()
        self.assertEqual(self.client.post(self.silver+'/contracts',json={'config':config,'revision':0}).status_code,200)
        old=(self.directory/'silver/contracts/silver-1.0.0.yml').read_bytes()
        updated=copy.deepcopy(config);updated['version']='1.0.1';updated['justification']='Précision justifiée'
        response=self.client.post(self.silver+'/contracts',json={'config':updated,'revision':1});self.assertEqual(response.status_code,200,response.text)
        self.assertEqual((self.directory/'silver/contracts/silver-1.0.0.yml').read_bytes(),old)
        self.assertEqual([path.name for path in self.common.glob('*.yml')],['silver-1.0.1.yml'])
        self.assertEqual(self.client.post(self.silver+'/contracts',json={'config':updated,'revision':1}).status_code,409)
        self.assertEqual(self.client.get(self.silver+'/contracts/editor').json()['config'],updated)

    def test_frozen_current_version_is_read_from_its_snapshot_even_if_model_latest_changes(self):
        config=self.contract();state,_=self.prepare(config)
        self.assertEqual(state['state'],'prepared')
        _,path=self.put('9.0.0');path.write_text('broken: yaml\n')
        response=self.client.get(self.silver+'/contracts/editor');self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.json()['config'],config)
        altered=copy.deepcopy(config);altered['version']='2.0.0'
        self.assertEqual(self.client.post(self.silver+'/contracts',json={'config':altered,'revision':1}).status_code,409)

    def test_invalid_latest_does_not_fall_back_to_an_older_contract(self):
        self.put('1.0.0');config,path=self.put('2.0.0');config['version']='1.0.0';path.write_text(yaml.safe_dump(config))
        response=self.client.get(self.silver+'/contracts/editor');self.assertEqual(response.status_code,422,response.text);self.assertIn('nom de fichier',response.text)

    def test_legacy_recipe_is_reused_then_published_with_its_version(self):
        config,path=self.put('1.0.0');legacy=path.with_name('silver.yml');path.rename(legacy)
        response=self.client.get(self.silver+'/contracts/editor');self.assertEqual(response.status_code,200,response.text)
        self.assertTrue(response.json()['existing']);self.assertTrue(response.json()['path'].endswith('/silver.yml'))
        response=self.client.post(self.silver+'/contracts',json={'config':config,'revision':0});self.assertEqual(response.status_code,200,response.text)
        self.assertFalse(legacy.exists());self.assertEqual(yaml.safe_load(path.read_text()),config)
