"""Launch bounded deterministic J1 readout on currently idle A800 GPUs."""
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
PY = ROOT / "engineering/judge-stage1-20261119/rebuild/env/bin/python"
GPUS = [3, 4, 5, 6, 7]


def now():
    return datetime.now().astimezone().isoformat()


def main():
    query = subprocess.check_output([
        "nvidia-smi", "--query-gpu=index,memory.used", "--format=csv,noheader,nounits"
    ], text=True)
    used = {int(line.split(",")[0]): int(line.split(",")[1]) for line in query.splitlines()}
    busy = [gpu for gpu in GPUS if used.get(gpu, 10**9) >= 500]
    if busy:
        raise RuntimeError(f"GPUs no longer idle: {busy}")
    (OUT / "logs").mkdir(exist_ok=True)
    (OUT / "tmp").mkdir(exist_ok=True)
    processes = []
    for rank, gpu in enumerate(GPUS):
        command = [str(PY), "-I", "-B", str(OUT / "raw_j1.py"), str(rank), str(len(GPUS))]
        env = dict(
            os.environ,
            CUDA_VISIBLE_DEVICES=str(gpu),
            HF_HUB_OFFLINE="1",
            TRANSFORMERS_OFFLINE="1",
            TOKENIZERS_PARALLELISM="false",
            OMP_NUM_THREADS="4",
            OPENBLAS_NUM_THREADS="1",
            PYTHONDONTWRITEBYTECODE="1",
            CUBLAS_WORKSPACE_CONFIG=":4096:8",
            TMPDIR=str(OUT / "tmp"),
        )
        log_path = OUT / "logs" / f"raw-j1-{rank}.log"
        log = log_path.open("a")
        start = now()
        tic = time.monotonic()
        with log:
            print(start, json.dumps(command), file=log, flush=True)
            log.flush()
            proc = subprocess.Popen(command, cwd=OUT, env=env, stdout=log, stderr=subprocess.STDOUT)
        processes.append((rank, gpu, command, start, tic, proc, log_path))
    failures = []
    for rank, gpu, command, start, tic, proc, log_path in processes:
        code = proc.wait()
        receipt = {
            "command": command,
            "gpu": gpu,
            "start": start,
            "end": now(),
            "seconds": time.monotonic() - tic,
            "exit": code,
            "log": str(log_path),
        }
        (OUT / "logs" / f"raw-j1-{rank}.json").write_text(json.dumps(receipt, indent=2) + "\n")
        print(json.dumps(receipt), flush=True)
        if code:
            failures.append(rank)
    if failures:
        raise SystemExit(f"raw J1 workers failed: {failures}")


if __name__ == "__main__":
    main()
