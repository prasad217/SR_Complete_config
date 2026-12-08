import base64
import tempfile
import unittest
from pathlib import Path

from catalog import Catalog, Problem
from configuration_consultant import consult
from configuration_store import ConfigurationStore
from llm_gateway import ProviderGateway


class ConsultantTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = Catalog()

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = ConfigurationStore(Path(temporary.name) / 'plans.db')
        self.project = self.store.create_project('owner', 'Consulting')['id']

    def ask(self, message, **extra):
        return consult(self.store, 'owner', self.project, {'message': message, **extra},
                       self.catalog, ProviderGateway(local_enabled=False))

    def test_requirement_creates_draft_and_dependent_turn_recalls_plan(self):
        reply = self.ask('Create a job field called Employee Grade.')
        plan = self.store.inspect('owner', reply['plan'], include_content=True)
        self.assertEqual(plan['state'], 'DRAFT')
        self.assertEqual(plan['content']['proposals'][0]['proposed']['label'], 'Employee Grade')
        self.assertEqual(self.ask('Explain the blockers')['plan'], reply['plan'])
        self.assertEqual(self.store.current_snapshot('owner', self.project)['records'], [])
        self.assertEqual(len(self.store.consultant_history('owner', self.project)), 2)

    def test_cross_project_plan_and_secret_are_rejected(self):
        reply = self.ask('Create a department named Operations')
        other = self.store.create_project('owner', 'Other')['id']
        with self.assertRaisesRegex(Problem, 'this project'):
            consult(self.store, 'owner', other, {'message': 'Explain this plan', 'plan': reply['plan']},
                    self.catalog, ProviderGateway(local_enabled=False))
        with self.assertRaisesRegex(Problem, 'Remove credentials'):
            self.ask('token: example')
        self.assertEqual(self.ask("Don't create a job field called Employee Grade")['kind'], 'clarify')

    def test_contract_and_workbook_scope(self):
        reply = self.ask('Is there a supported API for a job field?')
        self.assertEqual(reply['evidence'][0]['path'], '/configuration/job-properties')
        workbook = Path('templates/SR_Workbench_Synthetic_Mixed_Modules.xlsx').read_bytes()
        reply = self.ask('Check whether these screening questions in the workbook already exist',
                         workbook={'name': 'fixture.xlsx', 'data': base64.b64encode(workbook).decode()})
        self.assertEqual(reply['summary'], {'COMPARE_ONLY': 3})

    def test_unavailable_model_falls_back_without_mutating_project(self):
        reply = consult(self.store, 'owner', self.project, {'message': 'Unsure how to proceed'},
                        self.catalog, ProviderGateway(local_enabled=False), 'fixture')
        self.assertEqual(reply['fallback'], 'LOCAL_MODEL_DISABLED')
        self.assertEqual(reply['kind'], 'clarify')
