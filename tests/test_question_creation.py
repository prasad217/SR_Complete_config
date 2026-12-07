import unittest
from copy import deepcopy
from catalog import Problem
from question_creation import QuestionCreationBatch

def rows():
 result=[]
 for i,(typ,size,selection,answers) in enumerate([('radio','','',[]),('text','small','',[]),('text','large','',[]),('select','','single',['A','B','C']),('select','','multiple',['A','B','C'])]):
  q=dict(title='SYNTHETIC_'+str(i),question='Synthetic question '+str(i),type=typ,inputSize=size,selectionType=selection,answers=answers,diversity=False,currency='',scope='screening')
  result.append({'status':'VALIDATED','errors':[],'question':q})
 return result
class FakeTransport:
 def __init__(self):self.saved={};self.writes=0;self.timeout=False;self.mismatch=False
 def find(self,scope,title):return [{'id':key} for key,q in self.saved.items() if q['title']==title]
 def get(self,scope,identifier):
  q=deepcopy(self.saved[identifier])
  if self.mismatch:q['question']='Unexpected modification'
  return q
 def create(self,scope,q):
  self.writes+=1;identifier=str(self.writes);self.saved[identifier]=deepcopy(q)
  if self.timeout:raise TimeoutError()
  return identifier
class CreationTests(unittest.TestCase):
 def test_all_five_types_created_and_read_back(self):
  t=FakeTransport();b=QuestionCreationBatch(rows(),read_only=False)
  r=b.run(t,approval='CREATE REVIEWED QUESTIONS');self.assertEqual(r['created'],5);self.assertTrue(r['complete']);self.assertEqual(t.writes,5)
  b.run(t,approval='CREATE REVIEWED QUESTIONS');self.assertEqual(t.writes,5)
 def test_read_only_and_missing_approval(self):
  t=FakeTransport()
  with self.assertRaises(Problem):QuestionCreationBatch(rows()).run(t,approval='CREATE REVIEWED QUESTIONS')
  with self.assertRaises(Problem):QuestionCreationBatch(rows(),read_only=False).run(t)
  self.assertEqual(t.writes,0)
 def test_duplicate_exact_skip_and_conflict(self):
  t=FakeTransport();q=deepcopy(rows()[0]['question']);t.saved['existing']=q
  b=QuestionCreationBatch(rows()[:1],read_only=False);self.assertEqual(b.run(t,approval='CREATE REVIEWED QUESTIONS')['alreadyExisted'],1);self.assertEqual(t.writes,0)
  t.saved['existing']['question']='Different';b=QuestionCreationBatch(rows()[:1],read_only=False);self.assertEqual(b.run(t,approval='CREATE REVIEWED QUESTIONS')['rows'][0]['state'],'DUPLICATE_CONFLICT');self.assertEqual(t.writes,0)
 def test_timeout_never_repeated_and_reconciled_read_only(self):
  t=FakeTransport();t.timeout=True;b=QuestionCreationBatch(rows(),read_only=False)
  r=b.run(t,approval='CREATE REVIEWED QUESTIONS');self.assertEqual(r['rows'][0]['state'],'SAVE_UNCONFIRMED');self.assertEqual(t.writes,1)
  b.run(t,approval='CREATE REVIEWED QUESTIONS');self.assertEqual(t.writes,1)
  self.assertEqual(b.reconcile(0,t)['rows'][0]['state'],'CREATED_VERIFIED');self.assertEqual(t.writes,1)
 def test_mismatch_stops_following_rows(self):
  t=FakeTransport();t.mismatch=True;b=QuestionCreationBatch(rows(),read_only=False);r=b.run(t,approval='CREATE REVIEWED QUESTIONS');self.assertEqual(r['created'],0);self.assertEqual(t.writes,1);self.assertEqual(r['rows'][1]['state'],'PENDING')
 def test_unvalidated_input_rejected(self):
  r=rows();r[0]['status']='NEEDS_REVIEW'
  with self.assertRaises(Problem):QuestionCreationBatch(r)
