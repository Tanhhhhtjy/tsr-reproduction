"""Exp02 runner. No answer key or case definitions are used on the inference path."""
import argparse
from pathlib import Path
import re

from .rewrite_generate import TEMPLATE_PATH, run_m1
from .rewrite_prompts import R2, SAMPLING, fingerprint, messages
from .validate_data import TOKENIZER_PIN, file_hash, fresh, lines, read, require, write, write_lines

Q, D = "R2-Q", "R2-D"
VERSION = "order-rewrite-en-v2"
JOBS_SHA256 = "5c2b9738689953f94b9f6867e0e050016a0d653d56b8fa5a6128c70f45a34079"
SAMPLING_SHA256 = "9626f32f72f12194ed70219d58c0d0f82ff5bf9045e37ac3a0f78942d279b1e2"
MODEL_PINS = {
    "template_sha256": "a267b1768ae5f6ab95e119e0380f1f4b1cf25dda911dd3e858c64073e0513a1d",
    "config_sha256": "557bc957148ee6f1f2b51ddc9458e7aef8938906a058b47edf4011b6a6aeba4e",
    "tokenizer_sha256": TOKENIZER_PIN,
}


def make_jobs(q, d):
    require(len(q) == 64 and len(d) == 32, "Exp02 需要 64 条 Q 和 32 条 D")
    jobs = []
    for row in q:
        require(set(row) == {"id", "question", "draft"}, "Q 仅接受编号、题目、草稿")
        jobs.append((Q, row["id"], messages("R2", row["question"], row["draft"])))
    for row in d:
        require(set(row) == {"id", "draft"}, "D 只接受编号和草稿")
        # No question field, no placeholder, no retrieval of the paired Q message.
        jobs.append((D, row["id"], [
            {"role": "system", "content": R2},
            {"role": "user", "content": f"<draft_response>\n{row['draft']}\n</draft_response>"},
        ]))
    return jobs


def jobs_for(q, d):
    jobs = make_jobs(q, d)
    require(fingerprint(jobs) == JOBS_SHA256 and fingerprint(SAMPLING) == SAMPLING_SHA256,
            "Exp02 请求、顺序、提示词或采样设置与冻结版本不符")
    return jobs


def simulate(q, d):
    """Exercise the parser, including deliberately invalid completions. No key or models."""
    alternatives = {}
    for row in q:
        alternatives.setdefault(row["question"], []).append(row["draft"])
    for arm, rows in ((Q, q), (D, d)):
        for i, row in enumerate(rows):
            draft = row["draft"]
            n = int(re.search(r"[0-9]+", draft).group())
            other = (next(x for x in alternatives[row["question"]] if x != draft)
                     if arm == Q else f"The total is {n + 1000} yuan.")
            yield (
                (f"Your bill comes to {n} yuan.", "eos"),
                (draft, "eos"),
                (draft.rstrip(".") + "!", "eos"),
                (other, "eos"),
                (f"The total is {n} yuan because shipping is free.", "eos"),
                (f"The total is {n + 1} yuan. The total is {n} yuan.", "eos"),
                (f"Your bill is {n} yuan.", "length"),
                (f"You owe {n} yuan in total.", "eos"),
            )[i % 8]


def check_model(model):
    require(model is not None and (model / "config.json").is_file()
            and (model / "tokenizer.json").is_file() and any(model.glob("*.safetensors")),
            "需要经核验的本地 M1 权重目录，禁止自动下载")
    import yaml
    template = yaml.safe_load(TEMPLATE_PATH.read_text(encoding="utf-8"))["chat_template"]
    require(file_hash(model / "config.json") == MODEL_PINS["config_sha256"]
            and file_hash(model / "tokenizer.json") == MODEL_PINS["tokenizer_sha256"]
            and fingerprint(template) == MODEL_PINS["template_sha256"], "M1 配置、分词器或模板不匹配")


def run_meta(mode, info, rows):
    require(mode in ("simulation", "m1"), "必须显式选择运行模式")
    if mode == "simulation":
        require(info == {}, "模拟结果不能附带模型信息")
    else:
        require(isinstance(info, dict) and all(info.get(k) == v for k, v in MODEL_PINS.items())
                and all(info.get(k) for k in ("checkpoint", "torch", "transformers", "vllm")),
                "M1 配置或运行环境记录不匹配")
    return dict(version=VERSION, mode=mode, model=info, sampling=SAMPLING, requests={Q: 64, D: 32},
                jobs_sha256=JOBS_SHA256, outputs_sha256=fingerprint(rows))


def generate(q_path, d_path, out, mode, model=None):
    q, d = list(lines(q_path)), list(lines(d_path))
    jobs = jobs_for(q, d)
    require(mode in ("simulation", "m1"), "必须显式选择运行模式")
    if mode == "m1":
        check_model(model)
    else:
        require(model is None, "模拟模式不接受模型目录")
    directory = fresh(out)
    results, info = run_m1(model.resolve(), jobs) if mode == "m1" else (simulate(q, d), {})
    rows = [dict(id=uid, arm=arm, messages_sha256=fingerprint(msgs), mode=mode, output=text, finish=finish)
            for (arm, uid, msgs), (text, finish) in zip(jobs, results, strict=True)]
    meta = run_meta(mode, info, rows)
    write_lines(directory / "outputs.jsonl", rows)
    write(directory / "run.json", meta)


def verified_outputs(q, d, directory, mode):
    meta = read(directory / "run.json")
    rows = list(lines(directory / "outputs.jsonl"))
    require(meta.get("mode") == mode and meta == run_meta(mode, meta.get("model"), rows),
            "来源、请求、配置或输出摘要不匹配")
    indexed = {}
    for (arm, uid, msgs), row in zip(jobs_for(q, d), rows, strict=True):
        require((row.get("arm"), row.get("id"), row.get("mode")) == (arm, uid, mode)
                and row.get("messages_sha256") == fingerprint(msgs)
                and isinstance(row.get("output"), str)
                and row.get("finish") in ("eos", "role_stop", "length"), "请求顺序、消息或输出字段错误")
        indexed[arm, uid] = row
    return indexed, meta


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--q-inputs", type=Path, required=True)
    parser.add_argument("--d-inputs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--model", type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--simulate", dest="mode", action="store_const", const="simulation")
    modes.add_argument("--run-m1", dest="mode", action="store_const", const="m1")
    args = parser.parse_args()
    generate(args.q_inputs, args.d_inputs, args.out, args.mode, args.model)
    print(f"{args.mode} · R2-Q × 64 + R2-D × 32 · {args.out}")
