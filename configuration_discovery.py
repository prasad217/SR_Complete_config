"""Bounded, read-only discovery through verified Configuration API contracts."""
from dataclasses import dataclass

from catalog import Problem
from configuration_platform import MAX_SNAPSHOT, ObservedRecord, RESOURCE_SCHEMAS, ResourceKey, plan_configuration
from configuration_workbook import read_configuration

PAGE_LIMIT = 20
PAGE_SIZE = 300


@dataclass(frozen=True)
class DiscoveryAdapter:
    endpoint: str
    fields: dict
    identity: str = 'id'
    paginated: bool = False
    projected: bool = False
    category: str = ''

    @property
    def path(self):
        return '/configuration/' + self.endpoint

    def normalize(self, module, row):
        if not isinstance(row, dict) or not isinstance(row.get('id'), str) or not row['id'].strip():
            raise ValueError('Missing stable identifier')
        key = row.get(self.identity)
        if not isinstance(key, str):
            raise ValueError('Missing comparison key')
        values = {name: row[field] for name, field in self.fields.items() if row.get(field) is not None}
        if any(field not in values for field in RESOURCE_SCHEMAS[module].required):
            raise ValueError('Missing required configuration value')
        return ObservedRecord.parse({'module': module, 'key': key, 'record_id': row['id'], 'values': values})


ADAPTERS = {
    'job_field': DiscoveryAdapter('job-properties', {'label': 'label', 'category': 'category', 'visible': 'visible'},
                                  identity='key', category='job'),
    'org_field': DiscoveryAdapter('job-properties', {'label': 'label', 'visible': 'visible'},
                                  identity='key', category='organization'),
    'department': DiscoveryAdapter('departments', {'name': 'label'}),
    'location': DiscoveryAdapter('predefined-locations', {'name': 'title', 'city': 'city', 'country': 'countryCode'},
                                 identity='identifier', paginated=True),
    'hiring_process': DiscoveryAdapter('hiring-processes', {'name': 'name'}, projected=True),
    'application_field': DiscoveryAdapter('candidate-properties', {'label': 'label', 'type': 'type'}, identity='key'),
    'access_group': DiscoveryAdapter('access-groups', {'name': 'name'}, paginated=True, projected=True),
    'career_site': DiscoveryAdapter('career-sites', {'name': 'name', 'locale': 'language'},
                                    paginated=True, projected=True),
}
FIELD_OPTION_ADAPTER = DiscoveryAdapter('job-properties/{id}/values', {'label': 'label'}, paginated=True)
DISCOVERY_PATHS = frozenset(adapter.path for adapter in (*ADAPTERS.values(), FIELD_OPTION_ADAPTER))


def read_pages(workspace, adapter, path_params=None):
    operation = workspace.lookup_op('GET', adapter.path)
    if not operation:
        return [], 'unsupported_contract'
    rows, seen = [], set()
    if path_params:
        request = {'operation_id': operation['id'], 'path_params': path_params}
    else:
        request = {'operation_id': operation['id']}
    max_size = next((p.get('schema', {}).get('maximum', PAGE_SIZE) for p in operation.get('params', [])
                     if p.get('name') == 'pageSize'), PAGE_SIZE)
    page_size = min(PAGE_SIZE, max_size)
    query = {'pageSize': page_size} if adapter.paginated else {}
    for _ in range(PAGE_LIMIT):
        try:
            reply = workspace.read({**request, 'query': query})
        except Problem as error:
            return rows, 'permission_denied' if error.status in (401, 403) else 'request_failed'
        page = reply.get('data')
        if workspace.mode == 'demo':
            if isinstance(page, list):
                page = {'content': page, 'totalFound': len(page)}
            elif isinstance(page, dict) and isinstance(page.get('content'), list):
                page = {'totalFound': len(page['content']), **page}
        if not isinstance(page, dict) or not isinstance(page.get('content'), list):
            return rows, 'unexpected_response'
        rows.extend(page['content'][:MAX_SNAPSHOT - len(rows)])
        if len(rows) == MAX_SNAPSHOT and len(page['content']) > 0:
            return rows, 'record_limit_reached'
        next_page = page.get('nextPageId')
        if next_page in (None, ''):
            total = page.get('totalFound')
            if not adapter.paginated and (type(total) is not int or total != len(rows)):
                return rows, 'unconfirmed_total'
            return rows, 'complete'
        if not adapter.paginated or not isinstance(next_page, str) or len(next_page) > 1024 or next_page in seen:
            return rows, 'invalid_pagination'
        seen.add(next_page)
        query = {'pageSize': page_size, 'pageId': next_page}
    return rows, 'page_limit_reached'


def discover_configuration(workspace, modules, expected_company, workbook=None, option_parent=None):
    if not workspace.verified or not isinstance(expected_company, str) or expected_company != workspace.company.get('id'):
        raise Problem('Verify and select your connected company before discovery.', 409, 'TENANT_MISMATCH')
    if (not isinstance(modules, list) or not 0 < len(modules) <= len(RESOURCE_SCHEMAS) or
            any(not isinstance(module, str) or module not in RESOURCE_SCHEMAS for module in modules)):
        raise Problem('Select supported configuration modules for discovery.', 422, 'INVALID_DISCOVERY')
    generation = workspace.generation
    parsed = read_configuration(workbook) if workbook else None
    records, coverage, pages = [], {}, {}
    for module in dict.fromkeys(modules):
        if module == 'field_option' and option_parent is not None:
            parent = ResourceKey.parse('job_field', option_parent).key
            parent_adapter = ADAPTERS['job_field']
            if parent_adapter.path not in pages:
                pages[parent_adapter.path] = read_pages(workspace, parent_adapter)
            available_fields, parent_status = pages[parent_adapter.path]
            match = [row for row in available_fields if isinstance(row, dict) and row.get('category') == 'job'
                     and isinstance(row.get('key'), str) and row['key'].strip().casefold() == parent]
            values, status = [], parent_status
            if parent_status == 'complete' and len(match) == 1 and isinstance(match[0].get('id'), str):
                values, status = read_pages(workspace, FIELD_OPTION_ADAPTER, {'id': match[0]['id']})
                if status == 'complete':
                    status = 'scoped_inventory'
            elif parent_status == 'complete':
                status = 'parent_missing_or_ambiguous'
            selected = []
            for row in values:
                try:
                    keyed = {**row, 'key': parent+'/'+row['id']}
                    selected.append(DiscoveryAdapter(FIELD_OPTION_ADAPTER.endpoint, FIELD_OPTION_ADAPTER.fields,
                                                     identity='key').normalize(module, keyed))
                except (TypeError, KeyError, ValueError, Problem):
                    status = 'unmapped_records'
            remaining = MAX_SNAPSHOT-len(records)
            if len(selected) > remaining:
                selected = selected[:remaining]
                status = 'record_limit_reached'
            records.extend(selected)
            coverage[module] = {'status': status, 'records': len(selected), 'endpoint': FIELD_OPTION_ADAPTER.path,
                                'scope': parent}
            continue
        adapter = ADAPTERS.get(module)
        if adapter is None:
            coverage[module] = {'status': 'unavailable', 'records': 0, 'endpoint': None}
            continue
        if adapter.path not in pages:
            pages[adapter.path] = read_pages(workspace, adapter)
        data, status = pages[adapter.path]
        selected = []
        for row in data:
            try:
                if adapter.category and isinstance(row, dict):
                    category = row.get('category')
                    if category in {'job', 'organization'} and category != adapter.category:
                        continue
                    if category != adapter.category:
                        raise ValueError('Unrecognized category')
                selected.append(adapter.normalize(module, row))
            except (ValueError, Problem):
                if status == 'complete':
                    status = 'unmapped_records'
        if adapter.projected and status == 'complete':
            status = 'projected_inventory'
        available = MAX_SNAPSHOT - len(records)
        if len(selected) > available:
            selected = selected[:available]
            status = 'record_limit_reached'
        coverage[module] = {'status': status, 'records': len(selected), 'endpoint': adapter.path}
        records.extend(selected)
    if workspace.generation != generation or workspace.company.get('id') != expected_company:
        raise Problem('The connection changed during discovery. Run the read again.', 409, 'TENANT_MISMATCH')
    complete = {module for module, info in coverage.items() if info['status'] == 'complete'}
    result = {'company': expected_company, 'mode': workspace.mode, 'coverage': coverage,
              'complete_modules': sorted(complete), 'observed': [record.external() for record in records]}
    if parsed:
        desired, source = parsed
        comparison = plan_configuration(desired, records, complete, 'COMPARE_ONLY')
        result['comparison'] = {**comparison, 'source': source}
    return result
