import base64
import json
import tempfile
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from business_actions import action_csv, action_matrix
from catalog import Catalog, Problem
from chatgpt_plan_protocol import ChatGPTPlanProtocol, parse_proposal_events
from configuration_platform import DesiredRecord, ResourceKey, plan_configuration, snapshot_records
from configuration_store import APPROVAL_SECONDS, LEASE_SECONDS, ConfigurationStore
from configuration_workbook import read_configuration
from llm_gateway import ProviderGateway
from question_reports import literal_xlsx


def upload(raw, name='fixture.csv'):
    return {'name': name, 'data': base64.b64encode(raw).decode()}


def field_workbook(count=1):
    return upload(('Module,Key,Label,Category,Visible\n' +
                   ''.join(f'job_field,grade {index},Grade {index},job,Yes\n'
                           for index in range(count))).encode())


def old_field(label='Previous grade'):
    return {'module': 'job_field', 'key': 'grade 0', 'record_id': 'synthetic-field-id',
            'values': {'label': label, 'category': 'job', 'visible': False}}


class ConfigurationComparisonTests(unittest.TestCase):
    def test_all_modes_and_precise_updates(self):
        record, _ = read_configuration(field_workbook())
        observed = snapshot_records([old_field()])
        expected = {'AUTO': 'UPDATE_EXISTING', 'CREATE_MISSING': 'SKIP_EXISTING',
                    'UPDATE_EXISTING': 'UPDATE_EXISTING', 'MERGE': 'MERGE',
                    'REPLACE_CONFIGURATION': 'REPLACE_CONFIGURATION', 'SYNCHRONIZE': 'SYNCHRONIZE',
                    'SKIP_EXISTING': 'SKIP_EXISTING', 'COMPARE_ONLY': 'COMPARE_ONLY',
                    'MIGRATE': 'MANUAL_REVIEW', 'MANUAL_REVIEW': 'MANUAL_REVIEW'}
        for mode, action in expected.items():
            with self.subTest(mode=mode):
                self.assertEqual(plan_configuration(record, observed, {'job_field'}, mode)
                                 ['proposals'][0]['action'], action)
        partial = [DesiredRecord(record[0].key, {'label': 'New'})]
        plan = plan_configuration(partial, observed, {'job_field'})['proposals'][0]
        self.assertEqual(plan['proposed'], {'label': 'New', 'visible': False, 'category': 'job'})
        self.assertEqual(plan['verification']['expected_id'], 'synthetic-field-id')
        replace = plan_configuration(partial, observed, {'job_field'}, 'REPLACE_CONFIGURATION')
        self.assertEqual(replace['summary'], {'MANUAL_REVIEW': 1})

    def test_ambiguous_keys_and_partial_snapshots_require_review(self):
        record, _ = read_configuration(field_workbook())
        existing = snapshot_records([old_field(), {**old_field(), 'record_id': 'second-synthetic-id'}])
        self.assertEqual(plan_configuration(record, existing, {'job_field'})['summary'], {'MANUAL_REVIEW': 1})
        self.assertEqual(plan_configuration(record, [], set())['summary'], {'MANUAL_REVIEW': 1})
        self.assertEqual(plan_configuration(record * 2, [], {'job_field'})['summary'], {'MANUAL_REVIEW': 2})

    def test_dependency_order_and_invalid_parent(self):
        parent = ResourceKey.parse('job_field', 'Grade')
        child = ResourceKey.parse('field_option', 'Grade A')
        child_desired = DesiredRecord(child, {'label': 'A'}, (parent,))
        parent_desired = DesiredRecord(parent, {'label': 'Grade', 'category': 'job'})
        plan = plan_configuration([child_desired, parent_desired], [], {'job_field', 'field_option'})
        self.assertEqual([row['index'] for row in plan['proposals']], [1, 0])
        self.assertEqual(plan['summary'], {'CREATE_MISSING': 2})
        cycle = DesiredRecord(parent, parent_desired.values, (child,))
        self.assertEqual(plan_configuration([child_desired, cycle], [], {'job_field', 'field_option'})
                         ['summary'], {'MANUAL_REVIEW': 2})

    def test_workbook_hybrid_values_and_provenance(self):
        data = upload(literal_xlsx([
            ('Organization Structures', [['Key','Name','Entries'], ['org','Fixture','A|B']]),
            ('Values',[['Module','Key','Property','Value'], ['organization_structure','org','Entries','A'],
                       ['organization_structure','org','Entries','B']]),
            ('Departments',[['Key','Name'],['dept','Fixture department']]),
        ]), 'fixture.xlsx')
        rows, source = read_configuration(data)
        self.assertFalse(source['issues'])
        self.assertEqual(rows[0].values['entries'], ['A','B'])
        self.assertEqual([cell.cell for cell in rows[0].evidence['entries']], ['C2','D2','D3'])
        self.assertEqual(rows[1].key.module, 'department')

    def test_existing_question_layouts(self):
        directory = Path(__file__).resolve().parents[1] / 'templates'
        for layout in ('Inline_Values','External_Values','Hybrid'):
            path = directory / f'SR_Implementation_Workbook_{layout}.xlsx'
            rows, evidence = read_configuration(upload(path.read_bytes(),path.name))
            self.assertEqual(len(rows),18)
            self.assertFalse(evidence['issues'])
            self.assertEqual({row.key.module for row in rows},{'screening_question','job_specific_question'})
            self.assertTrue(any(row.values.get('answers') for row in rows))

    def test_entire_registry_and_explicit_browser_gaps(self):
        matrix = action_matrix(Catalog())
        self.assertEqual(matrix['published_operations'],325)
        self.assertEqual(len({row['id'] for row in matrix['actions']}),len(matrix['actions']))
        self.assertGreater(matrix['documented_product_actions'],25)
        self.assertEqual(matrix['tenant_coverage'],'incomplete')
        self.assertIn('Job-specific Library question', action_csv(matrix))
        self.assertFalse(any(schema['universal_live'] for schema in matrix['schemas'].values()))


class GovernanceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.time = 1000
        self.store = ConfigurationStore(Path(self.tmp.name)/'platform.sqlite3', lambda:self.time)
        self.owner = 'workbench-user'
        self.project = self.store.create_project(self.owner,'Synthetic tests')
        self.pid = self.project['id']

    def prepare(self, count=1):
        return self.store.create_plan(self.owner,self.pid,field_workbook(count),'AUTO')

    def approve(self, draft):
        return self.store.approve(self.owner,draft['plan'],draft['fingerprint'],self.project['tenant'])

    def start(self, draft):
        self.approve(draft)
        self.store.control(self.owner,draft['plan'],'start')
        return draft['plan']

    def test_approval_rejects_cross_tenant_and_snapshot_drift(self):
        draft = self.prepare()
        with self.assertRaisesRegex(Problem,'not found'):
            self.store.approve('other-owner',draft['plan'],draft['fingerprint'],self.project['tenant'])
        with self.assertRaisesRegex(Problem,'tenant or fingerprint'):
            self.store.approve(self.owner,draft['plan'],draft['fingerprint'],'another tenant')
        self.approve(draft)
        self.store.replace_snapshot(self.owner,self.pid,[old_field()],0)
        with self.assertRaisesRegex(Problem,'changed after planning'):
            self.store.control(self.owner,draft['plan'],'start')

    def test_expiry_and_tampered_operation(self):
        draft = self.prepare()
        self.approve(draft)
        self.time += APPROVAL_SECONDS
        with self.assertRaises(Problem) as error:
            self.store.control(self.owner,draft['plan'],'start')
        self.assertEqual(error.exception.code,'STALE_APPROVAL')
        with self.store.transaction() as db:
            db.execute("UPDATE operations SET proposal='{}' WHERE plan=?",(draft['plan'],))
        with self.assertRaises(Problem) as error:
            self.approve(draft)
        self.assertEqual(error.exception.code,'TAMPERED_PLAN')

    def test_pause_resume_and_worker_claim_race(self):
        bid = self.start(self.prepare(2))
        self.store.control(self.owner,bid,'pause')
        self.assertIsNone(self.store.claim(self.owner,bid))
        self.store.control(self.owner,bid,'resume')
        with ThreadPoolExecutor(max_workers=4) as workers:
            leases = list(workers.map(lambda _:self.store.claim(self.owner,bid),range(9)))
        [lease] = [value for value in leases if value]
        self.assertTrue(self.store.apply_simulated(self.owner,bid,lease))
        self.assertFalse(self.store.apply_simulated(self.owner,bid,lease))
        self.assertEqual(self.store.verify(self.owner,bid,lease)['results'],{'PENDING':1,'VERIFIED':1})
        self.assertEqual(self.store.step(self.owner,bid)['state'],'COMPLETED')
        events = [event['event'] for event in self.store.audit(self.owner,self.pid)]
        self.assertEqual(events.count('SAVE_INTENT'),2)
        self.assertEqual(events.count('VERIFIED'),2)
        self.assertIn('PLAN_PAUSE',events)

    def test_readback_after_crash_with_committed_effect(self):
        bid = self.start(self.prepare())
        lease = self.store.claim(self.owner,bid)
        self.assertTrue(self.store.apply_simulated(self.owner,bid,lease))
        restarted = ConfigurationStore(self.store.path, lambda:self.time)
        with self.assertRaises(Problem) as blocked:
            restarted.verify(self.owner,bid)
        self.assertEqual(blocked.exception.code,'LEASE_ACTIVE')
        self.time += LEASE_SECONDS
        self.assertEqual(restarted.verify(self.owner,bid)['state'],'COMPLETED')
        self.assertEqual(restarted.verify(self.owner,bid)['results'],{'VERIFIED':1})
        report = restarted.execution_report(self.owner,bid)
        self.assertEqual(report['operations'][0]['state'],'VERIFIED')
        self.assertIsNotNone(report['operations'][0]['observed_version'])
        self.assertNotIn('lease',report['operations'][0])
        snapshots = restarted.snapshot_history(self.owner,self.pid)
        self.assertEqual(snapshots['snapshots'][0]['revision'],1)
        observed = restarted.snapshot_history(self.owner,self.pid,1)['records'][0]
        self.assertEqual(observed['values']['label'],'Grade 0')
        with self.assertRaises(Problem):
            restarted.snapshot_history('another-owner',self.pid,1)

    def test_unknown_effect_stops_without_blind_retry(self):
        draft = self.prepare(2)
        bid = self.start(draft)
        self.store.claim(self.owner,bid)
        self.time += LEASE_SECONDS
        self.assertEqual(self.store.verify(self.owner,bid)['state'],'RECONCILE_REQUIRED')
        self.assertIsNone(self.store.claim(self.owner,bid))
        result = self.store.skip(self.owner,bid,draft['fingerprint'])
        self.assertEqual(result['state'],'STOPPED')
        self.assertEqual(result['results'],{'PENDING':1,'SKIPPED_UNCONFIRMED':1})

    def test_overwrite_preserves_id(self):
        self.store.replace_snapshot(self.owner,self.pid,[old_field()],0)
        bid = self.start(self.prepare())
        self.assertEqual(self.store.step(self.owner,bid)['results'],{'VERIFIED':1})
        with self.store.connect() as db:
            row = db.execute('SELECT * FROM targets').fetchone()
        self.assertEqual(row['record_id'],'synthetic-field-id')
        self.assertEqual(json.loads(row['values_json'])['label'],'Grade 0')

    def test_connector_one_project_and_one_approved_question(self):
        connector = 'a'*32
        challenge = self.store.pair(self.owner,self.pid)['challenge']
        self.store.pair(self.owner,self.pid,connector,challenge)
        with self.assertRaises(Problem):
            self.store.pair(self.owner,self.pid,connector,challenge)
        data = upload(literal_xlsx([('Screening Questions', [['Question Name','Question Text','Question Type',
                    'Question Category'],['Synthetic radio','Continue?','Yes / No','Custom']])]), 'fixture.xlsx')
        draft = self.store.create_plan(self.owner,self.pid,data,'AUTO')
        self.approve(draft)
        command = self.store.issue_connector_command(self.owner,draft['plan'],0,connector)
        with self.assertRaises(Problem):
            self.store.claim_connector_command(command['command'],command['secret'],'b'*32)
        packet = self.store.claim_connector_command(command['command'],command['secret'],connector)
        self.assertEqual(packet['resource']['module'],'screening_question')
        self.assertEqual(packet['tenant'],self.project['tenant'])
        receipt = {'state':'VERIFIED','command':command['command'],'record':'ext-'+command['command']}
        self.store.connector_receipt(self.owner,self.pid,receipt)
        self.store.connector_receipt(self.owner,self.pid,receipt)
        self.assertEqual(sum(event['event']=='CONNECTOR_REPORTED' for event in self.store.audit(self.owner,self.pid)),1)

    def test_scale_3000_verified(self):
        started = time.monotonic()
        bid = self.start(self.prepare(3000))
        for _ in range(120):
            result = self.store.step(self.owner,bid,25)
        self.assertEqual(result['state'],'COMPLETED')
        self.assertEqual(result['results'],{'VERIFIED':3000})
        print(f'Universal simulator: 3,000 rows independently verified in {time.monotonic()-started:.2f}s')


class ModelProtocolTests(unittest.TestCase):
    def test_inference_uses_discovered_models_and_streams(self):
        class FixtureTransport:
            def get_json(self, route):
                self.model_route = route
                return {'data':[{'id':'example-model'}]}

            def post_sse(self, route, payload):
                self.response_route, self.payload = route, payload
                return [b'data: {"type":"response.output_text.delta","delta":"{\\"action\\":\\"clarify\\"}"}\n',
                        b'\n', b'data: {"type":"response.completed","response":{"status":"completed"}}\n',b'\n']

        transport = FixtureTransport()
        provider = ChatGPTPlanProtocol(transport,'Return one proposal.')
        gateway = ProviderGateway(local_enabled=False,local_edition=True,chatgpt_plan=provider)
        self.assertEqual(gateway.interpret('example-model','example',{},[],provider='chatgpt_plan'),{'action':'clarify'})
        self.assertEqual(gateway.status('')['providers'][2]['state'],'available')
        disabled = ProviderGateway(local_enabled=False,chatgpt_plan=provider)
        with self.assertRaises(Problem) as error:
            disabled.interpret('example-model','example',{},[],provider='chatgpt_plan')
        self.assertEqual(error.exception.code,'PLAN_PROVIDER_UNAVAILABLE')
        self.assertEqual(transport.model_route,'/v1/models')
        self.assertEqual(transport.response_route,'/v1/responses')
        self.assertIs(transport.payload['store'],False)
        self.assertIs(transport.payload['stream'],True)
        self.assertEqual(transport.payload['input'][0]['role'],'user')

    def test_truncated_or_invalid_stream_is_rejected(self):
        for payload in [[],[b'data: nonsense\n',b'\n'],
                        [b'data: {"type":"response.completed","response":null}\n',b'\n']]:
            with self.assertRaises(Problem):
                parse_proposal_events(payload)
