"""Budget, execute, and summarize the two approved paired mechanism diagnostics."""
from concurrent.futures import as_completed, ThreadPoolExecutor
from datetime import datetime
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
LC = ROOT / "engineering/judge-lc-20261120"
STAGE1 = ROOT / "engineering/judge-stage1-20261119"
EVAL = OUT / "phase2-eval"
sys.path.insert(0, str(OUT))
sys.path.insert(0, str(STAGE1))
import blind
import j1
from analyze import interval, eq

MODEL = blind.FOUR
CAP = 5.0
blind.LIMITS = {MODEL: 16}
blind.TPM = {MODEL: 400000}
blind.HERE = LC


def now():
    return datetime.now().astimezone().isoformat()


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


blind.write_once = put


def payload(q, a, b):
    return dict(
        model=MODEL,
        messages=blind.messages(q, a, b),
        temperature=1,
        max_tokens=1,
        logprobs=True,
        top_logprobs=5,
    )


def key(p):
    return sha256(json.dumps(p, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def encoder():
    import tiktoken
    vocab_dir = LC / "resources/tiktoken"
    os.environ["TIKTOKEN_CACHE_DIR"] = str(vocab_dir)
    return tiktoken.get_encoding("o200k_base")


def inputs():
    prep = read(OUT / "prepare-phase2.json")
    assert prep["full_rows_sha256"] == sha(OUT / "full-rows.json")
    assert prep["phase2_spec_sha256"] == sha(OUT / "phase2-spec.json")
    full = read(OUT / "full-rows.json")
    holdout = read(LC / "holdout.json")
    limited_rows = {r["row"]: r for r in holdout["rows"]}
    output = []
    new_forwards = 0
    for row in full["rows"]:
        rid = row["row"]
        raw = read(OUT / "raw-j1" / f"{rid}.json")
        limited_score = read(LC / "j1" / f"{rid}.json")
        ids = [c["id"] for c in row["candidates"]]
        assert raw["pin"] == full["holdout_sha256"]
        assert [e["id"] for e in raw["entries"]] == ids
        assert all(blind.valid_readout(e) for e in raw["entries"])
        assert raw["j1"] == j1.select(raw["entries"])["id"]
        assert raw["limited_j1"] == limited_score["j1"]
        assert raw["raw_winner_outside_bounded"] == (raw["j1"] != raw["limited_j1"])
        new_forwards += raw["new_forwards"]
        texts = {c["id"]: c["text"] for c in row["candidates"]}
        raw_id = raw["j1"]
        lc_id = raw["limited_j1"]
        near_id = limited_rows[rid]["near"]
        default_id = row["default"]
        specs = {
            "near_vs_default": (near_id, default_id),
            "raw_vs_j1lc": (raw_id, lc_id),
            "raw_vs_default": (raw_id, default_id),
        }
        output.append({
            "row": rid,
            "prompt": row["prompt"],
            "texts": texts,
            "specs": specs,
            "raw_id": raw_id,
            "lc_id": lc_id,
            "near_id": near_id,
            "default_id": default_id,
            "divergent": raw_id != lc_id,
        })
    assert len(output) == 300 and new_forwards == prep["new_j1_forward_slots_upper"]
    return output


def budget(rows):
    enc = encoder()
    db = sqlite3.connect(f"file:{LC / 'annotations.sqlite'}?mode=ro", uri=True)
    unique_missing = {}
    details = {}
    for label in ("near_vs_default", "raw_vs_j1lc", "raw_vs_default"):
        stat = {
            "pairs": 0,
            "same_text_pairs": 0,
            "fully_cached_pairs": 0,
            "partially_cached_pairs": 0,
            "uncached_pairs": 0,
            "missing_directions_before_global_dedup": 0,
            "missing_row_ids": [],
        }
        for row in rows:
            a_id, b_id = row["specs"][label]
            a, b = row["texts"][a_id], row["texts"][b_id]
            stat["pairs"] += 1
            if a.strip() == b.strip():
                stat["same_text_pairs"] += 1
                continue
            missing = 0
            for left, right in ((a, b), (b, a)):
                p = payload(row["prompt"], left, right)
                k = key(p)
                hit = db.execute("SELECT status FROM req WHERE key=?", (k,)).fetchone()
                if hit and hit[0] == "done":
                    continue
                counted = sum(len(enc.encode_ordinary(m["content"])) for m in p["messages"])
                padded = math.ceil(1.05 * counted) + 64
                unique_missing[k] = padded
                missing += 1
            stat["missing_directions_before_global_dedup"] += missing
            if missing == 0:
                stat["fully_cached_pairs"] += 1
            elif missing == 1:
                stat["partially_cached_pairs"] += 1
                stat["missing_row_ids"].append(row["row"])
            else:
                stat["uncached_pairs"] += 1
                stat["missing_row_ids"].append(row["row"])
        details[label] = stat
    db.close()
    tokens = sum(unique_missing.values())
    estimate = blind.cost(MODEL, tokens, len(unique_missing))
    return {
        "phase2_spec_sha256": sha(OUT / "phase2-spec.json"),
        "model": MODEL,
        "new_spend_stop_usd": CAP,
        "unique_missing_directions": len(unique_missing),
        "conservative_input_tokens": tokens,
        "estimated_new_usd": estimate,
        "rate_input_usd_million": 2.5,
        "rate_output_usd_million": 10,
        "token_allowance": "ceil(1.05 * actual message content tokens) + 64 per direction; one output token",
        "by_comparison": details,
        "within_stop": estimate <= CAP,
    }


class Official4o(blind.Judge):
    def __init__(self, initial_spent):
        import httpx
        from openai import OpenAI
        envfile = Path.home() / ".cache/tsr-seeta/judge_openai.env"
        if envfile.stat().st_mode & 0o777 != 0o600:
            raise RuntimeError("official channel file permissions")
        cfg = {}
        for line in envfile.read_text().splitlines():
            k, sep, v = line.strip().removeprefix("export ").partition("=")
            if sep and k in ("JUDGE_API_KEY", "JUDGE_BASE_URL", "OPENAI_ORG_ID", "OPENAI_PROJECT_ID", "STAGE1_OFFICIAL_PROXY"):
                cfg[k] = v.strip().strip('"').strip("'")
        url = "https://api.openai.com/v1"
        proxy = "socks5h://127.0.0.1:28080"
        if not cfg.get("JUDGE_API_KEY") or cfg.get("JUDGE_BASE_URL", url).rstrip("/") != url:
            raise ValueError("official credentials or route invalid")
        if cfg.get("STAGE1_OFFICIAL_PROXY", proxy) not in (proxy, proxy.replace("socks5h", "socks5")):
            raise ValueError("official proxy invalid")
        self.client = OpenAI(
            api_key=cfg["JUDGE_API_KEY"],
            base_url=url,
            http_client=httpx.Client(proxy=proxy, trust_env=False, timeout=120),
            max_retries=0,
            organization=cfg.get("OPENAI_ORG_ID"),
            project=cfg.get("OPENAI_PROJECT_ID"),
        )
        actual = self.client.models.retrieve(MODEL).id
        if actual != MODEL:
            raise RuntimeError("official model route unavailable")
        put(EVAL / "logs/route" / f"{time.time_ns()}.json", {"time": now(), "snapshot": actual, "proxy": proxy})
        self.open_ledger(EVAL)
        total_cap = initial_spent + CAP
        trigger = f"""CREATE TRIGGER IF NOT EXISTS phase2_cap BEFORE INSERT ON attempts
        WHEN (SELECT coalesce(sum(usd),0) FROM req) +
             (SELECT coalesce(sum(unknown_usd_bound),0) FROM attempts) + NEW.unknown_usd_bound > {total_cap:.12f}
        BEGIN SELECT RAISE(ABORT, 'STOP: phase2 new-spend $5 envelope'); END"""
        with self.db:
            self.db.execute(trigger)


def copy_ledger():
    EVAL.mkdir(exist_ok=True)
    dest = EVAL / "annotations.sqlite"
    if not dest.exists():
        src = sqlite3.connect(f"file:{LC / 'annotations.sqlite'}?mode=ro", uri=True)
        target = sqlite3.connect(dest)
        with target:
            src.backup(target)
        target.close()
        src.close()
    db = sqlite3.connect(dest)
    assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    if not (EVAL / "initial.json").exists():
        spent = db.execute("SELECT coalesce(sum(usd),0) FROM req WHERE status='done'").fetchone()[0]
        keys = [r[0] for r in db.execute("SELECT key FROM req WHERE status='done'")]
        put(EVAL / "initial.json", {"time": now(), "spent_usd": spent, "done_keys": keys})
    initial = read(EVAL / "initial.json")
    db.close()
    return initial


def official(rows, current_budget):
    saved = read(OUT / "phase2-budget.json")
    assert saved == current_budget
    if not current_budget["within_stop"]:
        raise SystemExit("STOP: projected new spend exceeds $5")
    initial = copy_ledger()
    judge = Official4o(initial["spent_usd"])

    def work(row):
        target = EVAL / "comparisons" / f"{row['row']}.json"
        if target.exists():
            return read(target)
        values = {}
        for label, (a_id, b_id) in row["specs"].items():
            values[label] = judge.net(MODEL, row["prompt"], row["texts"][a_id], row["texts"][b_id])
        result = {"row": row["row"], "net": values}
        put(target, result)
        return result

    with ThreadPoolExecutor(16) as pool:
        jobs = [pool.submit(work, row) for row in rows]
        try:
            for job in as_completed(jobs):
                job.result()
        except BaseException:
            judge.stop.set()
            for job in jobs:
                job.cancel()
            raise
    unknown = judge.db.execute("SELECT coalesce(sum(unknown_usd_bound),0) FROM attempts").fetchone()[0]
    assert unknown == 0
    old_keys = set(initial["done_keys"])
    new = []
    for k, body, usd in judge.db.execute("SELECT key,body,usd FROM req WHERE status='done'"):
        if k not in old_keys:
            new.append((k, json.loads(body), usd))
    billed = {
        "new_valid_receipts": len(new),
        "new_input_tokens": sum(b["input"] for _, b, _ in new),
        "new_cached_input_tokens": sum(b["cached_input"] for _, b, _ in new),
        "new_output_tokens": sum(b["output"] for _, b, _ in new),
        "new_usage_usd": sum(usd for _, _, usd in new),
        "new_request_ids": [b["request_id"] for _, b, _ in new],
        "unknown_usd": unknown,
    }
    judge.db.close()
    return billed


def summarize(rows, billed):
    per_row = {r["row"]: read(EVAL / "comparisons" / f"{r['row']}.json")["net"] for r in rows}
    result = {
        "phase2_spec_sha256": sha(OUT / "phase2-spec.json"),
        "status": "exploratory_only_not_confirmatory",
        "rows": len(rows),
        "raw_selection": {
            "divergent_from_j1lc": sum(r["divergent"] for r in rows),
            "same_as_j1lc": sum(not r["divergent"] for r in rows),
            "raw_from_mf1": sum(r["raw_id"].startswith("Mf1/") for r in rows),
            "raw_from_m1": sum(r["raw_id"].startswith("M1/") for r in rows),
        },
        "comparisons": {},
        "billed": billed,
    }
    for label in ("near_vs_default", "raw_vs_j1lc", "raw_vs_default"):
        nets, lengths, equals = [], [], []
        for row in rows:
            a_id, b_id = row["specs"][label]
            a_len, b_len = len(row["texts"][a_id]), len(row["texts"][b_id])
            w = per_row[row["row"]][label]
            nets.append(w)
            lengths.append(a_len - b_len)
            equals.append(w if eq(a_len, b_len) else None)
        result["comparisons"][label] = {
            "net": interval(nets),
            "length_difference": interval(lengths),
            "equal_length_net": interval(equals),
        }
    return result


def main(mode):
    rows = inputs()
    current_budget = budget(rows)
    if mode == "budget":
        put(OUT / "phase2-budget.json", current_budget)
        print(json.dumps(current_budget, ensure_ascii=False, indent=2))
        return
    if mode != "official":
        raise ValueError("mode must be budget or official")
    billed = official(rows, current_budget)
    result = summarize(rows, billed)
    put(OUT / "phase2-results.json", result)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main(sys.argv[1])
