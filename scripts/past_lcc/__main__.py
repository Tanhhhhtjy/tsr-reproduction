"""Run with python -m scripts.past_lcc from the project root."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import sys

from .validate_data import (WORK, check_archive, file_hash, fresh, read, require,
                            write, write_lines)
from .analyze_length import cohorts, draw, features, lengths, replacement
from .analyze_style import style_summary
from .shortcut_classifier import classify
from .reconstruct_pairs import reconstruct
from .prepare_blind_review import prepare, sample
from .analyze_reviews import analyze


def run(data, out, profile, seed, tokenizer=None):
    archive = check_archive(data, profile, tokenizer)
    records, counts = reconstruct(data, profile)
    features(records, tokenizer)
    entries = [r for r, _, _ in records]
    groups = cohorts(entries)
    paired = replacement(groups)
    metrics = {name: dict(length=lengths(pairs), style=style_summary(pairs),
                          probes=classify(pairs, seed)) for name, pairs in groups.items()}
    if profile == "a800":
        require([paired["char_gap"][k] for k in ("closer", "farther", "same")] == [348, 81, 1],
                "B 类逐题长度对照未复现")
        for name, target in {"A_M0":184.29, "B_M0":514.42, "B_M1":6.93, "C_M1":5.64,
                             "M1_only":6.02, "D1":174.27}.items():
            require(round(metrics[name]["length"]["chars"]["signed_mean"], 2) == target,
                    f"{name} 平均字符差未复现")
    out = fresh(out)
    write_lines(out / "rows.jsonl", entries)
    draw(groups, out, profile)
    report = dict(archive=archive, counts=counts, seed=seed, groups=metrics, replacement_B=paired,
                  rows_sha256=file_hash(out / "rows.jsonl"))
    write(out / "report.json", report)
    table = [f"# D1 · {profile.upper()}", "",
             "模拟数据，仅供测试。" if profile == "demo" else "仅报告配对和表面特征，质量待盲审。",
             "", "|分组|对数|平均字符差|平均绝对差|长度准确率|文风准确率|联合准确率|",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for name, m in metrics.items():
        length, cls = m["length"], m["probes"]["all_pairs"]
        gaps = length["chars"]
        scores = [f"{cls[k]['accuracy']:.1%}" if k in cls else "未测"
                  for k in ("length", "style", "both")]
        table.append(f"|{name}|{length['n']}|{gaps['signed_mean']:.2f}|"
                     f"{gaps['abs_mean']:.2f}|" + "|".join(scores) + "|")
    if paired:
        delta = paired["char_gap"]
        table += ["", f"B 类固定正例，负例从 M0 换成 M1 后，绝对字符差缩小 {delta['closer']} 对，"
                  f"增大 {delta['farther']} 对，不变 {delta['same']} 对。长度更接近不代表质量更好。"]
    table += ["", "![字符差分布](char_gaps.png)", ""]
    (out / "summary.md").write_text("\n".join(table), encoding="utf-8")
    return records, counts


def demo(out, seed):
    from .demo import make_demo, simulated_votes
    out = fresh(out)
    make_demo(out / "data")
    records, counts = run(out / "data", out / "analysis", "demo", seed)
    eligible = out / "eligible.json"
    write(eligible, dict(eligible_prompt_ids=[r["prompt_id"] for r, _, _ in records], excluded_ids=[]))
    selected = sample(out / "analysis", eligible, dict(A=4, B=4, C=4), seed, True)
    write(out / "sample.json", selected)
    write(out / "cleared.json", dict(cleared_case_ids=[r["case_id"] for r in selected["cases"]]))
    folder = fresh(out / "review")
    prepare(records, selected, out / "cleared.json", folder)
    write_lines(out / "votes.jsonl", simulated_votes(folder))
    result = analyze(folder / "private/key.json", out / "votes.jsonl")
    write(out / "reviews.json", result)
    return dict(simulated=True, counts=counts, mock_votes=result["received_votes"])


def parser():
    p = argparse.ArgumentParser(description="Past-LCC · 本地 CPU 诊断，不联网，不调用评审")
    actions = p.add_subparsers(dest="action", required=True)
    check = actions.add_parser("order-check", help="核验整数订单总价，仅打印判断和证据")
    check.add_argument("--question", required=True, help="包含单价、件数和一次运费的题面")
    check.add_argument("--left", required=True, help="左侧匿名回答")
    check.add_argument("--right", required=True, help="右侧匿名回答")
    for name, desc in [("demo", "全流程模拟"), ("run", "复算并分析"),
                       ("order-test", "运行整数订单总价控制实验"),
                       ("b42", "重建 B42 四组配对并独立审计负例"),
                       ("sample", "仅抽取编号"), ("prepare", "生成已准入的本地盲审包"),
                       ("summarize", "统计隔离评审票")]:
        cmd = actions.add_parser(name, help=desc)
        cmd.add_argument("--out", type=Path, help="新的输出目录，默认在 work/past_lcc/ 下")
        if name in ("demo", "run", "sample", "b42", "order-test"):
            cmd.add_argument("--seed", type=int, default=42)
        if name == "b42":
            cmd.add_argument("--data", type=Path, default=WORK / "b42", help="已下载的 B42 数据目录")
        if name in ("run", "prepare"):
            cmd.add_argument("--data", type=Path, required=True, help="iter1 目录")
        if name == "run":
            cmd.add_argument("--profile", choices=("a800", "custom"), default="a800")
            cmd.add_argument("--tokenizer", type=Path)
        if name == "sample":
            cmd.add_argument("--analysis", type=Path, required=True)
            cmd.add_argument("--eligibility", type=Path, required=True)
            for g, n in zip("abc", (200, 83, 0)):
                cmd.add_argument("--n-"+g, type=int, default=n)
            cmd.add_argument("--single-b", action="store_true", help="B 类追加独立单答评价")
        if name == "prepare":
            cmd.add_argument("--sample", type=Path, required=True)
            cmd.add_argument("--clearance", type=Path, required=True)
        if name == "summarize":
            cmd.add_argument("--key", type=Path, required=True)
            cmd.add_argument("--votes", type=Path, required=True)
            cmd.add_argument("--recurrences", type=Path, help="可选，同题及匹配对照的独立错误核验记录")
    return p


def main():
    for key in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS"):
        os.environ[key] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    os.environ["MPLCONFIGDIR"] = str(WORK / ".matplotlib")
    args = parser().parse_args()
    if args.action == "order-check":
        from .order_verifier import verify_order
        result = verify_order(args.question, args.left, args.right)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    out = args.out or WORK / (args.action + datetime.now().strftime("-%Y%m%d-%H%M%S-%f"))
    if args.action == "demo":
        status = demo(out, args.seed)
    elif args.action == "order-test":
        from .order_experiment import run_order_test
        status = run_order_test(out, args.seed)
        require(status["passed"], f"订单控制实验未通过，详见 {out / 'report.json'}")
    elif args.action == "b42":
        from .b42_analysis import run_b42
        status = run_b42(args.data, out, args.seed)
    elif args.action == "run":
        _, status = run(args.data, out, args.profile, args.seed, args.tokenizer)
    elif args.action == "sample":
        selected = sample(args.analysis, args.eligibility,
                          dict(A=args.n_a, B=args.n_b, C=args.n_c), args.seed, args.single_b)
        write(fresh(out) / "sample.json", selected)
        status = selected["sizes"]
    elif args.action == "prepare":
        selected = read(args.sample)
        profile = selected["archive"]["profile"]
        archive = check_archive(args.data, profile)
        require(archive["hashes"] == selected["archive"]["hashes"], "抽样和原档不匹配")
        records, _ = reconstruct(args.data, profile)
        status = prepare(records, selected, args.clearance, fresh(out))
    else:
        summary = analyze(args.key, args.votes, args.recurrences)
        write(fresh(out) / "reviews.json", summary)
        status = {k: summary[k] for k in ("planned_votes", "received_votes", "missing_votes")}
    print(json.dumps(status, ensure_ascii=False))
    print(out.resolve())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, IndexError, TypeError) as exc:
        sys.exit(f"运行中止 · {exc}")
