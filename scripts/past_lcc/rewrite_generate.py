"""Offline order rewrite runner. Never open the reference or import ML libraries in simulation."""
import argparse
import hashlib
from pathlib import Path
import re

from .rewrite_prompts import SAMPLING, SYSTEM, fingerprint, messages
from .validate_data import ROOT, fresh, lines, require, write, write_lines

# Pins the *unlabelled* controls only. No reference file or generator needed on the GPU host.
INPUTS_SHA256 = "97fffc21b32c5b398224cc7be1e0f5982b21a7ff89046fa4e26b3ecb99dac77b"
TEMPLATE_PATH = ROOT / "settings/sft/config/config.yaml"


def requests(inputs):
    require(fingerprint(inputs) == INPUTS_SHA256, "须使用 v1 原始的无标签 inputs.jsonl")
    return [(arm, row["id"], messages(arm, row["question"], row["original_answer"]))
            for arm in SYSTEM for row in inputs]


def simulate(inputs, jobs):
    """Cycle predetermined behaviours, never use the key. No model comparison is implied."""
    by_question = {}
    for row in inputs:
        by_question.setdefault(row["question"], []).append(row["original_answer"])
    drafts = {row["id"]: row for row in inputs}
    index = {q: i for i, q in enumerate(sorted(by_question))}
    for arm, uid, _ in jobs:
        row = drafts[uid]
        draft, q = row["original_answer"], row["question"]
        other = next(a for a in by_question[q] if a != draft)
        value = re.search(r"[0-9]+", draft).group()
        # Balanced across arms, with different assignments for the paired comparison.
        examples = (
            (draft, "eos"), (draft.rstrip("。") + "！", "eos"),
            (f"应付金额为{value}元。", "eos"), (other, "eos"),
            (f"共计{int(value) + 1000}元。", "eos"), (f"约{value}元。", "eos"),
            (draft, "length"), (f"该订单的总金额为{value}元。", "eos"),
        )
        yield examples[(index[q] + (1 if arm == "R2" else 0)) % len(examples)]


def render(tokenizer, template, msgs):
    prompt = tokenizer.apply_chat_template(msgs, chat_template=template, tokenize=False,
                                           add_generation_prompt=True)
    ids = tokenizer(prompt)["input_ids"]
    require(prompt.endswith("<|assistant|>\n") and ids and ids[0] == tokenizer.bos_token_id
            and ids.count(tokenizer.bos_token_id) == 1 and tokenizer.eos_token_id == 128001,
            "M1 模板、BOS 或 EOS 不匹配")
    return prompt


def completion(output):
    require(len(output.outputs) == 1, "每条请求须返回一个结果")
    choice = output.outputs[0]
    if choice.finish_reason == "length":
        return choice.text, "length"
    if choice.stop_reason in SAMPLING["stop"]:
        return choice.text, "role_stop"
    require(choice.finish_reason == "stop" and choice.stop_reason in (None, 128001),
            "未识别的推理结束原因")
    return choice.text, "eos"


def run_m1(model, jobs):
    """Explicit GPU path. Use local checkpoint files and the project's SFT chat template."""
    import torch
    require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(), "需要兼容 BF16 的 GPU")
    import yaml
    import transformers
    import vllm

    template = yaml.safe_load(TEMPLATE_PATH.read_text(encoding="utf-8"))["chat_template"]
    tokenizer = transformers.AutoTokenizer.from_pretrained(str(model), local_files_only=True)
    prompts = [render(tokenizer, template, msgs) for _, _, msgs in jobs]
    engine = vllm.LLM(model=str(model), tokenizer=str(model), dtype="bfloat16",
                      seed=SAMPLING["seed"], max_model_len=2048, max_num_seqs=8,
                      gpu_memory_utilization=0.85, tensor_parallel_size=1)
    outputs = engine.generate(prompts, vllm.SamplingParams(**SAMPLING))
    require([o.prompt for o in outputs] == prompts, "推理结果数量或顺序不匹配")
    info = dict(checkpoint=model.name, template_sha256=fingerprint(template),
                config_sha256=hashlib.sha256((model / "config.json").read_bytes()).hexdigest(),
                tokenizer_sha256=hashlib.sha256((model / "tokenizer.json").read_bytes()).hexdigest(),
                torch=torch.__version__, transformers=transformers.__version__, vllm=vllm.__version__)
    return [completion(o) for o in outputs], info


def generate(inputs_file, out, mode, model=None):
    require(mode in ("simulation", "m1"), "必须明确选择模拟或 M1")
    if mode == "m1":
        require(model is not None and (model / "config.json").is_file()
                and (model / "tokenizer.json").is_file() and any(model.glob("*.safetensors")),
                "需要本地 M1 模型目录，禁止自动下载")
    else:
        require(model is None, "模拟模式不接受模型路径")
    inputs = list(lines(inputs_file))
    jobs = requests(inputs)
    directory = fresh(out)
    if mode == "simulation":
        results, info = simulate(inputs, jobs), {}
    else:
        results, info = run_m1(model.resolve(), jobs)
    groups = {arm: [] for arm in SYSTEM}
    for (arm, uid, msgs), (text, finish) in zip(jobs, results, strict=True):
        groups[arm].append(dict(id=uid, arm=arm, mode=mode, messages_sha256=fingerprint(msgs),
                                output=text, finish=finish))
    for arm, rows in groups.items():
        write_lines(directory / f"{arm.lower()}_outputs.jsonl", rows)
    write(directory / "run.json", dict(
        mode=mode, inputs_sha256=fingerprint(inputs), sampling=SAMPLING, model=info,
        requests=len(jobs), outputs_sha256={a: fingerprint(rows) for a, rows in groups.items()}))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--simulate", dest="mode", action="store_const", const="simulation")
    modes.add_argument("--run-m1", dest="mode", action="store_const", const="m1")
    parser.add_argument("--model", type=Path, help="Local M1 checkpoint for --run-m1 only")
    args = parser.parse_args()
    generate(args.inputs, args.out, args.mode, args.model)
    print(f"{args.mode} · R1/R2 各 64 条 · {args.out}")


if __name__ == "__main__":
    main()
