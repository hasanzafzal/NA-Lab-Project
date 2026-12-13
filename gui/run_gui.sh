#!/usr/bin/env bash
set -eu
project_dir="$(cd -- "$(dirname -- "$0")/.." && pwd)"
if [ ! -x "$project_dir/.venv/bin/python" ]; then
    printf '%s\n' 'Create the project .venv and install requirements.txt first.' >&2
    exit 1
fi
exec "$project_dir/.venv/bin/python" "$project_dir/gui/app.py"
