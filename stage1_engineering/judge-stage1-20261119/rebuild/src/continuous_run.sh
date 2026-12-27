#!/bin/bash
set -eu -o pipefail
source "$(dirname "$0")/public_env.sh"
exec 9>"$rb/continuous.lock"
flock -n 9
cd "$rb/src"
py="$rb/env/bin/python"
# The independent verifier runs the documented seeded witness after the smoke receipt.
until "$py" -I -B -c 'import json,sys
from pathlib import Path
r=Path(sys.argv[1]); p=r/"smoke/PASSED.json";w=r/"logs/eight-gpu-witness.json"
if not(p.is_file() and w.is_file()):sys.exit(1)
ready=json.loads(p.read_bytes());test=json.loads(w.read_bytes())
sys.exit(0 if test["exit"]==0 and test["run_id"]==ready["run_id"] and test["start"]>ready["time"] else 1)' "$rb"; do sleep 10; done
"$py" -I -B "$rb/src/environment_receipt.py"
"$py" -I -B "$rb/src/run_chain.py" full
"$py" -I -B "$rb/src/report_chain.py"
"$py" -I -B "$rb/src/final_stage.py"
