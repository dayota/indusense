"""Journal API persistant : isolation, pagination et visibilité pendant le traitement."""
from uuid import UUID, uuid4

from test_bronze import PostgresWorkflowCase
from indusense_api.services import execution_logs


class ExecutionLogTests(PostgresWorkflowCase):
    legacy_fixture = False

    def setUp(self):
        super().setUp()
        self.version_id = UUID(self.version)
        self.run_id = uuid4()
        self.url = f'/api/model-versions/{self.version}/execution-logs'

    def emit(self, message, *, stage='bronze', run_id=None, status='RUNNING'):
        with self.engine.begin() as connection:
            execution_logs.append(connection, self.version_id, stage, run_id or self.run_id, message, status)

    def test_cursor_captures_steps_between_polls_without_duplicates(self):
        self.emit('Lecture des sources')
        self.emit('Typage des colonnes')
        self.emit('Rapport terminé', status='SUCCESS')
        query = {'stage': 'bronze', 'execution_id': str(self.run_id), 'limit': 2}
        first = self.client.get(self.url, params=query)
        self.assertEqual(first.status_code, 200, first.text)
        page = first.json()
        self.assertEqual([item['message'] for item in page['items']], ['Lecture des sources', 'Typage des colonnes'])
        self.assertTrue(page['has_more'])
        second = self.client.get(self.url, params={**query, 'after': page['cursor']}).json()
        self.assertEqual(second['items'][0]['message'], 'Rapport terminé')
        self.assertEqual(second['items'][0]['level'], 'success')
        self.assertFalse(second['has_more'])
        self.assertEqual(self.client.get(self.url, params={**query, 'after': second['cursor']}).json()['items'], [])
        self.emit('Nouvel événement')
        next_page = self.client.get(self.url, params={**query, 'after': second['cursor']}).json()
        self.assertEqual([item['message'] for item in next_page['items']], ['Nouvel événement'])

    def test_filters_isolate_versions_stages_runs_and_operations(self):
        self.emit('Bronze courant')
        self.emit('Autre exécution', run_id=uuid4())
        self.emit('Silver', stage='silver')
        other = self.client.post('/api/models', json={'name': 'Autre modèle'}).json()
        with self.engine.begin() as connection:
            execution_logs.append(connection, UUID(other['version_id']), 'bronze', self.run_id, 'Autre version')
        page = self.client.get(self.url, params={'stage': 'bronze', 'execution_id': str(self.run_id), 'operation': 'ingestion'}).json()
        self.assertEqual([item['message'] for item in page['items']], ['Bronze courant'])
        self.assertEqual(self.client.get(self.url, params={'stage': 'bronze', 'operation': 'analysis'}).json()['items'], [])

    def test_analysis_start_is_visible_before_completion_and_errors_are_generic(self):
        with execution_logs.track(self.engine, self.version_id, 'silver', 'Simulation en cours'):
            page = self.client.get(self.url, params={'stage': 'silver', 'operation': 'analysis'}).json()
            self.assertEqual([item['message'] for item in page['items']], ['Simulation en cours'])
        page = self.client.get(self.url, params={'stage': 'silver', 'operation': 'analysis'}).json()
        self.assertEqual(page['items'][-1]['status'], 'SUCCESS')
        with self.assertRaises(ValueError):
            with execution_logs.track(self.engine, self.version_id, 'silver', 'Autre simulation'):
                raise ValueError('Une valeur source confidentielle')
        page = self.client.get(self.url, params={'stage': 'silver', 'operation': 'analysis'}).json()
        self.assertEqual(page['items'][-1]['level'], 'error')
        self.assertNotIn('confidentielle', str(page))

    def test_invalid_scope_and_cursor_are_rejected(self):
        self.assertEqual(self.client.get(self.url,params={'stage':'gold'}).status_code,200)
        for query in [{'stage': 'promotion'}, {'stage': 'bronze', 'after': -1}, {'stage': 'bronze', 'limit': 201}, {'stage': 'bronze', 'execution_id': 'bad'}]:
            self.assertEqual(self.client.get(self.url, params=query).status_code, 422)
        self.assertEqual(self.client.get(f'/api/model-versions/{uuid4()}/execution-logs?stage=bronze').status_code, 404)
