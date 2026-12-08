import base64
import tempfile
import unittest
from pathlib import Path

from catalog import Problem
from configuration_store import APPROVAL_SECONDS, CONNECTOR_SECONDS, ConfigurationStore


class ConnectorBatchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.store = ConfigurationStore(Path(temp.name) / 'workbench.sqlite3', clock=lambda: self.time)
        self.time = 1000
        self.owner = 'fixture-owner'
        self.extension = 'a' * 32
        self.project = self.store.create_project(self.owner, 'Connector fixture')
        self.pid = self.project['id']
        self.pair()
        upload = {'name': 'Fixture.csv', 'data': base64.b64encode(
            b'Module,Key,Label,Category\njob_field,grade,Grade,job\n').decode()}
        plan = self.store.create_plan(self.owner, self.pid, upload, 'AUTO')
        self.plan = plan['plan']
        self.store.approve(self.owner, self.plan, plan['fingerprint'], self.project['tenant'])

    def pair(self):
        challenge = self.store.pair(self.owner, self.pid)['challenge']
        self.store.pair(self.owner, self.pid, self.extension, challenge)

    def start(self):
        return self.store.start_connector_batch(self.owner, self.plan, self.extension)

    def dispatch(self):
        return self.store.connector_dispatch(self.owner, self.plan, self.extension)

    def claim(self, dispatch):
        return self.store.claim_connector_command(dispatch['command'], dispatch['secret'], self.extension)

    def test_legacy_pending_plan_converts_without_reapproval_or_repeated_pair_event(self):
        self.pair()
        self.store.control(self.owner, self.plan, 'start')
        status = self.start()
        self.assertEqual(status['results'], {'PENDING':1})
        self.assertEqual(status['revision'], 1)
        self.assertEqual(sum(event['event'] == 'CONNECTOR_PAIRED'
                             for event in self.store.audit(self.owner, self.pid)), 1)

    def test_claimed_command_survives_process_restart_and_rejects_tampering(self):
        self.start()
        delivery = self.dispatch()['operation']
        packet = self.claim(delivery)
        self.store = ConfigurationStore(self.store.path, clock=lambda: self.time)
        self.assertEqual(self.dispatch()['operation'], {'command': delivery['command'], 'delivery': 'VERIFY'})
        result = {'command': delivery['command'], 'state': 'VERIFIED', 'record': 'ext-' + delivery['command'],
                  'effect': 'created', 'values': {'label': 'Tampered'}}
        with self.assertRaises(Problem):
            self.store.connector_batch_receipt('other-owner', self.plan, result)
        with self.assertRaises(Problem):
            self.store.connector_batch_receipt(self.owner, self.plan, result)
        result['values'] = packet['values']
        self.assertEqual(self.store.connector_batch_receipt(self.owner, self.plan, result)['state'], 'COMPLETED')
        self.assertEqual(self.store.connector_batch_receipt(self.owner, self.plan, result)['results'], {'VERIFIED':1})
        report = self.store.execution_report(self.owner, self.plan)
        self.assertEqual(report['connector_effects'], {'created':1})
        self.assertEqual(report['operations'][0]['connector_receipt']['record'], result['record'])

    def test_unclaimed_operation_stops_without_writing(self):
        self.start()
        delivery = self.dispatch()['operation']
        status = self.store.control(self.owner, self.plan, 'stop')
        self.assertEqual(status['results'], {'CANCELED_UNCLAIMED':1})
        with self.assertRaises(Problem):
            self.claim(delivery)
        self.store.revoke_connector(self.owner, self.pid)
        self.assertIsNone(self.store.history(self.owner, self.pid)['connector_id'])

    def test_uncertain_operation_keeps_its_checkpoint_and_blocks_replay(self):
        self.start()
        delivery = self.dispatch()['operation']
        self.claim(delivery)
        self.time += CONNECTOR_SECONDS + 1
        result = self.store.connector_batch_receipt(self.owner, self.plan,
            {'command':delivery['command'], 'state':'NO_CHECKPOINT'})
        self.assertEqual(result['state'], 'RECONCILE_REQUIRED')
        self.assertEqual(self.dispatch()['operation']['delivery'], 'VERIFY')
        with self.assertRaises(Problem):
            self.store.revoke_connector(self.owner, self.pid)

    def test_expired_approval_pauses_before_any_claim(self):
        self.start()
        self.time += APPROVAL_SECONDS + 1
        dispatch = self.dispatch()
        self.assertIsNone(dispatch['operation'])
        self.assertEqual(dispatch['status']['state'], 'PAUSED')
        self.assertEqual(dispatch['status']['results'], {'PENDING':1})
