"""Field filtering regressions with explicit unknown-status behavior."""
import unittest
from catalog import Catalog
from engine import Workspace
from assistant import Assistant
class FieldFilterTests(unittest.TestCase):
    def setUp(self):
        self.w=Workspace(Catalog());self.a=Assistant(self.w)
        self.w.client.records['/configuration/job-properties']={'content':[
            {'id':'active','label':'Active Salary','active':True,'visible':True,'required':True,'category':'job'},
            {'id':'inactive','label':'Inactive Department','active':False,'visible':True,'required':False,'category':'organization'},
            {'id':'hidden','label':'Archived Grade','active':False,'visible':False,'required':False,'category':'job'},
            {'id':'unknown','label':'Unknown State','category':'job'}]}
    def reply(self,text):return self.a.respond(text,'job_fields')['reply']
    def test_user_spaced_inactive(self):
        r=self.reply('show me in active fields');self.assertEqual({x['id'] for x in r['fields']},{'inactive','hidden'});self.assertIn('2 inactive job fields',r['text']);self.assertEqual(r['filters'],{'active':False})
    def test_active_and_not_active(self):
        self.assertEqual([x['id'] for x in self.reply('show me active fields')['fields']],['active'])
        self.assertEqual({x['id'] for x in self.reply('show me not active fields')['fields']},{'inactive','hidden'})
    def test_combined_filters(self):
        r=self.reply('show job fields that are inactive and hidden');self.assertEqual([x['id'] for x in r['fields']],['hidden']);self.assertEqual(r['filters'],{'active':False,'visible':False})
    def test_unknown_is_not_inactive(self):
        r=self.reply('show inactive fields');self.assertEqual(r['unknown_filter_status'],1);self.assertFalse(r['complete']);self.assertIn('could not be classified',r['text'])
    def test_named_label_is_not_a_status_request(self):
        r=self.reply('Is there a job field named Inactive Department?');self.assertEqual(r['filters'],{});self.assertEqual([x['id'] for x in r['fields']],['inactive'])
    def test_all_resets_filter(self):
        self.reply('show inactive fields');r=self.reply('show all fields');self.assertEqual(len(r['fields']),4);self.assertEqual(r['filters'],{})
    def test_followup_keeps_explicit_filter(self):
        self.reply('show inactive fields');r=self.reply('what about Archived Grade?');self.assertEqual([x['id'] for x in r['fields']],['hidden']);self.assertEqual(r['filters'],{'active':False})
    def test_both_statuses_and_organization(self):
        self.assertEqual(len(self.reply('show active and inactive fields')['fields']),4)
        self.assertEqual([x['id'] for x in self.reply('show organization fields')['fields']],['inactive'])
    def test_other_resource_is_not_misread_as_fields(self):
        r=self.reply('show users');self.assertNotIn('fields',r);self.assertNotIn('source_path',r)
if __name__=='__main__':unittest.main()
