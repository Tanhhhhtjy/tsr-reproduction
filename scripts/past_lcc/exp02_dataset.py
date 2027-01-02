"""English Exp02 controls. Only q_inputs.jsonl and d_inputs.jsonl go to inference."""
import argparse
from collections import defaultdict
from pathlib import Path

from .exp02_generate import D, Q, MODEL_PINS, VERSION, jobs_for
from .exp02_verify import FLAGS, RULE_VERSION
from .order_experiment import CASES
from .rewrite_prompts import R2, SAMPLING, fingerprint, sample_id
from .validate_data import WORK, fresh, lines, read, require, write, write_lines

# Same template/length assignment as Exp01. The two prices swap roles with shipping.
TEMPLATES = (
    ("An item costs {price} yuan. You buy {count} of them. {shipping} How much do you pay in total?",
     "Shipping costs an additional {} yuan.", "Shipping is free.",
     "The total is {} yuan.", "The total amount you need to pay is {} yuan."),
    ("You buy {count} items at {price} yuan each. {shipping} What is the total cost?",
     "Shipping costs {} yuan.", "Shipping costs 0 yuan.",
     "{} yuan", "You need to pay {} yuan in total for this order."),
    ("Each item costs {price} yuan. You buy {count} items. {shipping} What is the amount due in yuan?",
     "Shipping for the whole order costs {} yuan.", "Shipping is free.",
     "Total: {} yuan.", "The total amount for the order, including shipping, is {} yuan."),
    ("You purchase {count} items at a unit price of {price} yuan. {shipping} How much is due in total?",
     "There is an additional shipping charge of {} yuan.", "There is no shipping charge.",
     "The total price is {} yuan.", "The amount payable for this order is {} yuan."),
)
REFERENCE_SHA256 = "f236e67fb4b5e20b3a2c9ee2d4e7b09a108ea9ec1ddd03efd51e35ae991c6753"


def controls():
    q_rows, by_text, key = [], {}, []
    statuses = defaultdict(list)
    for i, (price, count, fee_a, a, fee_b, b) in enumerate(CASES):
        prompt, paid, free, short, long = TEMPLATES[i % 2 + (2 if i >= 8 else 0)]
        wording = (short, long)[i // 2 % 2]
        for variant, (fee, expected) in enumerate(((fee_a, a), (fee_b, b))):
            require(a != b and price * count + fee == expected, "订单金额与独立答案表不符")
            question = prompt.format(price=price, count=count, shipping=paid.format(fee) if fee else free)
            for value in (a, b):
                draft = wording.format(value)
                qid = sample_id(question, draft)
                did = fingerprint([draft])[:20]
                q_rows.append(dict(id=qid, question=question, draft=draft))
                by_text[draft] = dict(id=did, draft=draft)
                status = "correct" if value == expected else "incorrect"
                statuses[draft].append(status)
                key.append(dict(q_id=qid, d_id=did, case_id=i + 1, variant=variant,
                                original_status=status, original_value=value, correct_answer=expected))
    require(len(statuses) == 32 and all(sorted(s) == ["correct", "incorrect"] for s in statuses.values()),
            "每份去重草稿必须各有一个正例和负例场景")
    return (sorted(q_rows, key=lambda r: r["id"]), sorted(by_text.values(), key=lambda r: r["id"]), key)


def bundle():
    q, d, key = controls()
    jobs = jobs_for(q, d)
    require(fingerprint(key) == REFERENCE_SHA256, "Exp02 本地对照表已变化")
    manifest = dict(version=VERSION, rules=RULE_VERSION, review_flags=list(FLAGS),
                    system_sha256=fingerprint(R2), sampling=SAMPLING, model_pins=MODEL_PINS,
                    cases=16, questions=32, contexts=len(key),
                    requests={Q: len(q), D: len(d)}, q_sha256=fingerprint(q), d_sha256=fingerprint(d),
                    reference_sha256=REFERENCE_SHA256, jobs_sha256=fingerprint(jobs))
    return {"q_inputs.jsonl": q, "d_inputs.jsonl": d, "reference.jsonl": key}, manifest


def build(out):
    files, manifest = bundle()
    directory = fresh(out)
    for name, rows in files.items():
        write_lines(directory / name, rows)
    write(directory / "manifest.json", manifest)


def load_controls(data):
    files, manifest = bundle()
    require(read(data / "manifest.json") == manifest, "Exp02 清单与冻结版本不符")
    for name, rows in files.items():
        require(fingerprint(list(lines(data / name))) == fingerprint(rows), f"{name} 内容或顺序不符")
    return files["q_inputs.jsonl"], files["d_inputs.jsonl"], files["reference.jsonl"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=WORK / "rewrite_v2")
    args = parser.parse_args()
    build(args.out)
    print(f"Exp02 · 16 个案例，Q 64 条，D 32 条 · {args.out}")
