"""Compare immutable, project-scoped sources and prepare reviewed synthetic target drafts."""

import base64
import re
import xml.etree.ElementTree as ET
from collections import Counter
from dataclasses import asdict

from catalog import Problem
from configuration_discovery import discover_configuration
from configuration_platform import (MAX_RECORDS, RESOURCE_SCHEMAS, CellEvidence, DesiredRecord, ResourceKey,
                                    digest, parse_dependency, plan_configuration, snapshot_records)
from configuration_workbook import read_configuration


def sap_fields(upload):
    encoded = upload.get('data') if isinstance(upload, dict) else None
    if not isinstance(encoded, str) or len(encoded) > 4 * 1024 * 1024:
        raise Problem('Choose a SuccessFactors XML file up to 3 MB.', 422, 'INVALID_XML')
    try:
        raw = base64.b64decode(encoded, validate=True)
        text = raw.decode('utf-8-sig')
        if re.search(r'<!\s*(?:DOCTYPE|ENTITY)\b', text, re.I):
            raise ValueError()
        root = ET.fromstring(text)
    except (ValueError, ET.ParseError):
        raise Problem('Use UTF-8 XML without DTDs or entity declarations.', 422, 'INVALID_XML') from None
    rows, keys = [], set()
    for field in root.iter():
        if field.tag.split('}')[-1] != 'field-definition':
            continue
        source_id = field.get('id')
        titles = [node.text.strip() for node in field if node.tag.split('}')[-1] == 'field-label'
                  and node.text and node.text.strip()]
        if not source_id or not titles:
            continue
        key = ResourceKey.parse('job_field', source_id).key
        if key in keys:
            raise Problem('The SAP source repeats a field identity.', 422, 'AMBIGUOUS_SOURCE')
        keys.add(key)
        rows.append({'module': 'job_field', 'key': key, 'record_id': 'sap:' + digest(source_id),
                     'values': {'label': titles[0], 'category': 'job'}})
        if len(rows) > MAX_RECORDS:
            raise Problem('Select up to 3,000 source fields.', 422, 'RECORD_LIMIT')
    if not rows:
        raise Problem('No labeled Recruiting field definitions were found.', 422, 'INVALID_XML')
    return {'records': rows, 'complete_modules': [],
            'coverage': {'job_field': {'status': 'projected_mapping', 'source': 'SAP Recruiting XML'}},
            'source_issues': ['Field labels only. SAP types, permissions, business rules and picklists require separate mapping.']}


def capture_environment(store, owner, project, data, workspace):
    mode = data.get('kind')
    company = None
    store.current_snapshot(owner, project)
    if mode == 'connected':
        read = discover_configuration(workspace, data.get('modules'), data.get('company'),
                                      option_parent=data.get('option_parent'))
        company = read['company']
        payload = {'records': read['observed'], 'complete_modules': read['complete_modules'],
                   'coverage': read['coverage']}
        if read['mode'] == 'demo':
            mode = 'demo'
    elif mode == 'project':
        observed = store.current_snapshot(owner, project)
        company = observed['tenant']
        payload = {'records': observed['records'], 'complete_modules': observed['coverage']['complete_modules'],
                   'coverage': observed['coverage'], 'revision': observed['revision']}
    elif mode == 'historical':
        observed = store.snapshot_history(owner, project, data.get('revision'))
        if 'records' not in observed:
            raise Problem('Choose an exact historical revision.', 422, 'INVALID_SNAPSHOT')
        company = observed['tenant']
        payload = {'records': observed['records'], 'complete_modules': observed['coverage']['complete_modules'],
                   'coverage': observed['coverage'], 'revision': observed['revision']}
    elif mode == 'workbook':
        records, source = read_configuration(data.get('workbook') or {})
        payload = {'records': [
            {'module': item.key.module, 'key': item.key.key, 'record_id': 'workbook:' + digest(item.key.name),
             'values': item.values} for item in records], 'complete_modules': [], 'coverage': source,
            'dependencies': {item.key.name: [dependency.name for dependency in item.dependencies] for item in records},
            'row_issues': {item.key.name: list(item.issues) for item in records if item.issues},
            'evidence': {item.key.name: {key: [asdict(value) for value in cells] for key, cells in item.evidence.items()}
                         for item in records}, 'source_issues': source['issues']}
    elif mode == 'sap_xml':
        payload = sap_fields(data.get('workbook'))
    elif mode == 'import':
        snapshot = data.get('snapshot')
        if not isinstance(snapshot, dict):
            raise Problem('Provide a configuration snapshot JSON object.', 422, 'INVALID_SNAPSHOT')
        declared = snapshot.get('complete_modules', [])
        if not isinstance(declared, list) or any(type(entry) is not str or entry not in RESOURCE_SCHEMAS for entry in declared):
            raise Problem('Snapshot coverage contains an unknown module.', 422, 'INVALID_SNAPSHOT')
        payload = {'records': snapshot.get('records'), 'complete_modules': [],
                   'coverage': {'status': 'imported_unverified', 'claimed_complete_modules': sorted(set(declared))}}
    else:
        raise Problem('Choose a supported snapshot source.', 422, 'INVALID_SNAPSHOT')
    snapshot_records(payload['records'])
    return store.save_environment_snapshot(owner, project, data.get('label'), data.get('environment'),
                                          mode, company, payload)


def reviewed_mappings(raw):
    if not isinstance(raw, list) or len(raw) > MAX_RECORDS:
        raise Problem('Use a list of up to 3,000 identity mappings.', 422, 'INVALID_MAPPING')
    result = {}
    for entry in raw:
        if not isinstance(entry, dict) or set(entry) - {'module', 'source_key', 'target_key', 'dependencies'}:
            raise Problem('Each mapping identifies a source key and target key in one module.', 422, 'INVALID_MAPPING')
        before = ResourceKey.parse(entry.get('module'), entry.get('source_key'))
        after = ResourceKey.parse(before.module, entry.get('target_key'))
        dependencies = entry.get('dependencies')
        if before in result or (dependencies is not None and (not isinstance(dependencies, list) or
                len(dependencies) > 100 or any(not isinstance(item, str) for item in dependencies))):
            raise Problem('Resolve repeated identities or invalid dependencies in the mappings.', 422, 'INVALID_MAPPING')
        result[before] = (after, tuple(parse_dependency(item) for item in dependencies) if dependencies is not None else None)
    if len({value[0] for value in result.values()}) != len(result):
        raise Problem('Different source keys cannot share one target key.', 422, 'INVALID_MAPPING')
    return result


def compare_environments(store, owner, project, data):
    source = store.environment_snapshots(owner, project, data.get('source', ''))
    target_id = data.get('target')
    if target_id:
        target = store.environment_snapshots(owner, project, target_id)
        observed = target['payload']
    else:
        observed = store.current_snapshot(owner, project)
        target = {'id': None, 'company': observed['tenant'], 'kind': 'project',
                  'environment': 'synthetic', 'fingerprint': digest(observed)}
        observed['complete_modules'] = observed['coverage']['complete_modules']
    if source['id'] == target['id']:
        raise Problem('Choose two distinct observations to compare.', 422, 'INVALID_SNAPSHOT')
    mode = data.get('mode', 'COMPARE_ONLY')
    save = data.get('prepare') is True
    if mode not in ('AUTO', 'CREATE_MISSING', 'UPDATE_EXISTING', 'MERGE', 'SYNCHRONIZE',
                    'SKIP_EXISTING', 'COMPARE_ONLY', 'MIGRATE'):
        raise Problem('Choose an available migration mode.', 422, 'INVALID_MIGRATION_MODE')
    if save and (target_id or mode == 'COMPARE_ONLY' or source['kind'] == 'sap_xml'):
        raise Problem('Only reviewed plans for the current synthetic target can be saved for execution.',
                      403, 'READ_ONLY_TARGET')
    mappings = reviewed_mappings(data.get('mappings', []))
    payload = source['payload']
    rows = snapshot_records(payload['records'])
    if not set(mappings) <= {row.key for row in rows}:
        raise Problem('A mapped source key is absent from the saved source.', 422, 'INVALID_MAPPING')
    if data.get('mapped_only') is True:
        rows = [row for row in rows if row.key in mappings]
    identity_count = Counter(row.key for row in rows)
    desired = []
    for index, row in enumerate(rows, 1):
        identity, explicit_deps = mappings.get(row.key, (row.key, None))
        source_deps = [parse_dependency(entry) for entry in payload.get('dependencies', {}).get(row.key.name, [])]
        deps = tuple(mappings.get(dep, (dep, None))[0] for dep in source_deps) if explicit_deps is None else explicit_deps
        issues = list(payload.get('row_issues', {}).get(row.key.name, []))
        if identity_count[row.key] > 1:
            issues.append('The source contains ambiguous records for this key.')
        if row.key.module not in payload['complete_modules'] and source['kind'] != 'workbook':
            issues.append('Source coverage is partial or projected. Review field equivalence and permissions.')
        if source['kind'] == 'sap_xml' and row.key not in mappings:
            issues.append('Review and explicitly map the SAP field to a SmartRecruiters resource.')
        evidence = {name: tuple(CellEvidence(**entry) for entry in entries) for name, entries
                    in payload.get('evidence', {}).get(row.key.name, {}).items()}
        evidence['source'] = (CellEvidence(source['label'], 'A'+str(index), source['kind']),)
        desired.append(DesiredRecord(identity, row.values, deps, evidence, tuple(issues), row.key.key))
    source_ref = {'id': source['id'], 'company': source['company'], 'environment': source['environment'],
                  'fingerprint': source['fingerprint']}
    source_issues = [{'detail': issue} if isinstance(issue, str) else issue for issue in payload.get('source_issues', [])]
    preview_source = {'sha256': source['fingerprint'], 'issues': source_issues, 'ignored': [],
                      'kind': 'migration', 'snapshot': source_ref}
    if save:
        return store.prepare_desired(owner, project, desired, preview_source, mode, observed['revision'])
    target_records = snapshot_records(observed['records'])
    comparison = plan_configuration(desired, target_records, set(observed['complete_modules']), 'COMPARE_ONLY')
    desired_keys = {row.key for row in desired}
    target_ref = {key: target[key] for key in ('id', 'company', 'environment', 'kind', 'fingerprint')}
    return {'source': source_ref, 'target': target_ref, 'comparison': comparison, 'source_issues': source_issues,
            'source_coverage': payload['coverage'], 'target_coverage': observed['coverage'],
            'target_only': [{'module':row.key.module, 'key':row.key.key,
                             'outcome':'target_only' if row.key.module in payload['complete_modules'] else 'source_unknown'}
                            for row in target_records if row.key not in desired_keys]}
