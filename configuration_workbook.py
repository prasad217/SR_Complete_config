"""Read existing question workbooks and typed configuration sheets."""
from collections import defaultdict
from hashlib import sha256

from catalog import Problem
from configuration_platform import (MAX_RECORDS, RESOURCE_SCHEMAS, CellEvidence, DesiredRecord,
                                    ResourceKey, parse_dependency)
from question_import import norm, preview, read_source

SHEETS = {norm(schema.label): module for module, schema in RESOURCE_SCHEMAS.items()}
SHEETS.update({'organizationfields': 'org_field', 'orgfields': 'org_field', 'locations': 'location',
               'approvals': 'approval'})
SHEETS.pop('screeningquestions')
SHEETS.pop('jobspecificquestions')


def address(column, row):
    letters = ''
    column += 1
    while column:
        column, remainder = divmod(column - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters + str(row)


def cells(headers, values, sheet, row):
    return {header: (str(values[index]).strip(), CellEvidence(sheet, address(index, row)))
            for index, header in enumerate(headers) if header and index < len(values)
            and str(values[index]).strip()}


def split(value):
    return [part.strip() for part in value.split('|') if part.strip()]


def literal(value, kind):
    if '[FORMULA:' in value.upper():
        raise ValueError('Use literal cells.')
    if kind is list:
        return split(value)
    if kind is bool:
        flags = {'yes': True, 'true': True, '1': True, 'no': False, 'false': False, '0': False}
        if value.casefold() not in flags:
            raise ValueError('Use Yes or No.')
        return flags[value.casefold()]
    return value


def read_configuration(payload):
    source = read_source(payload)
    raw, sheets, hidden = source
    records, issues, ignored, generic = [], [], [], []
    external = defaultdict(list)
    resolved_external = set()
    try:
        questions = preview({**payload, 'kind': 'both'}, source=source)
    except Problem as error:
        if error.code != 'UNRECOGNISED_TEMPLATE':
            raise
        questions = None
    question_sheets = set()
    if questions:
        question_sheets.update(mapping['sheet'] for mapping in questions['mappings'])
        issues.extend(questions['diagnostics'])
        for row in questions['rows']:
            if row['status'] == 'SKIPPED_STANDARD':
                ignored.append({'sheet': row['sheet'], 'row': row['row'], 'reason': 'Standard question'})
                continue
            module = 'job_specific_question' if row['scope'] == 'job_specific' else 'screening_question'
            question = row['question']
            values = {key: value for key, value in question.items() if key in RESOURCE_SCHEMAS[module].fields
                      and value is not None}
            try:
                key = ResourceKey.parse(module, question['title'])
            except Problem:
                issues.append({'sheet': row['sheet'], 'row': row['row'], 'detail': 'Question has no usable title.'})
                continue
            locations = {key: (CellEvidence(row['sheet'], cell),) for key, cell in row['cells'].items() if cell}
            if 'title' in locations:
                locations['key'] = locations['title']
            for prop in ('answers', 'currency', 'inputSize'):
                evidence = row['answerProvenance']
                if prop == 'answers' or evidence['inlineFormat'] == 'contextual':
                    locations[prop] = (*locations.get(prop, ()),
                                       *(locations.get('answers', ()) if prop != 'answers' else ()),
                                       *(CellEvidence(entry['sheet'], entry['cell'], 'external')
                                         for entry in evidence['external'] if entry['cell']))
            records.append(DesiredRecord(key, values, evidence=locations, issues=tuple(row['errors'])))
    for sheet, rows in sheets:
        name = norm(sheet)
        if sheet in question_sheets:
            continue
        if name not in {'values', 'configurations', 'csv'} and name not in SHEETS:
            ignored.append({'sheet': sheet, 'reason': 'No configuration schema matched this sheet'})
            continue
        names = {'module', 'key', 'property', 'value'} if name == 'values' else (
            {'key'} if name in SHEETS else {'module', 'key'})
        header_index = next((i for i, (_, row) in enumerate(rows[:30]) if names <= set(map(norm, row))), None)
        if header_index is None and questions and name == 'questionsets':
            ignored.append({'sheet': sheet, 'reason': 'Legacy question-set layout requires a reviewed mapping'})
            continue
        if header_index is None:
            issues.append({'sheet': sheet, 'detail': 'Required configuration headers are missing.'})
            continue
        header = [norm(value) for value in rows[header_index][1]]
        for col in set(header) - {''}:
            if header.count(col) > 1:
                raise Problem(f'The {sheet} sheet has a repeated column heading.', 422, 'AMBIGUOUS_HEADER')
        for row_number, row in rows[header_index + 1:]:
            row_cells = cells(header, row, sheet, row_number)
            if not row_cells:
                continue
            try:
                module = SHEETS[name] if name in SHEETS else row_cells['module'][0].lower()
                key = ResourceKey.parse(module, literal(row_cells['key'][0], str))
                if name == 'values':
                    property_name = row_cells['property'][0]
                    prop = next(p for p in RESOURCE_SCHEMAS[module].fields if norm(p) == norm(property_name))
                    if RESOURCE_SCHEMAS[module].fields[prop] is not list:
                        raise ValueError()
                    value, evidence = row_cells['value']
                    source = row_cells.get('order')
                    order = int(source[0]) if source else None
                    if order is not None and order < 1:
                        raise ValueError()
                    external[(key, prop)].append((literal(value, str),
                                                 CellEvidence(sheet, evidence.cell, 'external'), order,
                                                 source[1] if source else None))
                else:
                    generic.append((key, row_cells))
            except (KeyError, ValueError, StopIteration, Problem):
                issues.append({'sheet': sheet, 'row': row_number, 'detail': 'Unusable module, resource key, or external value.'})
    for key, row_cells in generic:
        values, dependencies, row_issues = {}, [], []
        locations = {column: (origin,) for column, (_, origin) in row_cells.items()}
        for prop, kind in RESOURCE_SCHEMAS[key.module].fields.items():
            inline = row_cells.get(norm(prop))
            extras = external.get((key, prop), [])
            if inline:
                locations[prop] = (inline[1],)
                try:
                    values[prop] = literal(inline[0], kind)
                except ValueError as error:
                    row_issues.append(f'{prop}: {error}')
            if extras:
                resolved_external.add((key, prop))
                ordered = [entry[2] for entry in extras if entry[2] is not None]
                if ordered:
                    if len(ordered) != len(extras) or len(set(ordered)) != len(ordered):
                        row_issues.append(f'Use unique explicit order values for all external {prop} rows.')
                    else:
                        extras = sorted(extras, key=lambda entry: entry[2])
                locations[prop] = (*locations.get(prop, ()), *(entry[1] for entry in extras))
                order_cells = tuple(CellEvidence(entry[3].sheet, entry[3].cell, 'external_order')
                                    for entry in extras if entry[3])
                if order_cells:
                    locations[prop + 'Order'] = order_cells
                external_values = [entry[0] for entry in extras]
                if len(set(external_values)) != len(external_values):
                    row_issues.append(f'External {prop} contains repeated values.')
                if prop in values and values[prop] != external_values:
                    row_issues.append(f'Inline and external values disagree for {prop}.')
                else:
                    values[prop] = external_values
        try:
            dependencies = [parse_dependency(value) for value in split(literal(row_cells.get('dependencies', ('',))[0], str))]
            source_key = literal(row_cells.get('sourcekey', ('',))[0], str) or None
        except (Problem, ValueError) as error:
            row_issues.append(str(error))
            source_key = None
        recognized = {'module', 'key', 'dependencies', 'sourcekey', *map(norm, RESOURCE_SCHEMAS[key.module].fields)}
        for column in sorted(set(row_cells) - recognized):
            row_issues.append(f'Unmapped column {column} contains a value.')
        records.append(DesiredRecord(key, values, tuple(dependencies), locations, tuple(row_issues), source_key))
    for key, prop in sorted(set(external) - resolved_external):
        issues.append({'resource': key.name, 'detail': f'Orphan external values for {prop}.'})
    if not 0 < len(records) <= MAX_RECORDS:
        raise Problem('Provide 1 to 3,000 desired configuration records. Check the workbook headers and scope.', 422,
                      'RECORD_LIMIT', {'issues': issues[:25]})
    return records, {'sha256': sha256(raw).hexdigest(), 'issues': issues, 'ignored': ignored,
                     'hidden_sheets': hidden}
