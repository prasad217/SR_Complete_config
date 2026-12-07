"""Build review-bound plans for manually authorized, same-origin browser API execution.
No network transport or credentials. Observed contracts are not public API support.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata

BASE = '/settings/api/screening-questions/'
SCOPES = {'library': 'ORG_SPECIFIC', 'job_specific': 'JOB_SPECIFIC'}
ROUTES = {'library': 'org-questions', 'job_specific': 'jssq'}
OBSERVED = {
    'library': {'radio', 'select:single', 'select:multiple', 'info', 'checkbox', 'currency'},
    'job_specific': {'radio', 'select:single', 'info', 'checkbox', 'currency'},
}
AUTHORIZATION = 'AUTHORIZED DEMO BROWSER API'


def title_key(value):
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def plan(review, scope='both'):
    if scope not in ('both', *SCOPES):
        raise ValueError('Unknown question scope.')
    rows = [row for row in review['rows'] if scope == 'both' or row['scope'] == scope]
    counts = Counter((r['scope'], title_key(r['question']['title'])) for r in rows
                     if r['question']['title'])
    result = []
    for row in rows:
        q = row['question']; s = row['scope']; t = q['type']
        variant = t + ':' + q['selectionType'] if t == 'select' else t
        payload = None
        reason = ''
        if row['status'] == 'SKIPPED_STANDARD':
            state = 'STANDARD_SKIPPED'; reason = 'Standard questions are not recreated.'
        elif row['status'] != 'VALIDATED' or row.get('errors'):
            state = 'VALIDATION_FAILED'; reason = 'Resolve workbook validation diagnostics.'
        elif counts[(s, title_key(q['title']))] != 1:
            state = 'DUPLICATE_CONFLICT'; reason = 'Repeated title in this workbook scope.'
        elif s not in SCOPES or q.get('scope') != s or q.get('category', '').casefold() != 'custom':
            state = 'VALIDATION_FAILED'; reason = 'Scope or Custom classification is invalid.'
        elif q.get('required') is not False:
            state = 'SCHEMA_UNVERIFIED'; reason = 'Library required-field mapping is not established.'
        elif s == 'job_specific' and q.get('diversity') is not False:
            state = 'SCHEMA_UNVERIFIED'; reason = 'Job-specific diversity mapping is unavailable.'
        elif t == 'text':
            state = 'SIZE_MAPPING_UNVERIFIED'; reason = 'Text creation is observed, but Small/Large mapping is unknown.'
        elif variant not in OBSERVED[s]:
            state = 'SCHEMA_UNVERIFIED'; reason = 'This scope and question variant has no captured matching creation and readback.'
        else:
            state = 'BROWSER_SCHEMA_READY'; reason = 'Observed browser request and readback. Integration authorization still required.'
            payload = {'label': q['question'].replace('\r\n', '\n').replace('\r', '\n'),
                       'title': q['title'], 'type': t}
            if s == 'library':
                payload['diversity'] = q['diversity']
            if t == 'select':
                payload['selectQuestionField'] = {'multipleChoice': q['selectionType'] == 'multiple',
                                                   'values': [{'label': a} for a in q['answers']]}
            if t == 'currency':
                payload['currency'] = q['currency']
        result.append({'index': row['index'], 'sheet': row['sheet'], 'row': row['row'], 'scope': s,
                       'title': q['title'], 'variant': variant, 'state': state, 'reason': reason,
                       'request': payload, 'endpoint': BASE + ROUTES[s] if payload else None,
                       'diagnostics': row.get('diagnostics', [])})
    # The current reviewed workbook is the sole source of payloads, never imported request JSON.
    result_plan = {'version': 1, 'scope': scope, 'workbook': review['filename'], 'rows': result,
                   'counts': dict(Counter(r['state'] for r in result)), 'hostedWritesEnabled': False,
                   'tenantDuplicatesChecked': False, 'evidence': 'HAR_OBSERVED_AND_BROWSER_TESTS',
                   'mode': 'BROWSER_API_PLAN'}
    result_plan['fingerprint'] = hashlib.sha256(json.dumps(result_plan, sort_keys=True, ensure_ascii=True,
                                                        separators=(',', ':')).encode()).hexdigest()
    return result_plan


def script(plan_data, fingerprint, authorization):
    if authorization != AUTHORIZATION or fingerprint != plan_data['fingerprint']:
        raise ValueError('Review this exact plan and confirm authorized demo browser execution.')
    if not plan_data['counts'].get('BROWSER_SCHEMA_READY'):
        raise ValueError('No question has a captured, executable browser schema.')
    source = (Path(__file__).resolve().parent / 'question_browser_runner.js').read_text(encoding='utf-8')
    marker = '/*__SR_REVIEWED_PLAN__*/null'
    if source.count(marker) != 1:
        raise ValueError('Browser runner template is invalid.')
    return source.replace(marker, json.dumps(plan_data, ensure_ascii=True, allow_nan=False), 1)
