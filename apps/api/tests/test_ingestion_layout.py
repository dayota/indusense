"""Migration de fichiers historiques dans une base et un dossier temporaires."""
from uuid import UUID,uuid4

import sqlalchemy as sa

from test_bronze import PostgresWorkflowCase
from test_bronze_v2 import BronzeV2Tests
from indusense_api import catalog as db
from indusense_api.services import bronze_storage,ingestion_layout
from indusense_ingestion.bronze_sources import FilesystemSourceInspector
from indusense_ingestion.bronze_domain import SourceSpec


class IngestionLayoutTests(PostgresWorkflowCase):
    legacy_fixture=False
    remove_target=BronzeV2Tests.remove_target
    state=BronzeV2Tests.state
    stage=BronzeV2Tests.stage
    save=BronzeV2Tests.save
    create=BronzeV2Tests.create

    def setUp(self):
        super().setUp()
        self.model_name='bronze_v2_test_layout_'+uuid4().hex[:12]
        with self.engine.begin() as connection:connection.execute(db.models.update().where(db.models.c.id==UUID(self.model['id'])).values(name=self.model_name))
        self.base=f'/api/model-versions/{self.version}/bronze'
        self.target_name=bronze_storage.normalized_name(self.model_name)
        self.addCleanup(self.remove_target)

    def test_migration_preserves_sealed_recipes_originals_and_references_and_is_idempotent(self):
        self.stage();self.save();self.assertEqual(self.create().status_code,200)
        state=self.state();directory=self.root/state['archive_directory'];frozen=state['files'][0]['saved_yaml']
        for area,old in [('inputs','inputs'),('contracts','_contracts'),('artifacts','artifacts')]:
            (directory/'bronze'/area).rename(directory/old)
        latest=directory.parent/'_contracts/bronze'
        for path in latest.iterdir():path.rename(latest.parent/path.name)
        latest.rmdir()
        with self.engine.begin() as connection:
            for archive in connection.execute(sa.select(db.source_archives)).mappings().all():
                connection.execute(db.source_archives.update().where(db.source_archives.c.id==archive['id']).values(path=archive['path'].replace('/bronze/inputs/','/inputs/')))
            for file in connection.execute(sa.select(db.preparation_files)).mappings().all():
                summary=dict(file['summary']);summary['identity_path']=summary['identity_path'].replace('/bronze/artifacts/','/artifacts/')
                connection.execute(db.preparation_files.update().where(db.preparation_files.c.id==file['id']).values(summary=summary))
            for batch in state['batches']:
                old=self.root/'artifacts/bronze'/batch['batch_id'];old.parent.mkdir(parents=True,exist_ok=True)
                (directory/'artifacts'/batch['batch_id']).rename(old)
                connection.execute(db.ingestion_batches_log.update().where(db.ingestion_batches_log.c.batch_id==UUID(batch['batch_id'])).values(artifact_path=str(old.relative_to(self.root))))
        dry=ingestion_layout.migrate(self.engine,self.root)
        self.assertFalse(dry['applied']);self.assertTrue(dry['files'])
        self.assertTrue((directory/'inputs/sample.csv').exists())
        migrated=ingestion_layout.migrate(self.engine,self.root,apply=True)
        self.assertTrue(migrated['applied']);self.assertFalse((directory/'inputs').exists())
        self.assertEqual(self.state()['files'][0]['saved_yaml'],frozen)
        archive=self.state()['archives'][0]
        self.assertIn('/bronze/inputs/',archive['path'])
        self.assertEqual(self.client.get(self.base+f"/files/{archive['id']}/preview").status_code,200)
        source=SourceSpec('/'+archive['path'].replace('/bronze/inputs/','/inputs/'),'CSV','utf-8',None,',','\n')
        self.assertEqual(FilesystemSourceInspector(self.root).path(source),self.root/archive['path'])
        self.assertEqual(ingestion_layout.migrate(self.engine,self.root,apply=True)['files'],[])

    def test_conflicting_destination_is_rejected_without_modifying_original(self):
        self.stage()
        directory=self.root/self.state()['archive_directory'];original=directory/'bronze/inputs/sample.csv'
        old=directory/'inputs/sample.csv';old.parent.mkdir();old.write_bytes(b'different')
        with self.assertRaisesRegex(ValueError,'Conflit'):ingestion_layout.migrate(self.engine,self.root,apply=True)
        self.assertEqual(old.read_bytes(),b'different');self.assertNotEqual(original.read_bytes(),b'different')
