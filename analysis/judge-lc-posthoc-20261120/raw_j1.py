"""Compute only the missing full-pool J1 readouts; reuse every bounded-pool score."""
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import tempfile

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
LC = ROOT / "engineering/judge-lc-20261120"
STAGE1 = ROOT / "engineering/judge-stage1-20261119"
sys.path.insert(0, str(STAGE1))
import j1
import torch
import transformers


def read(path):
    return json.loads(Path(path).read_bytes())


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


def main(rank, size):
    prep = read(OUT / "prepare-phase2.json")
    full = read(OUT / "full-rows.json")
    assert prep["full_rows_sha256"] == sha(OUT / "full-rows.json")
    assert full["holdout_sha256"] == prep["holdout_sha256"]
    model_path = STAGE1 / "rebuild/run/models/M1"
    manifest_path = model_path / ".done.json"
    holdout = read(LC / "holdout.json")
    assert sha(manifest_path) == holdout["m1_manifest"]
    weights = j1.checkpoint(model_path)
    manifest = read(manifest_path)
    assert all(manifest["files"][k] == v for k, v in weights.items())
    provenance = {
        "holdout_sha256": full["holdout_sha256"],
        "full_rows_sha256": prep["full_rows_sha256"],
        "phase2_spec_sha256": prep["phase2_spec_sha256"],
        "run_id": full["run_id"],
        "weights": weights,
        "torch": torch.__version__,
        "transformers": transformers.__version__,
        "j1_source": sha(STAGE1 / "j1.py"),
        "readout_source": sha(Path(__file__)),
    }
    put(OUT / "raw-j1/provenance.json", provenance)
    if torch.cuda.device_count() != 1:
        raise RuntimeError("Exactly one visible GPU is required")
    tok = transformers.AutoTokenizer.from_pretrained(model_path, local_files_only=True, trust_remote_code=False)
    torch.manual_seed(42)
    torch.use_deterministic_algorithms(True)
    model = transformers.AutoModelForCausalLM.from_pretrained(
        model_path,
        local_files_only=True,
        torch_dtype=torch.bfloat16,
        attn_implementation="eager",
        trust_remote_code=False,
    ).eval().to("cuda:0")
    repeated = False
    for row in full["rows"][rank::size]:
        rid = row["row"]
        target = OUT / "raw-j1" / f"{rid}.json"
        ids = [c["id"] for c in row["candidates"]]
        if target.exists():
            saved = read(target)
            assert saved["pin"] == full["holdout_sha256"]
            assert [e["id"] for e in saved["entries"]] == ids
            assert saved["j1"] == j1.select(saved["entries"])["id"]
            continue
        limited_score = read(LC / "j1" / f"{rid}.json")
        cached = {e["id"]: e for e in limited_score["entries"]}
        entries = []
        new_forwards = 0
        for candidate in row["candidates"]:
            cid = candidate["id"]
            text = j1.prompt_text(tok, row["prompt"], candidate["text"])
            prompt_hash = sha256(text.encode()).hexdigest()
            if cid in cached:
                record = dict(cached[cid])
                assert record["prompt_sha256"] == prompt_hash
            else:
                input_ids, digits = j1.input_ids(tok, text)
                with torch.inference_mode():
                    tokens = torch.tensor([input_ids], device="cuda:0")
                    def forward():
                        return j1.read_logits(model(input_ids=tokens, use_cache=False).logits[0, -1], digits)
                    result = forward()
                    if not repeated:
                        assert forward() == result
                        repeated = True
                assert digits == [16, 17, 18, 19, 20]
                assert abs(sum(result["prob"]) - 1) < 1e-9
                record = {
                    "id": cid,
                    "digit_ids": digits,
                    "n_tokens": len(input_ids),
                    "prompt_sha256": prompt_hash,
                    **result,
                }
                new_forwards += 1
            entries.append(record)
        limited_ids = set(cached)
        result = {
            "row": rid,
            "pin": full["holdout_sha256"],
            "entries": entries,
            "j1": j1.select(entries)["id"],
            "limited_j1": limited_score["j1"],
            "default": row["default"],
            "raw_winner_outside_bounded": j1.select(entries)["id"] not in limited_ids,
            "new_forwards": new_forwards,
        }
        assert result["raw_winner_outside_bounded"] == (result["j1"] != result["limited_j1"])
        put(target, result)
        print(
            "row", rid,
            "slots", len(entries),
            "new", new_forwards,
            "raw", result["j1"],
            "limited", result["limited_j1"],
            "divergent", result["raw_winner_outside_bounded"],
            flush=True,
        )


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
