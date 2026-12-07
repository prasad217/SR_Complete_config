import unittest
from question_browser_plan import plan, script, AUTHORIZATION

def row(index=0, scope='library', typ='radio', **extra):
    q = {'title': f'DEMO_{index}', 'question': 'Synthetic question?', 'type': typ,
         'scope': scope, 'category': 'Custom', 'required': False, 'diversity': False,
         'selectionType': '', 'inputSize': '', 'answers': [], 'currency': ''}
    q.update(extra)
    return {'index': index, 'scope': scope, 'sheet': 'Synthetic', 'row': index+2,
            'question': q, 'status': 'VALIDATED', 'errors': [], 'diagnostics': []}

def review(rows):
    return {'filename': 'synthetic.xlsx', 'rows': rows}

class BrowserPlanTests(unittest.TestCase):
    def test_both_scopes(self):
        p = plan(review([row(), row(1,'job_specific')]))
        self.assertEqual(p['counts'], {'BROWSER_SCHEMA_READY':2})
        self.assertIn('diversity',p['rows'][0]['request'])
        self.assertNotIn('diversity',p['rows'][1]['request'])
        self.assertTrue(p['rows'][1]['endpoint'].endswith('/jssq'))
        self.assertFalse(p['hostedWritesEnabled'])

    def test_block_unverified_mappings(self):
        p = plan(review([row(0,typ='text',inputSize='large'),row(1,'job_specific','select',selectionType='multiple',answers=['A','B']),row(2,required=True)]))
        self.assertEqual(p['counts'],{'SIZE_MAPPING_UNVERIFIED':1,'SCHEMA_UNVERIFIED':2})
        self.assertTrue(all(r['request'] is None for r in p['rows']))

    def test_dropdown_currency(self):
        p = plan(review([row(0,typ='select',selectionType='multiple',answers=['B','A'],diversity=True),row(1,typ='currency',currency='INR')]))
        self.assertEqual(p['rows'][0]['request']['selectQuestionField'],{'multipleChoice':True,'values':[{'label':'B'},{'label':'A'}]})
        self.assertEqual(p['rows'][1]['request']['currency'],'INR')

    def test_duplicate_scope(self):
        a=row(); b=row(1,title='demo_0'); c=row(2,'job_specific',title='DEMO_0')
        p=plan(review([a,b,c]));self.assertEqual(p['counts'],{'DUPLICATE_CONFLICT':2,'BROWSER_SCHEMA_READY':1})

    def test_invalid_standard(self):
        a=row();a['status']='NEEDS_REVIEW';b=row(1);b['status']='SKIPPED_STANDARD'
        p=plan(review([a,b]));self.assertEqual(p['counts'],{'VALIDATION_FAILED':1,'STANDARD_SKIPPED':1})

    def test_plan_scope_and_fingerprint(self):
        r=review([row(),row(1,'job_specific')]);p=plan(r,'job_specific')
        self.assertEqual(len(p['rows']),1);self.assertEqual(p,plan(r,'job_specific'))
        r['rows'][1]['question']['question']='Modified';self.assertNotEqual(p['fingerprint'],plan(r,'job_specific')['fingerprint'])

    def test_export_approval(self):
        p=plan(review([row()]));self.assertRaises(ValueError,script,p,p['fingerprint'],'wrong')
        self.assertRaises(ValueError,script,p,'stale',AUTHORIZATION)
        s=script(p,p['fingerprint'],AUTHORIZATION);self.assertIn(p['fingerprint'],s)
        self.assertNotIn('/*__SR_REVIEWED_PLAN__*/null',s)

    def test_large_batch(self):
        p=plan(review([row(i) for i in range(3000)]));self.assertEqual(p['counts']['BROWSER_SCHEMA_READY'],3000)

if __name__=='__main__':unittest.main()
