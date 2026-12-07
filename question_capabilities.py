"""Evidence-backed question capabilities. The observed browser routes are descriptive."""
from copy import deepcopy

DOCS = 'https://developers.smartrecruiters.com/reference/getapplyconfigurationforposting-1'
WRITE_API_UNVERIFIED = 'QUESTION_LIBRARY_WRITE_API_UNVERIFIED'
WRITE_API_REASON = (
    'Live creation of Screening and Job-specific library questions requires a SmartRecruiters integration endpoint authorized by SAP. '
    'The signed-in settings page has its own save request. SmartRecruiters documents an API to read questions on a published posting.'
)
CAPABILITIES = (
    {
        'operation': 'Read published posting application configuration',
        'scope': 'posting', 'method': 'GET', 'endpoint': '/postings/{uuid}/configuration',
        'authentication': 'Application API key or OAuth 2.0', 'permission': 'OAuth scope candidate_applications_manage',
        'types': [], 'request': ['posting UUID', 'optional conditionalsIncluded', 'optional Accept-Language'],
        'response': ['questions', 'privacyPolicies', 'settings'],
        'read': True, 'write': False, 'pagination': 'none', 'verification': 'posting configuration only',
        'evidence': 'OFFICIAL_DOCUMENTATION', 'source': DOCS, 'availability': 'EXISTING_CATALOG',
    },
    {
        'operation': 'Create an organization-specific free-text question in the browser',
        'scope': 'observed ORG_SPECIFIC', 'method': 'POST',
        'endpoint': '/settings/api/screening-questions/org-questions', 'authentication': 'Observed from a signed-in browser; API-key and OAuth access unverified',
        'permission': 'Integration permission unknown', 'types': ['text: observed request only'],
        'request': ['label', 'title', 'type', 'diversity'], 'response': ['id', 'canonicalQuestionId'],
        'read': False, 'write': True, 'pagination': 'none', 'verification': 'observed browser readback',
        'evidence': 'HAR_OBSERVED', 'availability': 'UNVERIFIED_FOR_INTEGRATION', 'observedStatus': 200,
    },
    {
        'operation': 'Prepare observed browser API contracts for both question libraries',
        'scope': 'ORG_SPECIFIC and JOB_SPECIFIC', 'method': 'LOCAL',
        'endpoint': '/settings/api/screening-questions/org-questions and /settings/api/screening-questions/jssq',
        'authentication': 'Only observed in an authenticated browser; not an established external credential contract',
        'permission': 'Explicit demo browser API authorization required',
        'types': ['screening: radio, select single/multiple, info, checkbox, currency',
                  'job-specific: radio, select single, info, checkbox, currency'],
        'request': ['title','label','type','screening diversity','selectQuestionField','currency'],
        'response': ['id','canonicalQuestionId'], 'read': False, 'write': False,
        'pagination': 'scoped library listing observed; live complete enumeration not tested',
        'verification': 'independent observed GET; local mock tests',
        'evidence': 'HAR_OBSERVED_AND_BROWSER_TESTS', 'availability': 'UNVERIFIED_FOR_INTEGRATION',
        'reason': 'Workbook API plan and manually authorized browser script export; text-size mapping and job-specific multi-select remain blocked.',
    },
    {
        'operation': 'Read a question or enumerate the question library in the browser',
        'scope': 'observed browser question library', 'method': 'GET',
        'endpoint': '/settings/api/screening-questions/{id} and /settings/api/screening-questions/library-questions',
        'authentication': 'Authenticated browser session', 'permission': 'Integration permission unknown',
        'types': [], 'request': [], 'response': ['question record', 'library pagination'],
        'read': True, 'write': False, 'pagination': 'observed in browser',
        'verification': 'browser observation only', 'evidence': 'HAR_OBSERVED',
        'availability': 'UNVERIFIED_FOR_INTEGRATION',
    },
    {
        'operation': 'Create screening or job-specific library questions via a supported integration',
        'scope': 'library and job_specific', 'method': None, 'endpoint': None,
        'authentication': 'Unverified', 'permission': 'Unverified', 'types': [], 'request': [], 'response': [],
        'read': False, 'write': False, 'pagination': 'unverified', 'verification': 'unverified',
        'evidence': 'UNVERIFIED', 'availability': 'BLOCKED',
        'reason': WRITE_API_REASON,
        'code': WRITE_API_UNVERIFIED,
    },
    {
        'operation': 'Simulate exact lookup, scoped enumeration, create and independent readback',
        'scope': 'library and job_specific', 'method': 'LOCAL', 'endpoint': None,
        'authentication': 'Private Workbench browser workspace', 'permission': 'Fingerprint-bound simulation approval',
        'types': ['text:small', 'text:large', 'radio', 'select:single', 'select:multiple', 'info', 'checkbox', 'currency'],
        'request': ['normalized question'], 'response': ['simulation record ID', 'independent readback'],
        'read': True, 'write': True, 'pagination': 'ordered cursor and count', 'verification': 'complete normalized contract',
        'evidence': 'OFFLINE_TESTED', 'availability': 'SIMULATION',
    },
)
EVIDENCE = (
    {'classification': 'UI_VERIFIED', 'detail': 'Prior PAD investigation recorded the question controls and editor limits. Those observations describe the UI.'},
    {'classification': 'USER_REPORTED', 'detail': 'Historical import counts and PAD timings describe earlier workbook and browser runs.'},
    {'classification': 'INFERRED', 'detail': 'Workbook sheet titles can suggest scope. Ambiguous scope requires review.'},
    {'classification': 'UNSUPPORTED', 'detail': 'Question Set assignment, filters, and conditional logic are planning-only in this release.'},
)

def registry():
    return {'operations': deepcopy(CAPABILITIES), 'evidence': deepcopy(EVIDENCE), 'liveCreationEnabled': False}
