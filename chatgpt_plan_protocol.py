"""Official preview inference protocol. Authentication and transport are injected."""
import json
from typing import Iterable, Protocol
from catalog import Problem

MODEL_ROUTE = '/v1/models'
RESPONSE_ROUTE = '/v1/responses'
MAX_STREAM_BYTES = 1_000_000


class PlanTransport(Protocol):
    """A registered local application's authorized transport, with tokens kept off the UI."""

    def get_json(self, route: str) -> dict: ...

    def post_sse(self, route: str, payload: dict) -> Iterable[bytes]: ...


def protocol_error():
    return Problem('ChatGPT did not return a complete structured proposal.', 502, 'INVALID_MODEL')


def parse_proposal_events(lines):
    text = []
    parts = []
    size = 0
    for line in lines:
        size += len(line)
        if size > MAX_STREAM_BYTES:
            raise protocol_error()
        try:
            line = line.decode('utf-8').rstrip('\r\n')
        except (UnicodeDecodeError, AttributeError):
            raise protocol_error() from None
        if line.startswith('data:'):
            parts.append(line[5:].lstrip(' '))
        elif not line and parts:
            try:
                event = json.loads('\n'.join(parts))
            except ValueError:
                raise protocol_error() from None
            parts = []
            if not isinstance(event, dict):
                raise protocol_error()
            event_type = event.get('type')
            if event_type == 'response.output_text.delta':
                delta = event.get('delta')
                if not isinstance(delta, str):
                    raise protocol_error()
                text.append(delta)
            elif event_type == 'response.completed':
                completed = event.get('response')
                if not isinstance(completed, dict) or completed.get('status') != 'completed':
                    raise protocol_error()
                try:
                    result = json.loads(''.join(text))
                    json.dumps(result, allow_nan=False)
                except (TypeError, ValueError):
                    raise protocol_error() from None
                if not isinstance(result, dict):
                    raise protocol_error()
                return result
            elif event_type in {'error', 'response.failed', 'response.incomplete', 'response.refusal.delta'}:
                raise protocol_error()
    raise protocol_error()


class ChatGPTPlanProtocol:
    """Implements the proposed provider interface using an authorized local transport."""

    def __init__(self, transport: PlanTransport, instructions: str):
        self.transport = transport
        self.instructions = instructions

    def models(self):
        data = self.transport.get_json(MODEL_ROUTE)
        entries = data.get('data') if isinstance(data, dict) else None
        if not isinstance(entries, list):
            raise protocol_error()
        return sorted({item['id'] for item in entries if isinstance(item, dict) and isinstance(item.get('id'), str)})

    def interpret(self, model, text, context, operations):
        if model not in self.models():
            raise Problem('Choose a model available to this ChatGPT connection.', 422, 'INVALID_MODEL')
        input_text = json.dumps({'request': text, 'pending_context': context, 'catalog_data': operations},
                                allow_nan=False)
        body = {'model': model, 'store': False, 'stream': True, 'instructions': self.instructions,
                'input': [{'role': 'user', 'content': input_text}]}
        return parse_proposal_events(self.transport.post_sse(RESPONSE_ROUTE, body))
