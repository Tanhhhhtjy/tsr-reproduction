#!/bin/bash
set -eu
here=$(cd "$(dirname "$0")" && pwd)
exec "$here/../env/bin/python" -I -B "$here/isolated_entry.py" "$@"
