"""Two separate actions: draw anonymous hashes, then release only cleared cases locally."""
from collections import Counter, defaultdict
import random
import re
import secrets

from .validate_data import digest, file_hash, lines, read, require, write, write_lines


def ids(obj, key):
    values = obj.get(key)
    require(isinstance(values, list) and all(isinstance(v, str) and re.fullmatch("[0-9a-f]{64}", v)
                                            for v in values), f"无效的 {key} 清单")
    require(len(set(values)) == len(values), f"重复的 {key}")
    return set(values)


def case(entry):
    answers = {k: v["id"] for k, v in entry["answers"].items()}
    code = digest("|".join([entry["prompt_id"], *(answers[k] for k in sorted(answers))]))
    return dict(case_id=code, row_id=entry["row_id"], prompt_id=entry["prompt_id"],
                group=entry["group"], answers=answers)


def sample(analysis, eligibility, sizes, seed, single_b):
    report = read(analysis / "report.json")
    require(file_hash(analysis / "rows.jsonl") == report["rows_sha256"], "分析表已经变化")
    frame = read(eligibility)
    eligible, excluded = ids(frame, "eligible_prompt_ids"), ids(frame, "excluded_ids")
    entries = list(lines(analysis / "rows.jsonl"))
    frequency = Counter(r["prompt_id"] for r in entries)
    buckets = defaultdict(list)
    for r in entries:
        q = r["prompt_id"]
        if r["group"] == "D" or frequency[q] != 1 or q not in eligible:
            continue
        row = case(r)
        if not excluded.intersection([q, *row["answers"].values()]):
            buckets[r["group"]].append(row)
    chosen, available = [], {}
    for g in "ABC":
        n = sizes[g]
        pool = buckets[g]
        available[g] = len(pool)
        require(0 <= n <= len(pool), f"{g} 类可抽 {len(pool)} 条，申请 {n} 条")
        chosen.extend(random.Random(f"{seed}/{g}").sample(pool, n))
    require(chosen, "未选择任何样本")
    return dict(archive=report["archive"], sizes=sizes, available=available,
                seed=seed, single_b=single_b, eligibility_sha256=file_hash(eligibility),
                cases=chosen)


def prepare(records, draw, clearance, out):
    permission = read(clearance)
    approved = ids(permission, "cleared_case_ids")
    require(approved <= {v["case_id"] for v in draw["cases"]}, "准入清单含本轮之外的题")
    rng = secrets.SystemRandom()
    packets, key, removed = defaultdict(list), {}, []
    seen = set()
    for item in draw["cases"]:
        r, prompt, texts = records[item["row_id"]]
        require(case(r) == item and item["prompt_id"] not in seen, "题目重复或与原档不符")
        seen.add(item["prompt_id"])
        if item["case_id"] not in approved:
            removed.append(item["case_id"])
            continue
        roles = [k for k in texts if k != "H"]
        tasks = [("pair", k) for k in roles]
        if item["group"] != "B" or draw["single_b"]:
            tasks.extend(("single", k) for k in texts)
        # Ten isolated reader slots at most. A reader sees this prompt once.
        readers = rng.sample(range(1, 11), 2 * len(tasks))
        for kind, role in tasks:
            order = ["H", role] if kind == "pair" else [role]
            rng.shuffle(order)
            for side in (0, 1):
                shown = order[::-1] if side else order
                ballot = secrets.token_hex(16)
                reader = f"reader_{readers.pop():02d}"
                packets[reader].append(dict(id=ballot, kind=kind, prompt=prompt,
                                            answers=[texts[s] for s in shown]))
                key[ballot] = dict(case_id=item["case_id"], kind=kind, role=role,
                                   order=shown, reader=reader)
    private = out / "private"
    private.mkdir()
    write(private / "key.json", dict(draw=draw, removed=removed, key=key,
                                     clearance_sha256=file_hash(clearance)))
    folder = out / "packets"
    folder.mkdir()
    for reader, packet in packets.items():
        rng.shuffle(packet)
        write_lines(folder / (reader + ".jsonl"), packet)
    return {"sampled": len(draw["cases"]), "withdrawn": len(removed), "ballots": len(key)}
