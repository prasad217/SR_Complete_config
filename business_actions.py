"""Auditable inventory of documented operations and separately evidenced product actions."""
import csv
import io

from capability_registry import inventory
from configuration_platform import RESOURCE_SCHEMAS
from configuration_discovery import ADAPTERS, DISCOVERY_PATHS, FIELD_OPTION_ADAPTER

ACADEMY = 'https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-academy/'
ORIENTATION = 'https://learning.sap.com/courses/smartrecruiters-for-sap-successfactors-project-team-orientation/'
QUESTION_GUIDE = ACADEMY + 'creating-custom-application-screening-questions_d557a053-6712-48d2-8661-05323416b194'
FIELD_GUIDE = ACADEMY + 'creating-job-and-organization-fields_f0a140b5-7933-4559-8a74-fefd1aec2360'
PROCESS_GUIDE = ORIENTATION + 'configuring-stages-steps-and-hiring-processes-in-smartrecruiters_adac414f-ef88-4049-b4ec-5a9024d4b026'
APPROVAL_GUIDE = ACADEMY + 'setting-up-job-approvals_e91a733e-e45e-413e-88b5-c40a3775a9be'
APPLICATION_GUIDE = ACADEMY + 'configuring-the-application-experience_c766296d-9055-49e4-b9ab-b4917edf98f7'
LIBRARY_NOTE = 'Prior sanitized create/readback observations in QUESTION_AUTOMATION.md and question_browser_plan.py.'
POLICY = 'Confirm entitlement, vendor authorization, exact role and a permitted nonproduction verification contract.'
COLUMNS = ('id', 'module', 'action', 'official_api', 'api_evidence', 'browser_api_evidence',
           'ui_feasibility', 'permissions', 'dependencies', 'update_semantics', 'verification',
           'recovery', 'implementation', 'blocker', 'evidence')

# One row per business action. Related API IDs are context, never evidence of a missing write.
PRODUCT_ACTIONS = [
    ('question_library_list','Screening questions','List or find a screening library question',QUESTION_GUIDE,'unestablished',
     LIBRARY_NOTE,'Company settings; Question Library','Choose Screening scope and exact title or ID','Read-only',
     'Read exact scoped ID and compare with library list','Repeat bounded read; preserve unknown on incomplete pages','fixture_discovery',POLICY),
    ('question_library_create','Screening questions','Create a custom Screening Library question',QUESTION_GUIDE,'unestablished',
     LIBRARY_NOTE,'Company settings; question edit privilege','Title, question type, options and category','Create only; title collision needs review',
     'Independent exact ID and scope readback','Reconcile by exact ID and scope; stop on ambiguity','simulator_and_packaged_fixture',POLICY),
    ('question_library_edit','Screening questions','Edit a custom Screening Library question',QUESTION_GUIDE,'unestablished',
     'Update request contract is unverified','Documented custom-library workflow; exact edit controls require confirmation',
     'Stable question ID and question set references','Update semantics by type and in-use state unresolved',
     'Read exact ID and its question-set consumers','Restore prior values through a proven update path','simulation_only',POLICY),
    ('question_job_list','Job-specific questions','List or find a Job-specific Library question',QUESTION_GUIDE,'unestablished',
     LIBRARY_NOTE,'Company settings; scoped library','Select Job-specific scope','Read-only',
     'Read scoped question list and exact item','Repeat bounded read; preserve unknown on incomplete pages','fixture_discovery',POLICY),
    ('question_job_create','Job-specific questions','Create a Job-specific Library question',QUESTION_GUIDE,'unestablished',
     LIBRARY_NOTE,'Company settings; question edit privilege','Title, type, options; editor constraints','Creation in job-specific scope',
     'Independent scoped exact-ID readback','Reconcile by durable ID and scope; stop on ambiguity','simulator_and_packaged_fixture',POLICY),
    ('question_job_attach','Job-specific questions','Attach a library question to a job ad',QUESTION_GUIDE,'related_only',
     '', 'Hiring team and eligible job ad editor','Existing question ID and job/ad ID','Existing application impact needs verification',
     'Preview the job application; read published apply configuration when applicable','Remove through documented job editor where permitted','discovery_only',
     'Published Apply API reads settings; an authorized write contract for attachment is unestablished.'),
    ('question_set','Question sets','Create and maintain a question set',QUESTION_GUIDE,'unestablished',
     '', 'Company settings; configure Screening Questions','Question library IDs, order and application experience',
     'Verify versioning and effect on in-flight applications','Read set membership and preview a matched job','Restore saved set and validate affected forms','planning_only',POLICY),
    ('question_rules','Question sets','Configure branching and knockout rules',ORIENTATION+'configuring-screening-questions-in-smartrecruiters_c27197a4-eb80-4388-b1b0-cb750734d731','unestablished',
     '', 'Company settings; Screening Questions configuration','Stable question and option IDs; outcome rules','Rule priority and live candidate impact require testing',
     'Preview every branch with synthetic answers','Restore prior rules; reconcile any candidate decisions','discovery_only',POLICY),
    ('application_experience','Application experience','Configure and assign application forms',APPLICATION_GUIDE,'related_only',
     '', 'Company settings; application experience editor','Org fields, matching priority and question sets',
     'Review rule ordering and covered applications','Preview representative matching and nonmatching test jobs',
     'Restore prior rules and rerun form preview','discovery_only','Published Apply API is a read surface; editor write permission and contract are unestablished.'),
    ('org_fields_bulk','Organization structures','Bulk import job and organization field values',FIELD_GUIDE,'related_only',
     '', 'Company settings; job and organization fields editor','Field IDs, importer format and unique value codes',
     'Importer overwrite and atomicity require demo proof','Enumerate and independently compare all scoped options',
     'Capture values before import and reconcile partial outcomes','planning_only','Public single-resource APIs do not establish the UI bulk import contract.'),
    ('fields_order','Organization structures','Reorder job or organization fields',FIELD_GUIDE,'unestablished',
     '', 'Company settings; job and organization fields editor','Existing field IDs and order','Full order versus positional update unresolved',
     'Reload field list and check the resulting order','Restore prior ordering after a fresh lookup','discovery_only',POLICY),
    ('field_definition','Application fields','Create or update application field definitions',ACADEMY+'configuring-application-fields_e8294667-15a8-4cab-a418-93b637236e1f','related_only',
     '', 'Company settings; application field administrator','Field type, availability contexts and organization fields',
     'Type changes and availability semantics require proof','Check exact definition and candidate stage visibility',
     'Restore supported attributes; reconcile dependencies','planning_only','Public catalog includes field read and option changes; definition write contract unestablished.'),
    ('hiring_process','Hiring processes','Create or update hiring stages, steps and process rules',PROCESS_GUIDE,'related_only',
     '', 'Company settings; hiring process administrator','Stage IDs, steps, order and org field rules',
     'Do not reorder existing processes without checking assigned jobs and active candidates',
     'Read process and verify stage order and job assignment','Capture prechange configuration; restore through confirmed editor','planning_only',
     'Public hiring-process GETs are documented; administration update contract unestablished.'),
    ('hiring_process_rematch','Hiring processes','Rematch an existing job to its hiring process',PROCESS_GUIDE,'unestablished',
     '', 'Permission to edit the target job and its process','Job org values, active stage and target process',
     'May alter downstream workflows; verify in the target tenant','Read back job and stage mapping','Restore only after dependency and active application review',
     'discovery_only',POLICY),
    ('workflows','Hiring workflows','Configure stage triggers, tasks and automated emails',
     ORIENTATION+'configuring-workflow-automation-in-the-hiring-process_f4f7e9ba-d341-4220-a44e-a378b1417b82','unestablished',
     '', 'Company settings; workflow administrator','Hiring process steps, templates and recipients',
     'Potential downstream sends; transition semantics require demo proof','Inspect step rules and synthetic test trigger',
     'Disable trigger and reconcile side effects','discovery_only',POLICY),
    ('approval_rules','Approval sets','Configure job approval sets and organizational assignment',APPROVAL_GUIDE,'related_only',
     '', 'Company settings; approval configuration administrator','Approvers, sequence and organization criteria',
     'Verify precedence and in-flight requests before updating','Preview matching jobs and read back rules',
     'Restore old configuration; review open requests','planning_only','Approval request and decision APIs do not establish setup writes.'),
    ('approval_delegation','Approval sets','Configure approval delegation',APPROVAL_GUIDE,'unestablished',
     '', 'Approver or settings permission; verify tenant role','Delegate user and validity window',
     'Verify date overlap and existing ongoing approval behavior','Review effective delegation and request routing',
     'Restore previous delegation; verify outstanding work','discovery_only',POLICY),
    ('offer_templates','Offer templates','Upload or replace an offer letter template',
     ACADEMY+'creating-offer-templates_a6706712-b75c-4dd0-8727-550df78356d2','unestablished',
     '', 'Company settings; offer template administrator','Template asset, merge fields and locale',
     'Check template version and impact on drafts','Read template metadata and generate a synthetic preview',
     'Restore archived template and compare preview','discovery_only',POLICY),
    ('job_templates','Job templates','Create or update reusable job templates',
     ACADEMY+'creating-job-templates_c25b5c86-bbfa-4eb7-9f63-9dc5c5d25d19','unestablished',
     '', 'Job creation and template privileges','Org fields, job ad sections and hiring process',
     'Update existing templates only by exact identity','Reopen template and verify with draft creation preview',
     'Restore prior template revision','discovery_only',POLICY),
    ('system_roles','Roles','Configure default and custom system roles',
     ACADEMY+'assigning-default-system-roles-and-creating-custom-system-roles_fcc18ab2-7751-493c-bc12-0525f36cb800','related_only',
     '', 'Company settings; role administration','Roles, module permission matrix and managed users',
     'Changes affect access; preserve role IDs and authorization rules','Verify role matrix and test intended effective access',
     'Restore previous grants and check affected users','discovery_only','User administration endpoints do not establish role definition updates.'),
    ('hiring_team_roles','Roles','Configure hiring team role permissions',
     ORIENTATION+'managing-users-roles-and-permissions-in-smartrecruiters_cea920db-2248-4f9b-ba65-40f483193c5b','related_only',
     '', 'Company settings; hiring role administrator','Role definition, job scope and access groups',
     'Evaluate precedence over other access grants','Check effective permissions on fixture jobs',
     'Restore previous matrix; confirm access','discovery_only',POLICY),
    ('brands','Career sites','Create or update a career-site brand',
     ACADEMY+'setting-up-brands-for-the-career-site_b0b2f213-15de-45b3-aad3-c1f561c855d9','related_only',
     '', 'Career site and brand administration','Company branding assets, theme and mapped jobs',
     'Asset replacement and publication semantics require tenant verification','Preview brand and published site',
     'Restore prior theme/assets and verify public pages','discovery_only','Career Sites GET contracts do not establish brand writes.'),
    ('compliance','Compliance','Configure privacy policies, retention and AI disclosures',
     ACADEMY+'configuring-compliance-and-gdrp-settings_d0a2feac-6a70-4fa6-b71a-eb45cb553b7e','related_only',
     '', 'Company settings; data privacy role and applicable policy owner','Country scope, consent text and retention settings',
     'Retention changes can affect deletion; no generic overwrite','Compare UI and synthetic country-specific candidate flows',
     'Restore prior settings; contact administrator for irreversible effects','discovery_only',POLICY),
    ('exit_reasons','Candidate settings','Maintain rejection and withdrawal reasons',
     ORIENTATION+'configuring-rejection-and-withdrawal-reasons-in-smartrecruiters_ee0a93aa-d7f4-40a2-ac7d-a5958d63a997','related_only',
     '', 'Company settings; reason administration','Existing reason usage and reporting',
     'Preserve history; establish deactivate, edit and translation semantics','Read back settings and check visible choices',
     'Restore previous values where supported','discovery_only','Documented retrieval is distinct from settings writes.'),
    ('marketplace','Marketplace','Install and configure a Marketplace integration',
     ORIENTATION+'creating-and-monitoring-integrations-with-smartrecruiters-marketplace_db0c46f2-854d-4fcb-ba42-53b437cf44c2','related_only',
     '', 'Marketplace integration administrator; partner entitlement','Provider agreement, connection and configuration',
     'Vendor-specific activation and authorization','Check integration health and verify synthetic transaction',
     'Restore prior mapping or disable with vendor-approved recovery','discovery_only',POLICY),
    ('scheduling_preferences','Scheduling','Configure interview scheduling policies and calendar connections',
     ACADEMY+'configuring-interview-scheduling_ee88bdb0-4107-4e00-8665-552ab9ef2f12','related_only',
     '', 'Scheduling administrator and organizational calendar consent','Calendar provider, interviews and coordinator roles',
     'Verify calendar authorization and visibility before replacing policy','Check settings and use synthetic test event',
     'Remove fixture events and restore previous policy','discovery_only',
     'Interview API contracts do not establish calendar provider setup writes.'),
    ('auto_replies','Communications','Configure automatic application replies',
     ACADEMY+'creating-automated-replies_fe413570-a22c-49e8-8190-bff2c75dcbc0','related_only',
     '', 'Company settings; communications administrator','Template, org criteria and recipient context',
     'Template update and trigger activation are separate; verify both','Check selected reply in a synthetic application',
     'Restore old assignment and reconcile sent messages','discovery_only',
     'Message Template endpoints alone do not establish Auto Reply assignment.'),
    ('custom_forms','Candidate forms','Build and assign custom candidate forms',
     ORIENTATION+'building-custom-application-forms-in-smartrecruiters_ae9a76ed-ae48-45d1-bc4b-63c2bdb40318','unestablished',
     '', 'Company settings; custom form administrator','Fields, workflow, role permissions and email templates',
     'Confirm versioning and in-flight recipient impact','Check form preview and visibility at a fixture stage',
     'Restore prior assignment or version','discovery_only',POLICY),
]


def contract_verification(operation, candidates):
    if operation['method'] == 'GET':
        return 'Check the documented response, request scope and pagination.'
    path = operation['endpoint']
    reads = [candidate['id'] for candidate in candidates if candidate['endpoint'] == path]
    if reads:
        return 'Evaluate independent readback via ' + ', '.join(reads) + '; identity mapping needs validation.'
    return 'Independent verification contract requires resource-specific review.'


def action_matrix(catalog):
    evidence = inventory(catalog)
    all_ops = evidence['operations']
    reads = [entry for entry in all_ops if entry['method'] == 'GET']
    result = []
    for item in all_ops:
        method, policy = item['method'], item['workbench']
        available = policy['availability'] == 'customer_contract'
        read = policy['request_class'] == 'read'
        doc = evidence['evidence'][item['family']]['documentation_urls']
        discovery = method == 'GET' and item['endpoint'] in DISCOVERY_PATHS
        parameters = [param['name'] for param in item['parameters'] if param.get('required')]
        if item['request_body']:
            parameters.append('typed request body')
        result.append(dict(zip(COLUMNS, [
            item['id'], item['feature_name'], item['action'], policy['availability'],
            method + ' ' + item['endpoint'], 'Uninvestigated for this operation', 'Unverified for this API operation',
            ('Scopes: ' + ', '.join(item['oauth_scopes']) + '. ' if item['oauth_scopes'] else '') +
            'Effective tenant role, access group and entitlement unverified.',
            ', '.join(parameters) or 'See request and entitlement contract',
            ('Read-only method' if read else
             'Use documented ' + ', '.join(item['patch_formats']) + ' semantics' if item['patch_formats'] else
             'Resource-specific create, update, idempotency and downstream semantics need review'),
            contract_verification(item, reads),
            'Rerun scoped read after failure.' if read else 'Reconcile the exact resource and before-state before retrying.',
            'read_only_discovery_fixture' if discovery else 'existing_workbench_api' if available else 'reference_only',
            'Tenant execution and authorization unverified.' if available else (' '.join(policy['block_reasons']) or 'Outside customer execution scope.'),
            '; '.join(doc or [item['family'] + ' bundled specification']),
        ])))
    for key,module,action,source,api,browser,permission,dependency,change,verification,recovery,status,blocker in PRODUCT_ACTIONS:
        result.append(dict(zip(COLUMNS, [
            'business:' + key, module, action, api, 'See related catalog operations for this module' if api == 'related_only' else '',
            browser or 'No verified browser API evidence', 'Product UI documented; general live automation unverified',
            permission + '. Confirm effective tenant role and entitlement.', dependency, change, verification, recovery,
            status, blocker, source,
        ])))
    return {'version': 1, 'published_operations': len(all_ops), 'documented_product_actions': len(PRODUCT_ACTIONS),
            'schemas': {key: {'label': item.label, 'properties': {name: kind.__name__ for name,kind in item.fields.items()},
                              'required': list(item.required), 'offline_simulator': item.simulator, 'universal_live': False,
                              'official_discovery': ADAPTERS[key].path if key in ADAPTERS else
                              FIELD_OPTION_ADAPTER.path if key == 'field_option' else None,
                              'connector_execution': 'synthetic_only' if item.simulator else 'unavailable'}
                        for key,item in RESOURCE_SCHEMAS.items()},
            'tenant_coverage': 'incomplete', 'discovery_modules': sorted(ADAPTERS), 'actions': result}


def action_csv(matrix):
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerows(matrix['actions'])
    return stream.getvalue()
