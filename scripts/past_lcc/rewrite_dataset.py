"""Build paired controls from the independent, hand-tabulated order totals."""
import argparse
from collections import Counter
from pathlib import Path

from .order_experiment import trials
from .order_verifier import verify_order
from .rewrite_prompts import fingerprint, sample_id
from .validate_data import WORK, fresh, lines, read, require, write, write_lines


def controls():
    inputs, key = [], []
    for t in trials():
        # Alternate short/long every two cases within each template. Same wording
        # for both amounts and both shipping variants. No swapped duplicates.
        if t.swapped or t.pair != ("AB" if t.case // 2 % 2 == 0 else "CD"):
            continue
        for draft, value in zip((t.left, t.right), t.amounts, strict=True):
            uid = sample_id(t.question, draft)
            status = "correct" if value == t.expected else "incorrect"
            evidence = verify_order(t.question, draft, draft)["left"]
            require(evidence["status"] == status and evidence["amount_yuan"] == value,
                    f"{uid} 原稿和独立答案表不一致")
            inputs.append(dict(id=uid, question=t.question, original_answer=draft))
            key.append(dict(id=uid, case_id=t.case + 1, variant=t.variant,
                            correct_answer=t.expected, original_value=value,
                            original_status=status, error_type="wrong_total" if value != t.expected else None))
    require(len({r["id"] for r in inputs}) == len(inputs) == 64, "应有 64 份不同原稿")
    require(Counter(r["original_status"] for r in key) == {"correct": 32, "incorrect": 32},
            "正误两组应各有 32 份")
    inputs.sort(key=lambda r: r["id"])
    return inputs, key


def metadata(inputs, key):
    return dict(version="order-rewrite-v1", cases=16, questions=32, drafts=len(inputs),
                inputs_sha256=fingerprint(inputs), reference_sha256=fingerprint(key))


def build(out):
    inputs, key = controls()
    directory = fresh(out)
    write_lines(directory / "inputs.jsonl", inputs)
    write_lines(directory / "reference.jsonl", key)
    write(directory / "manifest.json", metadata(inputs, key))


def load_controls(data):
    inputs, key = controls()
    require(read(data / "manifest.json") == metadata(inputs, key), "实验版本或清单不匹配")
    require(list(lines(data / "inputs.jsonl")) == inputs, "输入与冻结的 64 份原稿不匹配")
    require(list(lines(data / "reference.jsonl")) == key, "答案表不匹配")
    return inputs, {r["id"]: r for r in key}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=WORK / "rewrite_v1")
    args = parser.parse_args()
    build(args.out)
    print(f"已生成 16 个案例、32 个题面、64 份原稿，推理只用 {args.out / 'inputs.jsonl'}")
