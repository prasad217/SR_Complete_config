"""Question creation lifecycle. A verified SR transport must be supplied explicitly.

No endpoint guessing, credentials, automatic retries, or live transport is included.
"""
from __future__ import annotations
from copy import deepcopy
import re
from typing import Protocol
from catalog import Problem

FIELDS=('title','question','type','inputSize','selectionType','answers','diversity','currency')

class QuestionTransport(Protocol):
    def find(self, scope: str, title: str) -> list[dict]: ...
    def create(self, scope: str, question: dict) -> str: ...
    def get(self, scope: str, identifier: str) -> dict: ...

def contract(question):
    """Require a complete readback instead of mistaking an acknowledgement for proof."""
    if not isinstance(question,dict) or any(k not in question for k in FIELDS):
        raise Problem('Question readback is incomplete; creation cannot be verified.',422)
    result={k:deepcopy(question[k]) for k in FIELDS}
    if not result['title'] or not result['question'] or result['type'] not in ('radio','text','select','info','checkbox','currency'):
        raise Problem('Invalid normalized question contract.',422)
    if not isinstance(result['answers'],list) or any(not isinstance(a,str) for a in result['answers']) or type(result['diversity']) is not bool:
        raise Problem('Invalid answer or diversity values.',422)
    if result['type']=='text' and result['inputSize'] not in ('small','large'):
        raise Problem('Text questions require a verified input size.',422)
    if result['type']=='select' and (result['selectionType'] not in ('single','multiple') or len(result['answers'])<2):
        raise Problem('Select questions require a selection type and at least two options.',422)
    if not isinstance(result['title'],str) or len(result['title'])>100 or '\n' in result['title'] or not result['title'].strip():
        raise Problem('Invalid question title.',422)
    if not isinstance(result['question'],str) or len(result['question'])>1440 or not result['question'].strip() or any(c in result['question'] for c in '<>;'):
        raise Problem('Invalid question text.',422)
    if result['type']!='text' and result['inputSize']!='':raise Problem('Unexpected input size.',422)
    if result['type']!='select' and (result['selectionType']!='' or result['answers']):raise Problem('Unexpected selection or answer settings.',422)
    if any(not a.strip() or len(a)>300 or '\n' in a for a in result['answers']) or len({a.casefold().strip() for a in result['answers']})!=len(result['answers']):raise Problem('Invalid or duplicate answer options.',422)
    if result['type']=='currency':
        if not isinstance(result['currency'],str) or not re.fullmatch('[A-Z]{3}',result['currency']):raise Problem('Invalid currency code.',422)
    elif result['currency']!='':raise Problem('Unexpected currency setting.',422)
    return result

class QuestionCreationBatch:
    """Single-use writes with duplicate checks, fresh verification and reconciliation."""
    def __init__(self, rows: list[dict], *, read_only: bool=True):
        if not isinstance(rows,list) or not 1<=len(rows)<=5000:
            raise Problem('A creation batch must contain 1–5,000 reviewed rows.')
        self.rows=[];self.read_only=read_only;seen=set()
        for row in rows:
            if row.get('status')!='VALIDATED' or row.get('errors'):
                raise Problem('Every creation row must pass workbook validation first.',422)
            q=deepcopy(row['question']);scope=q.get('scope')
            if scope not in ('screening','job_specific'):raise Problem('Invalid question scope.')
            expected=contract(q);key=(scope,' '.join(q['title'].casefold().split()))
            if key in seen:raise Problem('Duplicate question title in creation batch.',422)
            if scope=='job_specific' and q['diversity']:raise Problem('Job-specific diversity is unsupported.',422)
            seen.add(key)
            self.rows.append({'sheet':row.get('sheet'),'row':row.get('row'),'scope':scope,'expected':expected,'state':'PENDING','id':None,'error':None})

    def run(self, transport: QuestionTransport, *, approval: str='') -> dict:
        if self.read_only:raise Problem('Read-only lock: no questions were submitted.',403,'READ_ONLY_LOCK')
        if approval!='CREATE REVIEWED QUESTIONS':raise Problem('Explicit creation approval is required.',403)
        for row in self.rows:
            if row['state'] in ('CREATED_VERIFIED','EXISTS_VERIFIED'):continue
            if row['state']!='PENDING':break  # An uncertain or failed write must never be repeated.
            try:
                matches=transport.find(row['scope'],row['expected']['title'])
                if not isinstance(matches,list):raise Problem('Duplicate lookup did not return a complete result.')
                if len(matches)>1:
                    row.update(state='DUPLICATE_CONFLICT',error='Multiple matching records exist.');break
                if matches:
                    identifier=matches[0].get('id')
                    if not identifier:raise Problem('Existing question has no record ID.')
                    current=contract(transport.get(row['scope'],identifier))
                    if current!=row['expected']:
                        row.update(state='DUPLICATE_CONFLICT',id=identifier,error='Existing title has different question settings.');break
                    row.update(state='EXISTS_VERIFIED',id=identifier);continue
                # Record intent BEFORE the request. Never retry if the response is lost.
                row['state']='SAVE_INTENT'
                identifier=transport.create(row['scope'],deepcopy(row['expected']))
                if not isinstance(identifier,str) or not identifier:raise Problem('Creation returned no record ID.')
                row['id']=identifier
                current=contract(transport.get(row['scope'],identifier))
                if current!=row['expected']:raise Problem('Saved question differs from the reviewed values.')
                row['state']='CREATED_VERIFIED'
            except Exception:
                row.update(state='SAVE_UNCONFIRMED' if row['state']=='SAVE_INTENT' else 'FAILED_PRE_SAVE',error='Verification failed. Reconcile the record before continuing; no automatic retry.')
                break
        return self.report()

    def reconcile(self, index: int, transport: QuestionTransport) -> dict:
        """Read-only recovery after a timeout; this method NEVER calls create."""
        row=self.rows[index]
        if row['state']!='SAVE_UNCONFIRMED':raise Problem('Only an unconfirmed save can be reconciled.')
        matches=transport.find(row['scope'],row['expected']['title'])
        if not isinstance(matches,list) or len(matches)!=1:return self.report()
        identifier=matches[0].get('id')
        if identifier and contract(transport.get(row['scope'],identifier))==row['expected']:
            row.update(state='CREATED_VERIFIED',id=identifier,error=None)
        return self.report()

    def report(self) -> dict:
        return {'rows':deepcopy(self.rows),'created':sum(r['state']=='CREATED_VERIFIED' for r in self.rows),'alreadyExisted':sum(r['state']=='EXISTS_VERIFIED' for r in self.rows),'complete':all(r['state'] in ('CREATED_VERIFIED','EXISTS_VERIFIED') for r in self.rows)}
