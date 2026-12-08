"""Typed desired state, observed state and deterministic review plans."""

import hashlib
import heapq
import json
import unicodedata
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass, field
from enum import Enum

from catalog import Problem

SCHEMA_VERSION = 1
MAX_RECORDS = 3000
MAX_SNAPSHOT = 6000


class Mode(str, Enum):
    AUTO = 'AUTO'
    CREATE_MISSING = 'CREATE_MISSING'
    UPDATE_EXISTING = 'UPDATE_EXISTING'
    MERGE = 'MERGE'
    REPLACE_CONFIGURATION = 'REPLACE_CONFIGURATION'
    SYNCHRONIZE = 'SYNCHRONIZE'
    SKIP_EXISTING = 'SKIP_EXISTING'
    COMPARE_ONLY = 'COMPARE_ONLY'
    MIGRATE = 'MIGRATE'
    MANUAL_REVIEW = 'MANUAL_REVIEW'


@dataclass(frozen=True)
class ResourceSchema:
    label: str
    fields: dict
    required: tuple
    simulator: bool = True


QUESTION_FIELDS = {'question': str, 'type': str, 'inputSize': str, 'selectionType': str,
                   'answers': list, 'diversity': bool, 'currency': str, 'required': bool,
                   'category': str, 'questionSet': str}
RESOURCE_SCHEMAS = {
    'job_field': ResourceSchema('Job fields', {'label': str, 'category': str, 'visible': bool}, ('label', 'category')),
    'org_field': ResourceSchema('Organization fields', {'label': str, 'visible': bool}, ('label',)),
    'field_option': ResourceSchema('Field options', {'label': str}, ('label',)),
    'department': ResourceSchema('Departments', {'name': str}, ('name',)),
    'location': ResourceSchema('Predefined locations', {'name': str, 'city': str, 'country': str}, ('name', 'city', 'country')),
    'organization_structure': ResourceSchema('Organization structures', {'name': str, 'entries': list}, ('name',), False),
    'hiring_process': ResourceSchema('Hiring processes', {'name': str, 'steps': list}, ('name',), False),
    'approval': ResourceSchema('Approval sets', {'name': str, 'approvers': list}, ('name',), False),
    'screening_question': ResourceSchema('Screening questions', QUESTION_FIELDS, ('question', 'type')),
    'job_specific_question': ResourceSchema('Job-specific questions', QUESTION_FIELDS, ('question', 'type')),
    'application_field': ResourceSchema('Application fields', {'label': str, 'type': str}, ('label',), False),
    'career_site': ResourceSchema('Career sites', {'name': str, 'locale': str}, ('name',), False),
    'access_group': ResourceSchema('Access groups', {'name': str, 'criteria': list}, ('name',), False),
    'question_set': ResourceSchema('Question sets', {'name': str, 'questions': list}, ('name',), False),
    'application_form': ResourceSchema('Application forms', {'name': str, 'fields': list, 'criteria': list}, ('name',), False),
    'brand': ResourceSchema('Brands', {'name': str, 'locale': str}, ('name',), False),
    'email_template': ResourceSchema('Email templates', {'name': str, 'subject': str, 'body': str}, ('name',), False),
    'hiring_workflow': ResourceSchema('Hiring workflows', {'name': str, 'steps': list, 'triggers': list}, ('name',), False),
    'interview_template': ResourceSchema('Interview templates', {'name': str, 'duration': str, 'interviewers': list}, ('name',), False),
    'job_template': ResourceSchema('Job templates', {'name': str, 'title': str, 'description': str}, ('name',), False),
    'offer_template': ResourceSchema('Offer templates', {'name': str, 'locale': str, 'mergeFields': list}, ('name',), False),
    'rejection_reason': ResourceSchema('Rejection reasons', {'label': str, 'active': bool}, ('label',), False),
    'system_role': ResourceSchema('System roles', {'name': str, 'permissions': list}, ('name',), False),
}


def canonical_json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, separators=(',', ':'), allow_nan=False)


def digest(value):
    return hashlib.sha256(canonical_json(value).encode()).hexdigest()


def key_text(value):
    if not isinstance(value, str):
        raise Problem('Resource keys must be text.', 422, 'INVALID_RESOURCE')
    value = ' '.join(unicodedata.normalize('NFKC', value).casefold().split())
    if not value or len(value) > 160 or ':' in value or any(ord(char) < 32 for char in value):
        raise Problem('Use a nonempty resource key without colons, up to 160 characters.', 422, 'INVALID_RESOURCE')
    return value


@dataclass(frozen=True, order=True)
class ResourceKey:
    module: str
    key: str

    @classmethod
    def parse(cls, module, key):
        if not isinstance(module, str) or module not in RESOURCE_SCHEMAS:
            raise Problem('Choose a supported configuration resource type.', 422, 'INVALID_RESOURCE')
        return cls(module, key_text(key))

    @property
    def name(self):
        return self.module + ':' + self.key


@dataclass(frozen=True)
class CellEvidence:
    sheet: str
    cell: str
    source: str = 'workbook'


@dataclass(frozen=True)
class DesiredRecord:
    key: ResourceKey
    values: dict
    dependencies: tuple[ResourceKey, ...] = ()
    evidence: dict[str, tuple[CellEvidence, ...]] = field(default_factory=dict)
    issues: tuple[str, ...] = ()
    source_key: str | None = None


@dataclass(frozen=True)
class ObservedRecord:
    key: ResourceKey
    record_id: str
    values: dict
    version: str

    @classmethod
    def parse(cls, raw):
        if not isinstance(raw, dict):
            raise Problem('Snapshot records must be JSON objects.', 422, 'INVALID_SNAPSHOT')
        key = ResourceKey.parse(raw.get('module'), raw.get('key'))
        record_id = raw.get('record_id')
        values = raw.get('values')
        if not isinstance(record_id, str) or not record_id or len(record_id) > 160:
            raise Problem('Every observed record requires a stable record ID.', 422, 'INVALID_SNAPSHOT')
        if value_issues(key.module, values):
            raise Problem('Snapshot contains invalid configuration values.', 422, 'INVALID_SNAPSHOT')
        return cls(key, record_id, values, digest([record_id, values]))

    def external(self):
        return {'module': self.key.module, 'key': self.key.key, 'record_id': self.record_id,
                'values': self.values, 'version': self.version}


@dataclass(frozen=True)
class VerificationContract:
    strategy: str
    before_version: str | None
    expected_id: str | None
    expected_values: dict


def value_issues(module, values):
    schema = RESOURCE_SCHEMAS[module]
    if not isinstance(values, dict):
        return ['Configuration values must be an object.']
    issues = []
    for key, value in values.items():
        kind = schema.fields.get(key)
        if kind is None or type(value) is not kind:
            issues.append(f'{key} has the wrong type or is outside the module schema.')
        elif kind is str and (len(value) > 2000 or ('\x00' in value)):
            issues.append(f'{key} contains unsupported or oversized text.')
        elif kind is list and (len(value) > 200 or any(type(item) is not str or not item.strip()
                                                       or len(item) > 400 for item in value)):
            issues.append(f'{key} must contain up to 200 nonempty text values.')
    return issues


def snapshot_records(rows):
    if not isinstance(rows, list) or len(rows) > MAX_SNAPSHOT:
        raise Problem('Provide a snapshot of up to 6,000 records.', 422, 'INVALID_SNAPSHOT')
    records = [ObservedRecord.parse(raw) for raw in rows]
    if len({(row.key, row.record_id, row.version) for row in records}) != len(records):
        raise Problem('Remove repeated identical snapshot rows.', 422, 'DUPLICATE_SNAPSHOT_ROW')
    return sorted(records, key=lambda row: (row.key, row.record_id, row.version))


def required_issues(schema, values):
    return [f'{key} is required.' for key in schema.required if not values.get(key)]


def proposed_values(before, desired, mode):
    if before is None or mode == Mode.REPLACE_CONFIGURATION:
        return dict(desired)
    proposed = {**before.values, **desired}
    if mode in {Mode.MERGE, Mode.SYNCHRONIZE}:
        for key, value in desired.items():
            existing = before.values.get(key)
            if isinstance(existing, list) and isinstance(value, list):
                proposed[key] = list(dict.fromkeys(existing + value))
    return proposed


def _ordered(rows):
    """Kahn ordering, including invalid rows so dependencies on those rows block."""
    first = {}
    for i, row in enumerate(rows):
        first.setdefault(row.key, i)
    waiting = {i: {first[d] for d in row.dependencies if d in first} for i, row in enumerate(rows)}
    outgoing = defaultdict(list)
    for child, parents in waiting.items():
        for parent in sorted(parents):
            outgoing[parent].append(child)
    available = [i for i, parents in waiting.items() if not parents]
    heapq.heapify(available)
    ordered = []
    while available:
        index = heapq.heappop(available)
        ordered.append(index)
        for child in outgoing[index]:
            waiting[child].remove(index)
            if not waiting[child]:
                heapq.heappush(available, child)
    unresolved = set(range(len(rows))) - set(ordered)
    return ordered + sorted(unresolved), unresolved


def plan_configuration(desired, observed, complete_modules, mode=Mode.AUTO):
    if not 0 < len(desired) <= MAX_RECORDS:
        raise Problem('Choose between 1 and 3,000 desired records.', 422, 'RECORD_LIMIT')
    try:
        mode = Mode(mode)
    except ValueError:
        raise Problem('Choose a valid comparison mode.', 422, 'INVALID_MODE') from None
    existing = defaultdict(list)
    observed_ids = Counter((record.key.module, record.record_id) for record in observed)
    for record in observed:
        existing[record.key].append(record)
    counts = Counter(record.key for record in desired)
    existing_by_label = defaultdict(list)
    for record in observed:
        label = record.values.get('label') or record.values.get('name')
        if label:
            existing_by_label[(record.key.module, label.casefold())].append(record)
    order, unresolved = _ordered(desired)
    known = {}
    result = []
    for index in order:
        record = desired[index]
        schema = RESOURCE_SCHEMAS[record.key.module]
        matches = existing[record.key]
        before = matches[0] if len(matches) == 1 else None
        issues = [*record.issues, *value_issues(record.key.module, record.values)]
        ambiguous = counts[record.key] != 1 or len(matches) > 1 or (
            before is not None and observed_ids[(before.key.module, before.record_id)] != 1)
        incomplete = not matches and record.key.module not in complete_modules
        if counts[record.key] != 1 or len(matches) > 1:
            issues.append('The resource identity is ambiguous.')
        if before and observed_ids[(before.key.module, before.record_id)] != 1:
            issues.append('The observed record ID identifies multiple snapshot rows.')
        if index in unresolved:
            issues.append('A dependency cycle prevents ordering.')
        if incomplete:
            issues.append('The snapshot cannot establish absence in this module.')
        label = record.values.get('label') or record.values.get('name')
        alternatives = [entry.key.key for entry in existing_by_label.get(
            (record.key.module, label.casefold()), []) if entry.key not in counts] if isinstance(label, str) else []
        identity_suggestions = sorted(set(alternatives))[:10] if not matches and not record.source_key else []
        if identity_suggestions:
            issues.append('A different existing key has the same label. Review the suggested identities before creating.')
        if record.key.module == 'field_option':
            parents = [x for x in record.dependencies if x.module in {'job_field', 'org_field', 'application_field'}]
            if len(parents) != 1:
                issues.append('A field option requires one explicit parent field.')
        for dependency in record.dependencies:
            parent_records = existing.get(dependency, [])
            if dependency in known:
                parent = known[dependency]
                valid = parent['action'] != Mode.MANUAL_REVIEW or (
                    mode == Mode.COMPARE_ONLY and len(parent_records) == 1)
                if parent['action'] == Mode.SKIP_EXISTING and not parent['before']:
                    valid = False
            else:
                valid = len(parent_records) == 1 and observed_ids[(dependency.module, parent_records[0].record_id)] == 1
            if not valid:
                issues.append(f'Dependency {dependency.name} requires review.')
        expected = proposed_values(before, record.values, mode)
        changed = before is None or canonical_json(before.values) != canonical_json(expected)
        skip = before is not None and (not changed or mode in {Mode.CREATE_MISSING, Mode.SKIP_EXISTING})
        if not skip and mode not in {Mode.COMPARE_ONLY, Mode.MANUAL_REVIEW}:
            issues.extend(required_issues(schema, expected))
            if not schema.simulator:
                issues.append('This resource has no reviewed simulation adapter.')
            if mode == Mode.MIGRATE and not record.source_key:
                issues.append('A migration requires an explicit source key.')
            if before is None and mode in {Mode.UPDATE_EXISTING, Mode.REPLACE_CONFIGURATION}:
                issues.append('This action requires an existing target.')
        if issues or mode == Mode.MANUAL_REVIEW:
            action = Mode.MANUAL_REVIEW
        elif mode == Mode.COMPARE_ONLY:
            action = Mode.COMPARE_ONLY
        elif skip:
            action = Mode.SKIP_EXISTING
        elif mode in {Mode.MERGE, Mode.REPLACE_CONFIGURATION, Mode.SYNCHRONIZE, Mode.MIGRATE}:
            action = mode
        else:
            action = Mode.UPDATE_EXISTING if before else Mode.CREATE_MISSING
        executable = action not in {Mode.MANUAL_REVIEW, Mode.SKIP_EXISTING, Mode.COMPARE_ONLY}
        if ambiguous or identity_suggestions:
            outcome = 'identity_ambiguous'
        elif incomplete:
            outcome = 'inventory_incomplete'
        elif before:
            outcome = 'changed' if changed else 'match'
        else:
            outcome = 'missing'
        old_values = before.values if before else {}
        proposal = {
            'index': index, 'resource': asdict(record.key), 'action': action.value,
            'outcome': outcome,
            'before': before.external() if before else None, 'proposed': expected,
            'dependencies': [asdict(key) for key in record.dependencies],
            'evidence': {name: [asdict(cell) for cell in cells] for name, cells in record.evidence.items()},
            'source_key': record.source_key, 'issues': issues, 'executable': executable,
            'identity_suggestions': identity_suggestions,
            'differences': [{
                'field': field_name, 'before': old_values.get(field_name), 'after': expected.get(field_name),
                'had_value': field_name in old_values, 'has_value': field_name in expected,
            } for field_name in sorted(old_values.keys() | expected.keys())
              if (field_name in old_values) != (field_name in expected) or old_values.get(field_name) != expected.get(field_name)],
            'verification': asdict(VerificationContract('exact_simulator_readback', before.version if before else None,
                                                        before.record_id if before else None, expected)) if executable else None,
        }
        known[record.key] = proposal
        result.append(proposal)
    return {'version': SCHEMA_VERSION, 'mode': mode.value, 'proposals': result,
            'summary': dict(Counter(row['action'] for row in result))}


def parse_dependency(value):
    module, separator, key = value.partition(':')
    if not separator:
        raise Problem('Dependencies use module:key.', 422, 'INVALID_DEPENDENCY')
    return ResourceKey.parse(module.strip(), key.strip())
