"""Reconstruct and freeze the full legal pools for the approved paired diagnostics."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
LC = ROOT / "engineering/judge-lc-20261120"
sys.path.insert(0, str(LC / "src"))
import pool


def sha(path):
    return sha256(Path(path).read_bytes()).hexdigest()


def put(path, data):
    path = Path(path)
    assert path.resolve().is_relative_to(OUT)
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = (json.dumps(data, ensure_ascii=False, sort_keys=True, allow_nan=False) + "\n").encode()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as fp:
        tmp = Path(fp.name)
        try:
            fp.write(blob)
            fp.flush()
            os.fsync(fp.fileno())
            try:
                os.link(tmp, path)
            except FileExistsError:
                if path.read_bytes() != blob:
                    raise ValueError(f"immutable output differs: {path}")
        finally:
            tmp.unlink(missing_ok=True)


def main():
    spec = json.loads((OUT / "phase2-spec.json").read_text())
    h, pin = pool.frozen()
    assert pin == spec["holdout_sha256"]
    old = pool.old_holdout()
    full_rows, frame, blocked = pool.sampling_frame(old)
    rows = []
    total = bounded = 0
    for saved in h["rows"]:
        full = full_rows[saved["row"]]
        limited = pool.lc(full)
        assert [c["id"] for c in limited] == [c["id"] for c in saved["candidates"]]
        assert all(a["text"] == b["text"] for a, b in zip(limited, saved["candidates"]))
        assert full["prompt"] == saved["prompt"] and full["default"] == saved["default"]
        assert len(full["candidates"]) == saved["n_original"]
        assert pool.near(limited)["id"] == saved["near"]
        rows.append(full)
        total += len(full["candidates"])
        bounded += len(limited)
    payload = {
        "holdout_sha256": pin,
        "d2_sha256": h["d2_sha256"],
        "run_id": h["run_id"],
        "rows": rows,
    }
    put(OUT / "full-rows.json", payload)
    receipt = {
        "phase2_spec_sha256": sha(OUT / "phase2-spec.json"),
        "full_rows_sha256": sha(OUT / "full-rows.json"),
        "holdout_sha256": pin,
        "rows": len(rows),
        "full_legal_slots": total,
        "bounded_slots_reused": bounded,
        "new_j1_forward_slots_upper": total - bounded,
        "lineage_reverified": True,
    }
    put(OUT / "prepare-phase2.json", receipt)
    print(json.dumps(receipt, indent=2))


if __name__ == "__main__":
    main()
