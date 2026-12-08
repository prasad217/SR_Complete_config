"""Project-scoped requirements interpretation. The only mutations are draft plans and chat history."""

import re
from collections import Counter

from catalog import Problem
from configuration_platform import RESOURCE_SCHEMAS, CellEvidence, DesiredRecord, ResourceKey, digest
from configuration_workbook import read_configuration

ALIASES = {
    'job field': 'job_field', 'organization field': 'org_field', 'field option': 'field_option',
    'department': 'department', 'location': 'location', 'screening question': 'screening_question',
    'job-specific question': 'job_specific_question', 'application field': 'application_field',
    'question set': 'question_set', 'access group': 'access_group', 'hiring process': 'hiring_process',
    'career site': 'career_site', 'approval set': 'approval',
}
OPERATIONS = {
    'job_field': ('/configuration/job-properties', 'configuration_read'),
    'org_field': ('/configuration/job-properties', 'configuration_read'),
    'field_option': ('/configuration/job-properties/{id}/values', 'configuration_read'),
    'application_field': ('/configuration/candidate-properties', 'configuration_read'),
    'access_group': ('/configuration/access-groups', 'configuration_read'),
    'department': ('/configuration/departments', 'configuration_read'),
    'location': ('/configuration/predefined-locations', 'configuration_read'),
    'hiring_process': ('/configuration/hiring-processes', 'configuration_read'),
}
REQUEST_SCHEMA = {
    'type': 'object', 'additionalProperties': False, 'required': ['action'],
    'properties': {
        'action': {'enum': ['clarify', 'create', 'rename', 'workbook', 'inventory',
                            'explain', 'dependencies', 'capability']},
        'module': {'enum': list(RESOURCE_SCHEMAS)},
        'key': {'type': 'string', 'minLength': 1, 'maxLength': 160},
        'label': {'type': 'string', 'minLength': 1, 'maxLength': 160},
        'mode': {'enum': ['AUTO', 'CREATE_MISSING', 'UPDATE_EXISTING', 'COMPARE_ONLY']},
    },
}
CREDENTIAL = re.compile(r'(?i)\b(?:bearer\s+\S+|(?:password|api[ _-]?key|token|secret)\s*[:=]|sk-[\w-]{15,}|DCRA[0-9A-Z]+-[0-9a-f]{20,})')
MODULE_PATTERN = '|'.join(re.escape(name) for name in ALIASES)
MODE_LABELS = {
    'create': 'CREATE_MISSING', 'update': 'UPDATE_EXISTING', 'change': 'UPDATE_EXISTING',
    'compare': 'COMPARE_ONLY', 'check': 'COMPARE_ONLY', 'find': 'COMPARE_ONLY',
}


def built_in_intent(text, attached, context):
    low = text.casefold()
    module = next((kind for name, kind in ALIASES.items() if re.search(r'\b' + re.escape(name) + r's?\b', low)), None)
    if re.search(r"\b(?:do not|don[’']t|never)\b", low):
        return {'action': 'clarify'}
    if re.search(r'\b(dependenc\w+|impact|references)\b', low):
        return {'action': 'dependencies', **({'module': module} if module else {})}
    if re.search(r'\b(api|permission|supported|automation method|capabilit\w+)\b', low):
        return {'action': 'capability', **({'module': module} if module else {})}
    if re.search(r'\b(why|explain|blocked|failed|what was)\b', low):
        return {'action': 'explain'}
    if re.search(r'\b(workbooks?|spreadsheet|attached|answers|only)\b', low) and (
        attached or re.search(r'\b(workbooks?|spreadsheet|attached)\b', low)
    ):
        verb = next((word for word in MODE_LABELS if re.search(r'\b' + word + r'\b', low)), None)
        mode = MODE_LABELS.get(verb, 'AUTO')
        module = module or context.get('module')
        return {'action': 'workbook', 'mode': mode, **({'module': module} if module else {})}
    rename = re.search(r'\b(?:rename|change the label of) (?:the )?(' + MODULE_PATTERN +
                       r') (.+?) to (.+?)\s*[.!]?$', text, re.I)
    if rename:
        return {'action': 'rename', 'module': ALIASES[rename[1].casefold()],
                'key': rename[2].strip(' "\'“”'), 'label': rename[3].strip(' "\'“”')}
    create = re.search(r'\b(?:create|add) (?:an? )?(' + MODULE_PATTERN +
                       r') (?:called |named |with label )?(.+?)\s*[.!]?$', text, re.I)
    if create:
        return {'action': 'create', 'module': ALIASES[create[1].casefold()],
                'label': create[2].strip(' "\'“”')}
    if re.search(r'\b(missing|exist\w*|show|list|find|inventory)\b', low):
        return {'action': 'inventory', **({'module': module} if module else {})}
    return {'action': 'clarify'}


def review_result(prepared):
    rows = prepared['proposals']
    return {
        'kind': 'plan', 'plan': prepared['plan'],
        'text': 'Draft prepared for review. Open it to inspect the proposed values, dependencies and verification.',
        'summary': prepared['summary'],
        'risk': 'manual_review' if prepared['source']['issues'] or any(row['issues'] for row in rows)
        else 'reviewed_change' if any(row['executable'] for row in rows) else 'read_only',
        'evidence': [{'type': 'verified', 'source': 'Project snapshot', 'revision': prepared['revision']},
                     {'type': 'input', 'source': 'Desired configuration', 'digest': prepared['source']['sha256']}],
    }


def prepare_workbook(store, owner, project, upload, intent):
    desired, source = read_configuration(upload)
    module = intent.get('module')
    if module:
        desired = [record for record in desired if record.key.module == module]
        source = {**source, 'scope': module}
    return store.prepare_desired(owner, project, desired, source, intent.get('mode', 'AUTO'))


def consult(store, owner, project, data, catalog, gateway, model=''):
    text = data.get('message')
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 2000:
        raise Problem('Enter a requirement up to 2,000 characters.', 422, 'INVALID_REQUIREMENT')
    text = text.strip()
    if CREDENTIAL.search(text):
        raise Problem('Remove credentials before submitting this requirement.', 422, 'SENSITIVE_INPUT')
    history = store.consultant_history(owner, project)
    context = next((row['reply']['intent'] for row in reversed(history) if row['reply'].get('intent')), {})
    attachment = data.get('workbook')
    intent = built_in_intent(text, bool(attachment), context)
    provider, fallback = 'deterministic', None
    if intent['action'] == 'clarify' and model and not re.search(r"\b(?:do not|don[’']t|never|delete|remove)\b", text, re.I):
        try:
            intent = gateway.interpret_configuration(model, text,
                {'modules': list(RESOURCE_SCHEMAS), 'previous_intent': context}, REQUEST_SCHEMA)
            provider = 'ollama'
        except Problem as error:
            fallback = error.code
    action, module = intent['action'], intent.get('module')
    snapshot = store.current_snapshot(owner, project)
    rows = snapshot['records']
    result = {'kind': 'clarify', 'text': 'Describe the configuration and its stable key, or attach a workbook to compare.',
              'evidence': [{'type': 'missing_information', 'source': 'Requirement'}]}
    if action == 'workbook':
        if not isinstance(attachment, dict):
            result['text'] = 'Select a workbook in the project, then send the requirement again with the workbook attached.'
        else:
            result = review_result(prepare_workbook(store, owner, project, attachment, intent))
    elif action in {'create', 'rename'} and module and intent.get('label'):
        identity = ResourceKey.parse(module, intent.get('key') or intent['label'])
        schema = RESOURCE_SCHEMAS[module]
        title = next((field for field in ('label', 'name') if field in schema.fields), None)
        if title:
            values = {title: intent['label']}
            if module == 'job_field' and action == 'create':
                values['category'] = 'job'
            desired = DesiredRecord(identity, values, evidence={title: (CellEvidence('Consultant', 'A1', 'requirement'),)})
            source = {'sha256': digest(intent), 'issues': [], 'ignored': [], 'kind': 'consultant',
                      'inferences': ['Normalized label used as a proposed key'] if action == 'create' else []}
            prepared = store.prepare_desired(owner, project, [desired], source,
                  'CREATE_MISSING' if action == 'create' else 'UPDATE_EXISTING', snapshot['revision'])
            result = review_result(prepared)
            if action == 'create':
                result['evidence'].append({'type': 'inferred', 'source': 'Proposed key', 'key': identity.key})
    elif action in {'explain', 'dependencies'}:
        plan = data.get('plan') or next((r['reply'].get('plan') for r in reversed(history) if r['reply'].get('plan')), None)
        if plan:
            detail = store.inspect(owner, plan, include_content=True)
            if detail['project'] != project:
                raise Problem('Choose a plan from this project.', 404, 'PLAN_NOT_FOUND')
            proposals = detail['content']['proposals']
            result = {'kind': action, 'plan': plan,
                      'text': f"Saved plan is {detail['state'].lower().replace('_', ' ')}. Recorded outcomes and requirements are below.",
                      'summary': detail['results'] or detail['content']['summary'],
                      'evidence': [{'type': 'verified', 'source': 'Execution ledger', 'state': detail['state']}] +
                        [{'type': 'dependency' if row['dependencies'] else 'manual_review',
                          'source': row['resource']['key'], 'dependencies': row['dependencies'], 'issues': row['issues']}
                         for row in proposals if row['dependencies'] or row['issues']][:30]}
        else:
            result['text'] = 'Choose a saved plan to inspect its dependencies, blockers or recorded outcomes.'
    elif action == 'inventory':
        counts = Counter(row['module'] for row in rows if not module or row['module'] == module)
        complete = snapshot['coverage']['complete_modules']
        result = {'kind': action, 'text': 'These counts describe the saved project snapshot. Missing coverage means absence is unknown.',
                  'summary': dict(counts), 'evidence': [{'type': 'verified', 'source': 'Project snapshot',
                   'revision': snapshot['revision'], 'complete_modules': complete}]}
    elif action == 'capability' and module:
        specification = OPERATIONS.get(module)
        operation = next((entry for entry in catalog.operations.values()
                          if specification and entry['method'] == 'GET' and entry['path'] == specification[0]), None)
        result = {'kind': action, 'text': 'Catalog evidence describes the contract. Effective tenant permissions and live write support are unverified.',
                  'evidence': [{'type': 'published_contract' if operation else 'unsupported',
                                'source': 'Bundled SmartRecruiters API catalog',
                                'operation': operation['id'] if operation else None,
                                'path': specification[0] if operation else None,
                                'permission': specification[1] if operation else 'unverified',
                                'execution': 'synthetic' if RESOURCE_SCHEMAS[module].simulator else 'review_only',
                                'verification': 'fresh exact record readback' if RESOURCE_SCHEMAS[module].simulator else 'review contract'}]}
    result.update(intent=intent, provider=provider)
    if fallback:
        result['fallback'] = fallback
    store.remember_consultation(owner, project, text, result)
    return result
