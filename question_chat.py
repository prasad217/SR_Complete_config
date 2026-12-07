"""Deterministic workbook and execution answers backed by the current review."""
import re
from collections import Counter

from catalog import Problem
from question_capabilities import WRITE_API_REASON, WRITE_API_UNVERIFIED, registry

def answer(message, review=None, batch=None):
    if not isinstance(message, str) or not message.strip() or len(message) > 3000:
        raise Problem('Enter a workbook question under 3,000 characters.')
    phrase = message.strip().casefold()
    rows = review['rows'] if review else []
    results = batch.get('results', []) if batch else []
    plan = batch.get('plan') if batch else None
    write_verb = re.search(r'\b(?:upload|send|push|write|create|save|apply|add)\b', phrase)
    live_target = re.search(r'\b(?:system|instance|tenant|smartrecruiters|live|api)\b', phrase)
    if write_verb and live_target and 'simulation' not in phrase:
        scope = 'job_specific' if re.search(r'job[- ]?specific', phrase) else 'library' if 'screening' in phrase else 'both'
        eligible = sum(row['status']=='VALIDATED' and scope in ('both',row['scope']) for row in rows)
        prefix = f'{eligible} rows passed workbook validation. ' if review is not None else ''
        return {'text': prefix + WRITE_API_REASON + ' No questions were submitted. Review the browser API plan to see which captured schemas can be tested in an explicitly authorized demo browser.',
                'code': WRITE_API_UNVERIFIED, 'scope': scope, 'eligible': eligible, 'rows': []}
    if re.search(r'\b(?:api|supported|capabilit\w*)\b', phrase) and re.search(r'\b(?:what|can|why|support\w*)\b', phrase) and 'reject' not in phrase:
        blocked = next(op for op in registry()['operations'] if op['availability']=='BLOCKED')
        return {'text': blocked['reason'], 'rows': []}
    if re.search(r'^(?:\s*please\s+)?\s*(?:create|run|prepare|start)\b', phrase):
        scope = 'job_specific' if re.search(r'job[- ]?specific', phrase) else 'library' if 'screening' in phrase else 'both'
        eligible = sum(row['status']=='VALIDATED' and scope in ('both',row['scope']) for row in rows)
        return {'text': f'{eligible} workbook rows are eligible for a {scope.replace("_"," ")} simulation plan. Review the plan and approve its fingerprint to start.',
                'action': 'prepare-plan', 'scope': scope, 'rows': []}
    if 'resume' in phrase:
        return {'text': f'The simulation is {batch["stage"].lower()}.' if batch else 'Open a simulation batch to check resume status.',
                'action': 'resume' if batch and batch['stage']=='PAUSED' else None, 'rows': []}
    if 'existing' in phrase or 'verified' in phrase or 'api rejection' in phrase or 'unconfirmed' in phrase:
        status = ('EXISTING_FULL_MATCH','EXISTING_TEXT_MATCH','CONFLICT') if 'existing' in phrase else (
            'API_REJECTED',) if 'rejection' in phrase else ('SAVE_UNCONFIRMED',) if 'unconfirmed' in phrase else (
            'CREATED_FULLY_VERIFIED','CREATED_TEXT_VERIFIED')
        matches = [row for row in results if row['status'] in status]
        return {'text': f'{len(matches)} matching simulation outcomes.' if batch else 'Open a simulation batch to see execution outcomes.',
                'rows': [{'title': row['question']['title'], 'recordId': row['recordId'], 'detail': row['diagnosis'],
                          'status': row['status']} for row in matches[:25]], 'count': len(matches)}
    if not review:
        return {'text': 'Upload a workbook to ask about its rows, answers and validation findings.', 'rows': []}
    named = [row for row in rows if row['question']['title'] and row['question']['title'].casefold() in phrase]
    if named or any(word in phrase for word in ('missing', 'conflict', 'reject','answer','dropdow','review')):
        matches = named or rows
        if not named and ('missing' in phrase or 'conflict' in phrase or 'reject' in phrase or 'review' in phrase):
            codes = {'INPUT_SIZE_REQUIRED'} if 'size' in phrase else {'OPTIONS_REQUIRED'} if 'missing' in phrase and 'answer' in phrase else (
                {'ANSWER_SOURCE_CONFLICT','EXTERNAL_AMBIGUOUS','DUPLICATE_WORKBOOK_TITLE'} if 'conflict' in phrase else None)
            matches = [row for row in matches if row['status']=='NEEDS_REVIEW' and
                       (not codes or any(item['code'] in codes for item in row['diagnostics']))]
        if 'separate' in phrase or 'external' in phrase and 'conflict' not in phrase:
            matches = [row for row in matches if row['answerProvenance']['external']]
        return {'text': f'{len(matches)} workbook rows match.', 'count': len(matches),
                'rows': [{'title': row['question']['title'], 'sheet': row['sheet'], 'row': row['row'],
                          'answers': row['question']['answers'], 'source': row['answerProvenance'],
                          'diagnostics': row['diagnostics']} for row in matches[:25]]}
    if 'create' in phrase or 'eligible' in phrase or 'how many' in phrase:
        return {'text': f'{review["valid"]} rows passed workbook validation. ' +
                (f'The current simulation plan has {plan["create"]} new questions.' if plan else 'Prepare a plan to check the scoped simulation library.'),
                'rows': []}
    sources = Counter(row['answerProvenance']['source'] for row in rows)
    return {'text': f'{review.get("format","Workbook")} layout. {review["total"]} question rows, {review["valid"]} eligible, '
            f'{review["needsReview"]} need review and {review["skippedStandard"]} are Standard. '
            f'Answer sources include {sources["inline"]} inline, {sources["external"]} external and {sources["hybrid"]} hybrid.',
            'rows': []}
