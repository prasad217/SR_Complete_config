import base64
import unittest

from catalog import Catalog, Problem
from configuration_discovery import discover_configuration
from engine import Workspace


class FixtureTransport:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.requests = []

    def request(self, method, path, headers, body):
        assert method == 'GET'
        assert body is None
        self.requests.append(path)
        page = next(self.replies)
        if isinstance(page, Problem):
            raise page
        return {'status':200, 'data':page, 'format':'json'}


class DiscoveryTests(unittest.TestCase):
    def fixture(self, responses):
        ws = Workspace(Catalog(), read_only=True)
        ws.mode = 'live'
        ws.company = {'id': 'synthetic-company'}
        ws.client = FixtureTransport(responses)
        return ws

    def test_job_and_org_share_one_read_and_unavailable_modules_remain_unknown(self):
        ws = self.fixture([{'totalFound': 2, 'content': [
            {'id': 'fixture-1', 'key': 'grade', 'label': 'Grade', 'category': 'job', 'visible': True},
            {'id': 'fixture-2', 'key': 'branch', 'label': 'Branch', 'category': 'organization'},
        ]}])
        workbook = {'name': 'Example.csv', 'data': base64.b64encode(
            b'Module,Key,Label,Category,Name\njob_field,grade,Grade,job,\napproval,one,,,One\n').decode()}
        result = discover_configuration(ws, ['job_field', 'org_field', 'approval'], 'synthetic-company', workbook)
        self.assertEqual(ws.client.requests, ['/configuration/job-properties'])
        self.assertEqual(result['complete_modules'], ['job_field', 'org_field'])
        self.assertEqual(result['coverage']['approval']['status'], 'unavailable')
        self.assertEqual([row['outcome'] for row in result['comparison']['proposals']], ['match', 'inventory_incomplete'])
        self.assertFalse(any(row['executable'] for row in result['comparison']['proposals']))

    def test_page_cursor_and_permission_failure_leave_incomplete_evidence(self):
        first = {'id': 'fixture-1', 'identifier': 'site-one', 'title': 'Site one',
                 'city': 'Testville', 'countryCode': 'NZ'}
        ws = self.fixture([{'nextPageId': 'fixture-next', 'content': [first]},
                           Problem('Not authorized', 403), {'totalFound': 1, 'content': []}])
        result = discover_configuration(ws, ['location', 'department'], 'synthetic-company')
        self.assertEqual(result['complete_modules'], [])
        self.assertEqual(result['coverage']['location']['status'], 'permission_denied')
        self.assertEqual(result['coverage']['location']['records'], 1)
        self.assertEqual(result['coverage']['department']['status'], 'unconfirmed_total')
        self.assertIn('pageId=fixture-next', ws.client.requests[1])

    def test_wrong_or_unverified_company_produces_no_request(self):
        ws = self.fixture([])
        with self.assertRaises(Problem):
            discover_configuration(ws, ['department'], 'other-company')
        ws.verified = False
        with self.assertRaises(Problem):
            discover_configuration(ws, ['department'], 'synthetic-company')
        self.assertEqual(ws.client.requests, [])
