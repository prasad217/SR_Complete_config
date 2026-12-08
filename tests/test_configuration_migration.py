import base64
import tempfile
import unittest
from pathlib import Path

from catalog import Problem
from configuration_migration import capture_environment, compare_environments, sap_fields
from configuration_store import ConfigurationStore
from configuration_workbook import read_configuration


def upload(source, name):
    return {'name': name, 'data': base64.b64encode(source).decode()}


class MigrationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.store = ConfigurationStore(Path(temporary.name) / 'migration.db')
        self.project = self.store.create_project('owner', 'Migration')['id']

    def capture(self, kind, **payload):
        return capture_environment(self.store, 'owner', self.project,
            {'kind': kind, 'label': kind, 'environment': 'dev', **payload}, None)['id']

    def compare(self, source, **payload):
        return compare_environments(self.store, 'owner', self.project, {'source': source, **payload})

    def test_workbook_migration_uses_target_id_and_revision(self):
        source = self.capture('workbook', workbook=upload(b'Module,Key,Label,Category\njob_field,source grade,Employee Grade,job\n', 'source.csv'))
        target_rows = [{'module': 'job_field', 'key': 'grade', 'record_id': 'target-original',
                        'values': {'label': 'Grade', 'category': 'job'}}]
        self.store.replace_snapshot('owner', self.project, target_rows, 0)
        old = self.capture('project')
        mapping = [{'module': 'job_field', 'source_key': 'source grade', 'target_key': 'grade'}]
        difference = self.compare(source, target=old, mappings=mapping)['comparison']['proposals'][0]
        self.assertEqual(difference['differences'][0]['before'], 'Grade')
        self.assertEqual(difference['outcome'], 'changed')
        plan = self.compare(source, mode='MIGRATE', prepare=True, mappings=mapping)
        self.assertEqual(plan['proposals'][0]['verification']['expected_id'], 'target-original')
        self.assertEqual(plan['source']['snapshot']['id'], source)
        with self.assertRaisesRegex(Problem, 'synthetic target'):
            self.compare(source, target=old, prepare=True, mode='MIGRATE', mappings=mapping)

    def test_import_coverage_is_unverified_and_not_shared_across_projects(self):
        target = self.capture('import', snapshot={'records': [], 'complete_modules': ['job_field']})
        source = self.capture('workbook', workbook=upload(b'Module,Key,Label,Category\njob_field,grade,Grade,job\n', 's.csv'))
        self.assertEqual(self.compare(source, target=target)['comparison']['proposals'][0]['outcome'], 'inventory_incomplete')
        other = self.store.create_project('owner', 'Other')['id']
        with self.assertRaisesRegex(Problem, 'not found'):
            compare_environments(self.store, 'owner', other, {'source': source})

    def test_sap_dtd_is_refused_and_projection_requires_review(self):
        with self.assertRaisesRegex(Problem, 'without DTDs'):
            sap_fields(upload(b'<!DOCTYPE x [<!ENTITY test "text">]><x/>', 'source.xml'))
        source = self.capture('sap_xml', workbook=upload(b'<x><field-definition id="grade"><field-label>Grade</field-label></field-definition></x>', 'source.xml'))
        self.assertEqual(self.compare(source)['comparison']['summary'], {'MANUAL_REVIEW': 1})

    def test_exact_update_workbook_preserves_keys_answers_and_dependency(self):
        source = Path('templates/SR_Workbench_Synthetic_Mixed_Modules.xlsx')
        update = source.with_stem(source.stem + '_Update')
        previous,_ = read_configuration(upload(source.read_bytes(), source.name))
        current,_ = read_configuration(upload(update.read_bytes(), update.name))
        self.assertEqual([(r.key,r.dependencies) for r in previous],[(r.key,r.dependencies) for r in current])
        self.assertEqual(sum(a.values==b.values for a,b in zip(previous,current)), 6)
        observed = [{'module': r.key.module,'key': r.key.key,'record_id': 'fixture-'+str(i),'values':r.values}
                    for i,r in enumerate(previous)]
        self.store.replace_snapshot('owner',self.project,observed,0)
        plan = self.store.create_plan('owner',self.project,upload(update.read_bytes(), update.name),'AUTO')
        self.assertEqual(plan['summary'], {'SKIP_EXISTING':6,'UPDATE_EXISTING':2})
        option = next(row for row in plan['proposals'] if row['resource']['module']=='field_option')
        self.assertEqual(option['proposed']['label'], 'Band A')
        self.assertEqual(option['verification']['expected_id'],next(row['record_id'] for row in observed if row['module']=='field_option'))
