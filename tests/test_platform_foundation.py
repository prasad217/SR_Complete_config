import hashlib
import unittest

from assistant import Assistant
from capability_registry import inventory
from catalog import Catalog, Problem, ROOT
from engine import Workspace
from llm_gateway import ProviderGateway


class InventoryTests(unittest.TestCase):
    def test_export_reconciles_catalog_and_preserves_contracts(self):
        catalog = Catalog()
        exported = inventory(catalog)
        operations = exported['operations']
        self.assertEqual(len(operations), catalog.summary()['total'])
        self.assertEqual({op['id'] for op in operations}, set(catalog.operations))
        self.assertEqual(len({(op['method'], op['origin'], op['endpoint']) for op in operations}),
                         len(operations))
        self.assertEqual(exported['summary']['webhook_event_types'], len(exported['webhook_events']))
        self.assertEqual(len(set(exported['webhook_events'])), 54)
        for family, evidence in exported['evidence'].items():
            with self.subTest(family=family):
                file = ROOT / evidence['bundled_file']
                self.assertEqual(evidence['bundled_sha256'], hashlib.sha256(file.read_bytes()).hexdigest())
        for op in operations:
            with self.subTest(operation=op['id']):
                node = exported['contracts'][op['family']]
                for segment in op['operation_pointer'].split('/')[1:]:
                    node = node[segment.replace('~1', '/').replace('~0', '~')]
                self.assertEqual(node.get('requestBody'), op['request_body'])
                self.assertFalse(op['tenant_verified'])
                self.assertIsNone(op['product_entitlement'])
                self.assertIsNone(op['idempotency'])


class ProviderTests(unittest.TestCase):
    class Fixture:
        def __init__(self, intent):
            self.intent = intent
            self.calls = 0

        def models(self):
            self.calls += 1
            return ['test-local']

        def interpret(self, model, text, context, operations):
            self.calls += 1
            return self.intent

    def test_provider_states_require_explicit_selection_and_never_fall_back(self):
        fixture = self.Fixture({'action': 'clarify'})
        disabled = ProviderGateway(fixture, local_enabled=False)
        self.assertEqual(disabled.status('')['selected'], 'deterministic')
        self.assertEqual(disabled.status('')['providers'][3]['state'], 'paid_disabled')
        self.assertEqual(disabled.select_model(''), '')
        with self.assertRaises(Problem) as result:
            disabled.discover_models()
        self.assertEqual(result.exception.code, 'LOCAL_MODEL_DISABLED')
        self.assertEqual(fixture.calls, 0)
        gateway = ProviderGateway(fixture)
        self.assertEqual(gateway.select_model('test-local'), 'test-local')
        with self.assertRaises(Problem):
            gateway.select_model('unconfigured')

    def test_invalid_proposals_are_rejected(self):
        cases = (
            {'action': 'execute', 'operation_id': 'jobs:jobs.all'},
            {'action': 'read'},
            {'action': 'read', 'operation_id': 'jobs:jobs.all', 'request': {'headers': []}},
            {'action': 'prepare', 'operation_id': 'jobs:jobs.all', 'request': {'url': 'https://example.test'}},
        )
        for intent in cases:
            with self.subTest(intent=intent), self.assertRaises(Problem) as result:
                ProviderGateway(self.Fixture(intent)).interpret('test-local', 'test', {}, [])
            self.assertEqual(result.exception.code, 'INVALID_MODEL')

    def test_model_read_or_write_is_reviewed_before_vendor_io(self):
        workspace = Workspace(Catalog())
        workspace.model = 'test-local'
        department = workspace.lookup_op('POST', '/configuration/departments')
        cases = (
            ('Search recent jobs by label', {'action': 'read', 'operation_id': 'jobs:jobs.all'}),
            ('Prepare a department record', {
                'action': 'prepare',
                'operation_id': department['id'],
            }),
        )
        for message, intent in cases:
            with self.subTest(intent=intent):
                op = workspace.catalog.get(intent['operation_id'])
                reply = Assistant(workspace, self.Fixture(intent)).respond(message, op['feature'])['reply']
                self.assertEqual(reply.get('proposal_form'), op['id'], reply)
                self.assertEqual(workspace.client.calls, [])
                self.assertEqual(workspace.plans, {})
