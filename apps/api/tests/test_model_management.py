"""Transfert et suppression sur PostgreSQL et fichiers entièrement isolés."""
import hashlib
import io
import json
import os
import time
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4
import zipfile

import sqlalchemy as sa
from psycopg import sql

from test_bronze import PostgresWorkflowCase
from test_bronze_v2 import BronzeV2Tests
from test_silver_v2 import SilverV2Tests
from indusense_api import catalog as db
from indusense_api.services import bronze_storage as storage, model_archive


class ModelManagementTests(PostgresWorkflowCase):
    legacy_fixture = False
    stage = BronzeV2Tests.stage
    save = BronzeV2Tests.save
    state = BronzeV2Tests.state
    create = BronzeV2Tests.create
    bronze = SilverV2Tests.bronze
    contract = SilverV2Tests.contract
    prepare = SilverV2Tests.prepare
    wait_run = SilverV2Tests.wait_run

    def setUp(self):
        super().setUp()
        self.model_name = 'management_test_' + uuid4().hex[:12]
        self.target_name = storage.normalized_name(self.model_name)
        with self.engine.begin() as connection:
            connection.execute(db.models.update().where(db.models.c.id == UUID(self.model['id'])).values(name=self.model_name))
        self.base = f'/api/model-versions/{self.version}/bronze'
        self.addCleanup(self.drop_database, self.target_name)

    def drop_database(self, name):
        assert name.startswith(('management_test_', 'import_test_'))
        with self.admin() as admin:
            admin.execute(sql.SQL('DROP DATABASE IF EXISTS {} WITH (FORCE)').format(sql.Identifier(name)))

    def export(self):
        deadline = time.monotonic() + 5
        while True:
            response = self.client.get(f"/api/models/{self.model['id']}/export")
            if response.status_code != 409 or time.monotonic() >= deadline: break
            time.sleep(.02)
        self.assertEqual(response.status_code, 200, response.text[:300] if response.status_code != 200 else '')
        self.assertEqual(response.headers['content-type'], 'application/zip')
        return response.content

    def imported(self, content):
        name = 'import_test_' + uuid4().hex[:10]
        response = self.client.post('/api/models/import', files={'file': ('model.zip', content)}, data={'name': name})
        self.assertEqual(response.status_code, 201, response.text)
        result = response.json()
        with self.engine.connect() as connection:
            names = set(connection.scalars(sa.select(db.preparations.c.database_name).join(db.model_versions).where(db.model_versions.c.model_id == UUID(result['id'])))) - {None}
        for database in names: self.addCleanup(self.drop_database, database)
        return result

    def delete(self, model_id=None, version_id=None, confirmation=None):
        return self.client.request('DELETE', f'/api/model-versions/{version_id}' if version_id else f"/api/models/{model_id or self.model['id']}",
                                   json={'confirmation': confirmation or self.model_name})

    def test_draft_roundtrip_keeps_sources_and_creates_independent_ids(self):
        file = self.stage()
        content = self.export()
        preview = self.client.post('/api/models/import/preview', files={'file': ('model.zip', content)})
        self.assertEqual(preview.status_code, 200, preview.text)
        self.assertEqual(preview.json()['versions'], 1)
        duplicate = self.client.post('/api/models/import', files={'file': ('model.zip', content)}, data={'name': self.model_name})
        self.assertEqual(duplicate.status_code, 409, duplicate.text)
        result = self.imported(content)
        models = self.client.get('/api/models').json()
        imported = next(model for model in models if model['id'] == result['id'])
        new_version = imported['versions'][0]['id']
        self.assertNotEqual(new_version, self.version)
        state = self.client.get(f'/api/model-versions/{new_version}/bronze').json()
        self.assertNotEqual(state['files'][0]['id'], file['id'])
        self.assertEqual(state['files'][0]['sha256'], file['sha256'])
        source = self.root / state['archives'][0]['path']
        self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), file['sha256'])
        deleted = self.delete(model_id=result['id'], confirmation=result['name'])
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertFalse(source.exists())
        self.assertEqual(len(self.state()['files']), 1)

    def test_loaded_bronze_roundtrip_preserves_cells_and_receipts(self):
        self.stage(); self.save(); self.create()
        analysis = self.client.post(self.base + '/deep-analysis', json={})
        self.assertEqual(analysis.status_code, 200, analysis.text)
        original = self.state()
        result = self.imported(self.export())
        imported = next(model for model in self.client.get('/api/models').json() if model['id'] == result['id'])
        new_version = imported['versions'][0]['id']
        response = self.client.get(f'/api/model-versions/{new_version}/bronze')
        self.assertEqual(response.status_code, 200, response.text)
        restored = response.json()
        self.assertTrue(restored['data_ready'])
        self.assertTrue(restored['analysis_ready'])
        self.assertTrue(restored['can_validate'])
        self.assertEqual(restored['dataset']['valid'], original['dataset']['valid'])
        target = storage.version_engine(self.engine, restored['database_name'])
        old_target = storage.version_engine(self.engine, self.target_name)
        try:
            with target.connect() as connection, old_target.connect() as old:
                statement = sa.text('SELECT id_raw,value_raw,id,value,_row_checksum FROM "1-bronze".mesures ORDER BY _row_number')
                self.assertEqual(connection.execute(statement).all(), old.execute(statement).all())
        finally: target.dispose(); old_target.dispose()
        validation = self.client.post(f'/api/model-versions/{new_version}/bronze/validate')
        self.assertEqual(validation.status_code, 200, validation.text)
        deleted = self.delete(model_id=result['id'], confirmation=result['name'])
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertEqual(deleted.json()['warnings'], [])
        self.assertTrue(self.state()['data_ready'])

    def test_delete_version_preserves_other_versions_and_recreates_after_last(self):
        self.stage(); self.save(); self.create()
        other = self.client.post(f"/api/models/{self.model['id']}/versions", json={}).json()
        first_base = self.base
        self.base = f"/api/model-versions/{other['id']}/bronze"
        self.stage(); self.save(); self.create()
        self.base = first_base
        self.assertEqual(self.delete(version_id=self.version, confirmation='wrong').status_code, 422)
        deleted = self.delete(version_id=self.version, confirmation='Version 1')
        self.assertEqual(deleted.status_code, 200, deleted.text)
        self.assertEqual(deleted.json()['warnings'], [])
        self.assertEqual(self.client.get(f"/api/model-versions/{other['id']}").status_code, 200)
        target = storage.version_engine(self.engine, self.target_name)
        try:
            with target.connect() as connection:
                self.assertNotIn('1-bronze', sa.inspect(connection).get_schema_names())
                self.assertEqual(connection.scalar(sa.text('SELECT count(*) FROM "2-bronze".mesures')), 4)
        finally: target.dispose()
        self.assertEqual(self.delete(version_id=other['id'], confirmation='Version 2').status_code, 200)
        created = self.client.post(f"/api/models/{self.model['id']}/versions", json={})
        self.assertEqual(created.status_code, 201, created.text)

    def test_archives_above_the_default_body_limit_can_be_reimported(self):
        self.stage()
        directory = self.root / self.state()['archive_directory'] / 'gold/artifacts'
        directory.mkdir(parents=True)
        (directory / 'payload.bin').write_bytes(os.urandom(1100000))
        content = self.export()
        self.assertGreater(len(content), 1024 * 1024)
        preview = self.client.post('/api/models/import/preview', files={'file':('model.zip', content)})
        self.assertEqual(preview.status_code, 200, preview.text)
        result = self.imported(content)
        self.assertEqual(result['versions'], 1)

    def test_pending_jobs_block_deletion_and_export(self):
        with self.engine.begin() as connection:
            connection.execute(db.bronze_executions.insert().values(id=uuid4(), model_version_id=UUID(self.version), status='QUEUED', phase='Test', body={}))
        self.assertEqual(self.delete().status_code, 409)
        self.assertEqual(self.client.get(f"/api/models/{self.model['id']}/export").status_code, 409)

    def test_archive_tampering_paths_and_untrusted_types_are_rejected(self):
        self.stage(); self.save(); self.create()
        content = self.export()
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            members = {name: archive.read(name) for name in archive.namelist()}
        cases = []
        altered = dict(members); altered[next(name for name in altered if name.startswith('files/'))] = b'changed'; cases.append(altered)
        traversal = dict(members); traversal['../../escape'] = b'bad'; cases.append(traversal)
        manifest = json.loads(members['manifest.json'])
        manifest['databases'][0]['tables'][0]['columns'][0]['type'] = 'text); DROP SCHEMA bronze CASCADE; --'
        unsafe = dict(members); unsafe['manifest.json'] = json.dumps(manifest).encode(); cases.append(unsafe)
        for case in cases:
            stream = io.BytesIO()
            with zipfile.ZipFile(stream, 'w') as archive:
                for name, data in case.items(): archive.writestr(name, data)
            response = self.client.post('/api/models/import/preview', files={'file': ('bad.zip', stream.getvalue())})
            self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.count(db.models), 1)

    def test_import_failure_rolls_back_catalogue_files_and_database(self):
        self.stage(); self.save(); self.create()
        content = self.export()
        folders = set((self.root / 'datas/ingestion').iterdir())
        with patch.object(model_archive, 'restore_tables', side_effect=ValueError('Import interrompu')):
            response = self.client.post('/api/models/import', files={'file': ('model.zip', content)}, data={'name': 'import_test_failed'})
        self.assertEqual(response.status_code, 422, response.text)
        self.assertEqual(self.count(db.models), 1)
        self.assertEqual(set((self.root / 'datas/ingestion').iterdir()), folders)

    def test_silver_roundtrip_preserves_quarantine_and_can_finish_review(self):
        self.bronze()
        state, _ = self.prepare(self.contract())
        self.assertEqual(state['runs'][0]['status'], 'REVIEW')
        result = self.imported(self.export())
        imported = next(model for model in self.client.get('/api/models').json() if model['id'] == result['id'])
        new_version = imported['versions'][0]['id']
        base = f'/api/model-versions/{new_version}/silver/v2'
        restored = self.client.get(base)
        self.assertEqual(restored.status_code, 200, restored.text)
        self.assertEqual({key:value for key,value in restored.json()['metrics']['mesures'].items() if key != 'by_primary_batch'},
                         {key:value for key,value in state['metrics']['mesures'].items() if key != 'by_primary_batch'})
        self.assertEqual(list(restored.json()['metrics']['mesures']['by_primary_batch'].values()), list(state['metrics']['mesures']['by_primary_batch'].values()))
        issue = self.client.get(base + '/quarantine').json()['rows'][0]
        fixed = self.client.post(base + f"/quarantine/{issue['row_id']}/resolve", json={'action':'reintegrate', 'reason':'Valeur vérifiée après import', 'values':{'value':'3'}})
        self.assertEqual(fixed.status_code, 200, fixed.text)
        self.assertTrue(fixed.json()['resolved'], fixed.text)
        validated = self.client.post(base + '/validate')
        self.assertEqual(validated.status_code, 200, validated.text)
        self.assertEqual(validated.json()['status'], 'ingestion-gold')
        self.assertEqual(self.client.get(self.silver).json()['metrics']['mesures']['pending'], 1)
        exported = self.client.get(f"/api/models/{result['id']}/export")
        self.assertEqual(exported.status_code, 200, exported.text[:100] if exported.status_code != 200 else '')
        again = self.client.post('/api/models/import/preview', files={'file':('copy.zip', exported.content)})
        self.assertEqual(again.status_code, 200, again.text)

    def test_delete_model_keeps_sources_shared_with_another_model(self):
        other = self.client.post('/api/models', json={'name':'Autre modèle'}).json()
        source_id = uuid4()
        content = b'id,value\n001,2\n'
        snapshots = []
        with self.engine.begin() as connection:
            connection.execute(db.sources.insert().values(id=source_id, sha256=hashlib.sha256(content).hexdigest(), size_bytes=len(content), content=content))
            for model in (self.model, other):
                dataset_id, snapshot_id = uuid4(), uuid4()
                snapshots.append(snapshot_id)
                connection.execute(db.datasets.insert().values(id=dataset_id, model_id=UUID(model['id']), name='mesures'))
                connection.execute(db.dataset_versions.insert().values(id=snapshot_id, dataset_id=dataset_id, source_id=source_id, number=1, filename='source.csv', format='csv', types_catalog={}, summary={}, report='Rapport'))
                connection.execute(db.bindings.insert().values(model_version_id=UUID(model['version_id']), dataset_id=dataset_id, dataset_version_id=snapshot_id))
                connection.execute(db.rows.insert().values(dataset_version_id=snapshot_id, table_name='data', row_number=1, data={'id':'001','value':'2'}))
        self.assertEqual(self.count(db.sources), 1)
        response = self.delete()
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(self.count(db.sources), 1)
        snapshot = snapshots[1]
        with self.engine.connect() as connection:
            self.assertEqual(connection.scalar(sa.select(db.rows.c.data).where(db.rows.c.dataset_version_id == snapshot))['id'], '001')
