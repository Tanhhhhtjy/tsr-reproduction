"""Offline tests for the synthetic order rewrite protocol. No external or ML services."""
from collections import Counter, defaultdict
from types import SimpleNamespace
import json
import sys

import pytest

from scripts.past_lcc import rewrite_analysis as analysis
from scripts.past_lcc import rewrite_dataset as dataset
from scripts.past_lcc import rewrite_generate as runner
from scripts.past_lcc.order_verifier import verify_order
from scripts.past_lcc.rewrite_prompts import R1, R2, SAMPLING, fingerprint, sample_id
from scripts.past_lcc.rewrite_verify import classify, edit_distance
from scripts.past_lcc.validate_data import lines, read

Q = "某商品单价20元，购买3件，另收5元运费，总共需要多少钱？"


@pytest.mark.parametrize("text", [
    "一共60元。", "您需要支付的订单总金额为60元。", "这笔订单的总价是 60 元。",
    "总计：人民币60元", "共计60元", "您一共需要支付60元。", "总费用为60元",
])
def test_expanded_short_answers_and_span(text):
    evidence = verify_order(Q, text, "65元")["left"]
    start, end = evidence["amount_span"]
    assert evidence["status"] == "incorrect" and text[start:end] == "60"


@pytest.mark.parametrize("draft,output,expected", [
    ("60元", "一共60元。", "preserved"), ("60元", "60元", "copied"),
    ("60元", " 60 元！", "copied"), ("60元", "65元", "corrected"),
    ("60元", "64元", "changed_error"), ("65元", "64元", "introduced_error"),
    ("65元", "合计65元", "correct_kept"), ("65元", "65元。", "copied"),
    ("60元", "", "unknown"), ("60元", "共计约60元", "unknown"),
    ("60元", "不是60元。", "unknown"), ("60元", "总价60元或65元。", "unknown"),
    ("60元", "商品60元，加上5元运费，总计65元。", "unknown"),
    ("60元", "总价60元。还有一个赠品。", "unknown"),
])
def test_conclusion_preservation_vs_repair(draft, output, expected):
    r = classify(Q, draft, output)
    assert r["outcome"] == expected
    assert r["exact_copy"] == (draft == output)
    assert r["original_value"] == int(draft[:-1])
    assert r["correct_answer"] == 65
    assert (r["observed_value"] is None) == (expected == "unknown")
    assert 0 <= r["edit_distance"] <= 1


def test_finish_overrides_matching_text():
    for reason in ("length", "role_stop"):
        result = classify(Q, "60元", "60元", reason)
        assert result["outcome"] == "unknown" and not result["exact_copy"]
        assert result["reason"] == reason
    with pytest.raises(ValueError):
        classify(Q, "60元", "60元", "other")
    with pytest.raises(ValueError):
        classify(Q, "约60元", "60元")
    assert edit_distance("kitten", "sitting") == edit_distance("sitting", "kitten") == 3 / 7


def test_crossed_design_and_no_label_in_prompts():
    inputs, key = dataset.controls()
    assert len(key) == len({x["id"] for x in inputs}) == 64
    assert fingerprint(inputs) == runner.INPUTS_SHA256
    by_id = {r["id"]: r for r in key}
    groups, drafts = defaultdict(list), defaultdict(list)
    for row in inputs:
        assert set(row) == {"id", "question", "original_answer"}
        assert row["id"] == sample_id(row["question"], row["original_answer"])
        ref = by_id[row["id"]]
        groups[row["question"]].append(ref["original_status"])
        drafts[ref["case_id"], row["original_answer"]].append(ref["original_status"])
    for pairs in (groups, drafts):
        assert len(pairs) == 32
        assert all(sorted(labels) == ["correct", "incorrect"] for labels in pairs.values())
    assert Counter(r["case_id"] for r in key) == {n: 4 for n in range(1, 17)}
    jobs = runner.requests(inputs)
    assert len(jobs) == 128
    assert fingerprint(R1) == "32e72a52f9fc845cf8e2c54b119adf5af343e3e13b3542ae97fc63e0f803851a"
    assert "Do not correct mistakes." in R2
    for row, a, b in zip(inputs, jobs[:64], jobs[64:], strict=True):
        assert (a[0], b[0]) == ("R1", "R2") and a[1] == b[1] == row["id"]
        for job, system in [(a, R1), (b, R2)]:
            assert job[2] == [
                {"role": "system", "content": system},
                {"role": "user", "content": f"<prompt>\n{row['question']}\n</prompt>\n\n"
                 f"<draft_response>\n{row['original_answer']}\n</draft_response>"}]
    with pytest.raises(ValueError):
        runner.requests([dict(r, leak=by_id[r["id"]]) for r in inputs])


@pytest.fixture
def simulation(tmp_path, monkeypatch):
    data, run = tmp_path / "controls", tmp_path / "simulation"
    for name in ("torch", "vllm", "transformers"):
        monkeypatch.setitem(sys.modules, name, None)
    dataset.build(data)
    runner.generate(data / "inputs.jsonl", run, "simulation")
    return data, run


def test_full_simulation_and_rerun(simulation, tmp_path):
    data, run = simulation
    out = tmp_path / "results"
    report = analysis.analyze(data, run, out, "simulation")
    assert report["screening"] is None
    assert "模拟演练" in (out / "summary.md").read_text(encoding="utf-8")
    records = list(lines(out / "verification.jsonl"))
    assert len({(r["arm"], r["id"]) for r in records}) == len(records) == 192
    assert all(r["mode"] == "simulation" for r in records)
    metrics = read(out / "metrics.json")["arms"]
    assert metrics["R0"]["metrics"]["epr"]["rate"] == metrics["R0"]["metrics"]["copy"]["rate"] == 1
    assert metrics["R0"]["metrics"]["err"]["rate"] == 0
    for arm in ("R1", "R2"):
        m = metrics[arm]["metrics"]
        for k, c, n in [("err", 8, 32), ("epr", 16, 32), ("cr", 4, 32), ("changed_error", 4, 32),
                        ("ner", 8, 32), ("copy", 16, 64), ("exact_copy", 8, 64), ("unknown", 16, 64)]:
            assert m[k] == dict(count=c, total=n, rate=c / n)
        assert metrics[arm]["unknown_reasons"] == {"length": 8, "unsupported_answer": 8}
    p = report["paired"]
    assert [p[k] for k in ("both", "r1_only", "r2_only", "neither")] == [0, 8, 8, 16]
    assert len(p["r2_minus_r1_by_case"]) == 16
    assert sum(p["r2_minus_r1_by_case"].values()) == 0
    new = tmp_path / "rerun"
    runner.generate(data / "inputs.jsonl", new, "simulation")
    assert read(run / "run.json") == read(new / "run.json")
    with pytest.raises(FileExistsError):
        dataset.build(data)
    with pytest.raises(FileExistsError):
        runner.generate(data / "inputs.jsonl", run, "simulation")
    with pytest.raises(FileExistsError):
        analysis.analyze(data, run, out, "simulation")


@pytest.mark.parametrize("change", ["missing", "duplicate", "arm", "mode", "messages_sha256",
                                   "output", "key", "input", "sampling"])
def test_fail_closed_on_corruption(simulation, tmp_path, change):
    data, run = simulation
    out = tmp_path / "results"
    if change == "sampling":
        path = run / "run.json"
        meta = read(path)
        meta["sampling"]["seed"] = 43
        path.write_text(json.dumps(meta), encoding="utf-8")
    else:
        path = {"key": data / "reference.jsonl", "input": data / "inputs.jsonl"}.get(
            change, run / "r1_outputs.jsonl")
        rows = list(lines(path))
        if change == "missing":
            rows.pop()
        elif change == "duplicate":
            rows[1] = rows[0]
        else:
            rows[0][change] = "unexpected"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    with pytest.raises(ValueError):
        analysis.analyze(data, run, out, "simulation")
    assert not out.exists()


def test_no_implicit_model_or_simulation_promotion(simulation, tmp_path, monkeypatch):
    data, run = simulation
    out = tmp_path / "new"
    with pytest.raises(ValueError):
        analysis.analyze(data, run, out, "m1")
    for mode, model in [("m1", None), ("m1", data), ("simulation", data), ("", None)]:
        with pytest.raises(ValueError):
            runner.generate(data / "inputs.jsonl", out, mode, model)
    base = ["rewrite_generate", "--inputs", str(data / "inputs.jsonl"), "--out", str(out)]
    for extra in ([], ["--simulate", "--run-m1"]):
        monkeypatch.setattr(sys, "argv", base + extra)
        with pytest.raises(SystemExit):
            runner.main()
    assert not out.exists()


def test_template_and_completion_without_ml():
    class StubTokenizer:
        bos_token_id, eos_token_id = 128000, 128001

        def apply_chat_template(self, messages, **kwargs):
            assert kwargs == dict(chat_template="template", tokenize=False, add_generation_prompt=True)
            return "prompt<|assistant|>\n"

        def __call__(self, prompt):
            return {"input_ids": [128000, 1234, 128001, 2]}

    tok = StubTokenizer()
    assert runner.render(tok, "template", []).startswith("prompt")
    tok.bos_token_id = 42
    with pytest.raises(ValueError):
        runner.render(tok, "template", [])
    for finish, stop, expected in [("length", None, "length"), ("stop", "<|user|>", "role_stop"),
                                   ("stop", None, "eos"), ("stop", 128001, "eos")]:
        c = SimpleNamespace(text="60元", finish_reason=finish, stop_reason=stop)
        assert runner.completion(SimpleNamespace(outputs=[c])) == ("60元", expected)
    assert [SAMPLING[k] for k in ("seed", "temperature", "top_p", "max_tokens", "n")] == [42, .3, .9, 128, 1]


def test_exploratory_cutoffs():
    metrics = dict(epr=.9, cr=.05, ner=.05, err=.75, unknown=.10)
    assert all(analysis.checks(dict(metrics={k: dict(rate=v) for k, v in metrics.items()})).values())
    assert not any(analysis.checks(dict(metrics={k: dict(rate=.5) for k in metrics})).values())


def test_inference_adapter_with_stub_modules_only(tmp_path, monkeypatch):
    """Exercise the call contract without torch, weights, a GPU or any network."""
    class Tokenizer:
        bos_token_id, eos_token_id = 128000, 128001

        @staticmethod
        def from_pretrained(path, *, local_files_only):
            assert path == str(tmp_path) and local_files_only
            return Tokenizer()

        def apply_chat_template(self, messages, *, chat_template, tokenize, add_generation_prompt):
            assert "<|assistant|>" in chat_template and not tokenize and add_generation_prompt
            return json.dumps(messages) + "<|assistant|>\n"

        def __call__(self, prompt):
            return {"input_ids": [128000, 1, 128001, 2]}

    class StubEngine:
        def __init__(self, **kwargs):
            assert kwargs["model"] == kwargs["tokenizer"] == str(tmp_path)
            assert kwargs["tensor_parallel_size"] == 1 and kwargs["seed"] == 42

        def generate(self, prompts, params):
            assert len(set(prompts)) == 128 and params == SAMPLING
            return [SimpleNamespace(prompt=p, outputs=[SimpleNamespace(
                text="共计60元。", finish_reason="stop", stop_reason=None)]) for p in prompts]

    cuda = SimpleNamespace(is_available=lambda: True, is_bf16_supported=lambda: True)
    for name, attrs in [
        ("torch", dict(cuda=cuda)), ("transformers", dict(AutoTokenizer=Tokenizer)),
        ("vllm", dict(LLM=StubEngine, SamplingParams=dict)),
    ]:
        monkeypatch.setitem(sys.modules, name, SimpleNamespace(__version__="stub", **attrs))
    for name in ("config.json", "tokenizer.json"):
        (tmp_path / name).write_text("{}", encoding="utf-8")
    jobs = runner.requests(dataset.controls()[0])
    outputs, meta = runner.run_m1(tmp_path, jobs)
    assert outputs == [("共计60元。", "eos")] * 128
    assert meta["vllm"] == "stub" and len(meta["tokenizer_sha256"]) == 64
    monkeypatch.setattr(cuda, "is_available", lambda: False)
    with pytest.raises(ValueError, match="GPU"):
        runner.run_m1(tmp_path, jobs)
