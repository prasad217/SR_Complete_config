import base64
import tempfile
import unittest
from pathlib import Path

from configuration_platform import plan_configuration
from configuration_store import ConfigurationStore
from configuration_workbook import read_configuration
from question_reports import literal_xlsx


def upload(raw, name='Mixed.xlsx'):
    return {'name': name, 'data': base64.b64encode(raw).decode()}


class WorkbookCoverageTests(unittest.TestCase):
    def test_shipped_workbook_has_six_questions_and_ordered_configuration_dependencies(self):
        sample = Path(__file__).resolve().parents[1] / 'templates' / 'SR_Workbench_Synthetic_Mixed_Modules.xlsx'
        records, source = read_configuration(upload(sample.read_bytes(), sample.name))
        self.assertEqual(len(records), 8)
        self.assertEqual(sum(row.key.module.endswith('_question') for row in records), 6)
        self.assertEqual(source['issues'], [])
        comparison = plan_configuration(records, [], {row.key.module for row in records})
        self.assertEqual(comparison['summary'], {'CREATE_MISSING': 8})
        keys = [row['resource']['module'] for row in comparison['proposals']]
        self.assertLess(keys.index('job_field'), keys.index('field_option'))
        self.assertTrue(any(cell.source == 'external' for row in records
                            for cell in row.evidence.get('answers', ())))

    def test_external_order_is_explicit_and_preserves_source_cells(self):
        workbook = literal_xlsx([
            ('Organization Structures', [['Key', 'Name', 'Entries'], ['fixture', 'Fixture', 'A|B']]),
            ('Values', [
                ['Module', 'Key', 'Property', 'Value', 'Order'],
                ['organization_structure', 'fixture', 'Entries', 'B', 2],
                ['organization_structure', 'fixture', 'Entries', 'A', 1],
            ]),
        ])
        records, source = read_configuration(upload(workbook))
        self.assertEqual(source['issues'], [])
        self.assertEqual(records[0].issues, ())
        self.assertEqual(records[0].values['entries'], ['A', 'B'])
        self.assertEqual([cell.cell for cell in records[0].evidence['entries']], ['C2', 'D3', 'D2'])
        self.assertEqual([cell.cell for cell in records[0].evidence['entriesOrder']], ['E3', 'E2'])

    def test_partial_snapshot_blocks_create_and_reuses_identical_draft(self):
        with tempfile.TemporaryDirectory() as directory:
            store = ConfigurationStore(Path(directory) / 'fixture.sqlite3')
            owner = 'synthetic-owner'
            project = store.create_project(owner, 'Partial observation')['id']
            workbook = upload(b'Module,Key,Label,Category\njob_field,grade,Grade,job\n', 'Grade.csv')
            store.replace_snapshot(owner, project, {'records': []}, 0)
            plan = store.create_plan(owner, project, workbook, 'AUTO')
            self.assertEqual(plan['proposals'][0]['outcome'], 'inventory_incomplete')
            self.assertEqual(plan['summary'], {'MANUAL_REVIEW': 1})
            repeated = store.create_plan(owner, project, workbook, 'AUTO')
            self.assertEqual(repeated['plan'], plan['plan'])
            self.assertTrue(repeated['reused'])
            self.assertEqual(store.snapshot_history(owner, project, 1)['coverage']['complete_modules'], [])
            store.replace_snapshot(owner, project, {'records': [], 'complete_modules': ['job_field']}, 1)
            next_plan = store.create_plan(owner, project, workbook, 'AUTO')
            self.assertNotEqual(next_plan['plan'], plan['plan'])
            self.assertEqual(next_plan['summary'], {'CREATE_MISSING': 1})
            self.assertEqual(store.snapshot_history(owner, project, 1)['coverage']['complete_modules'], [])
