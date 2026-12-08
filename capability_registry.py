"""Portable inventory of bundled public contracts and Workbench policy."""
from __future__ import annotations

import json
from urllib.parse import urlsplit

from catalog import ORIGIN, ROOT

PAGINATION_PARAMETER_NAMES = {
    'after', 'cursor', 'limit', 'nextpageid', 'offset', 'page', 'pageid', 'pagenumber',
    'pagesize', 'pagetoken', 'size',
}
PATCH_FORMATS = {
    'application/json-patch+json': 'json_patch',
    'application/merge-patch+json': 'json_merge_patch',
}


def _pointer(value):
    return value.replace('~', '~0').replace('/', '~1')


def _family_evidence(catalog, family):
    spec = catalog.specs[family]
    source = catalog.sources.get(family, {})
    filename = catalog.spec_files[family]
    documentation = source.get('documentation_urls') or [
        url for url in (source.get('documentation_url') or source.get('overview_url'),) if url
    ]
    return {
        'title': spec.get('info', {}).get('title'),
        'api_version': spec.get('info', {}).get('version'),
        'schema_version': spec.get('openapi') or spec.get('swagger'),
        'documentation_urls': documentation,
        'specification_url': source.get('specification_url') or source.get('source_url'),
        'source_kind': source.get('source_kind') or 'vendor_openapi',
        'verified_at': (source.get('verified_at') or source.get('downloaded_at')
                        or source.get('verified_date') or source.get('manifest_verified_at')),
        'source_sha256': source.get('source_sha256') or (
            source.get('sha256') if source.get('retrieval_method') else None),
        'bundled_file': 'contracts/' + filename,
        'bundled_sha256': catalog.hashes[filename],
    }


def _entry(catalog, operation):
    family = operation['family']
    spec = catalog.specs[family]
    path = operation['schema_path']
    path_item = spec['paths'][path]
    method = operation['method'].lower()
    contract = path_item[method]
    servers = contract.get('servers') or path_item.get('servers') or spec.get('servers')
    base_url = servers[0]['url'] if servers else ORIGIN + spec.get('basePath', '')
    origin = urlsplit(base_url)
    customer_available = operation['executable']
    write = operation['write']
    sensitive = operation['sensitive']
    pagination_candidates = [
        parameter['name'] for parameter in operation['params']
        if parameter['in'] == 'query' and parameter['name'].lower() in PAGINATION_PARAMETER_NAMES
    ]
    return {
        'id': operation['id'],
        'family': family,
        'feature': operation['feature'],
        'feature_name': catalog.features[operation['feature']]['name'],
        'action': operation['title'],
        'description': contract.get('description'),
        'method': operation['method'],
        'base_url': base_url,
        'endpoint': operation['path'],
        'origin': f'{origin.scheme}://{origin.netloc}' if origin.netloc else None,
        'operation_pointer': f'/paths/{_pointer(path)}/{method}',
        'deprecated': operation['deprecated'],
        'partner_or_callback': operation['partner'],
        'openapi_security': operation['security'],
        'oauth_scopes': operation['scopes'],
        'parameters': operation['params'],
        'request_body': contract.get('requestBody'),
        'client_request_media': operation['media'],
        'patch_formats': [PATCH_FORMATS[m] for m in operation['media'] if m in PATCH_FORMATS],
        'pagination_parameter_candidates': pagination_candidates,
        'responses': operation['responses'],
        'workbench': {
            'availability': 'customer_contract' if customer_available else 'reference_only',
            'block_reasons': operation['blocked'],
            'request_class': 'change' if write else 'read',
            'request_class_basis': 'http_method',
            'risk': ('restricted_reference' if not customer_available else
                     'reviewed_delete_or_deactivate' if method == 'delete' else
                     'reviewed_change' if write else
                     'credential_exposure' if sensitive else 'read_requires_context'),
            'review_required_for_live_change': customer_available and write,
            'credential_output_requires_acknowledgement': customer_available and sensitive,
        },
        'tenant_verified': False,
        'tenant_permissions': None,
        'product_entitlement': None,
        'rate_limit': None,
        'dependencies': None,
        'idempotency': None,
        'independent_verification': None,
        'recovery_strategy': 'reconcile_before_retry' if write else None,
    }


def inventory(catalog):
    webhook = json.loads((ROOT / 'SmartRecruiters_Webhook_Events.json').read_text())
    operations = [
        _entry(catalog, op)
        for op in sorted(catalog.operations.values(), key=lambda op: op['id'])
    ]
    # Each referenced OpenAPI document is embedded once so JSON references remain
    # resolvable without requesting live endpoints or repeating full schemas per row.
    return {
        'inventory_version': 1,
        'summary': {**catalog.summary(), 'webhook_event_types': len(webhook['events'])},
        'coverage': 'bundled_public_contract_snapshot',
        'evidence': {family: _family_evidence(catalog, family) for family in sorted(catalog.specs)},
        'operations': operations,
        'contracts': {family: catalog.specs[family] for family in sorted(catalog.specs)},
        'webhook_events': webhook['events'],
    }
