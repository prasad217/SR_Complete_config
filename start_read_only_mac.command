#!/bin/bash
cd "$(dirname "$0")" || exit 1
python3 bootstrap.py --read-only --port 8794
