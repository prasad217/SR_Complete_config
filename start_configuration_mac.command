#!/bin/bash
set -euo pipefail

checkout="$(cd "$(dirname "$0")" && pwd)"
port="${SR_WORKBENCH_PORT:-18814}"

cd "$checkout"
printf 'Synthetic configuration workspace: http://127.0.0.1:%s/#configure\n' "$port"
exec python3 bootstrap.py --demo-only --read-only --port "$port" "$@"
