"""Record a non-secret command and process status under this phase directory."""
import datetime
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import time

base = Path(__file__).resolve().parent
name, *cmd = sys.argv[1:]
if Path(name).name != name:
    raise ValueError(name)
env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", HF_HUB_OFFLINE="1",
           HF_HOME=str(base/"resources"/"hf"), TORCH_HOME=str(base/"resources"/"torch"),
           XDG_CACHE_HOME=str(base/"resources"/"cache"), CUDA_CACHE_DISABLE="1",
           MPLCONFIGDIR=str(base/"resources"/"mpl"), CUBLAS_WORKSPACE_CONFIG=":4096:8",
           TOKENIZERS_PARALLELISM="false")
tmp = base/"resources"/"tmp"
tmp.mkdir(exist_ok=True)
env["TMPDIR"] = str(tmp)
t = time.monotonic()
with (base/"logs"/(name+".log")).open("w", buffering=1) as log:
    print(datetime.datetime.now().astimezone().isoformat(), shlex.join(cmd), file=log)
    run = subprocess.run(cmd, cwd=base, env=env, stdout=log, stderr=subprocess.STDOUT)
    print(json.dumps({"exit":run.returncode, "elapsed_seconds":round(time.monotonic()-t,2)}), file=log)
print(name, run.returncode)
sys.exit(run.returncode)
