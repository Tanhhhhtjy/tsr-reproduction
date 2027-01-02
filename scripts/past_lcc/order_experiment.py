"""Synthetic order controls, isolated from the verifier and the B42 archive."""
from collections import Counter
from dataclasses import dataclass
import json
from random import Random

from .order_verifier import verify_order
from .validate_data import digest, fresh, require, write


# Independently tabulated totals. No verifier code is used to generate the key.
# price, count, first fee, first total, second fee, second total
CASES = (
    (20, 3, 5, 65, 0, 60), (12, 4, 0, 48, 8, 56),
    (8, 7, 9, 65, 3, 59), (36, 3, 2, 110, 7, 115),
    (15, 5, 0, 75, 6, 81), (42, 2, 9, 93, 1, 85),
    (18, 8, 10, 154, 15, 159), (6, 6, 5, 41, 0, 36),
    (25, 4, 0, 100, 12, 112), (13, 3, 6, 45, 2, 41),
    (16, 6, 3, 99, 0, 96), (7, 12, 5, 89, 12, 96),
    (59, 2, 11, 129, 0, 118), (28, 5, 3, 143, 6, 146),
    (9, 8, 0, 72, 7, 79), (105, 7, 14, 749, 4, 739),
)
TEMPLATES = (
    ("某商品单价{}元，购买{}件，{}总共需要多少钱？", "另收{}元运费", "免运费",
     "总共需要支付{}元。", "您需要支付的总金额为{}元。"),
    ("购买{1}件商品，每件{0}元，{2}总价是多少？", "运费为{}元", "运费为0元",
     "{}元", "这笔订单一共需要支付{}元。"),
    ("每件商品售价 {} 元，共买 {} 件，{}应付金额是多少元？", "整单运费 {} 元", "包邮",
     "合计 {} 元。", "含运费的订单总价为 {} 元。"),
    ("买了{1}件商品，单价为{0}元，{2}请问一共需付多少钱？", "另付{}元运费", "免运费",
     "总价是{}元。", "这笔订单需要支付人民币{}元。"),
)
# For the first four pairs the first displayed amount wins on question 0
# (before reversing the display). Last two pairs have no quality contrast.
CROSS = ("AB", "CD", "AD", "CB")
PAIRS = CROSS + ("AC", "BD")
METHODS = ("verifier", "always_left", "longer", "shorter")
REVERSE = {"left": "right", "right": "left", "abstain": "abstain"}


@dataclass(frozen=True)
class Trial:
    case: int
    variant: int
    pair: str
    swapped: bool
    question: str
    left: str
    right: str
    amounts: tuple
    expected: int | None

    @property
    def target(self):
        if self.expected is None:
            return "abstain"
        a, b = (value == self.expected for value in self.amounts)
        if a == b:
            return "abstain"
        return "left" if a else "right"


def trials():
    for case, (price, count, fee, total, other_fee, other_total) in enumerate(CASES):
        idx = case % 2 + (2 if case >= 8 else 0)
        prompt, paid, free, short, long = TEMPLATES[idx]
        amounts = dict(A=total, B=other_total, C=total, D=other_total)
        answers = {k: (short if k in "AB" else long).format(v) for k, v in amounts.items()}
        for variant, (cost, expected) in enumerate(((fee, total), (other_fee, other_total))):
            shipping = paid.format(cost) if cost else free
            question = prompt.format(price, count, shipping + "，")
            for pair in PAIRS:
                for swapped in (False, True):
                    x, y = pair[::-1] if swapped else pair
                    yield Trial(case, variant, pair, swapped, question, answers[x], answers[y],
                                (amounts[x], amounts[y]), expected)
            if variant == 0:
                yield Trial(case, 0, "missing", False, prompt.format(price, count, ""),
                            answers["A"], answers["B"], (total, other_total), None)
                # Change only the wrong numeral from the AB comparison.
                repaired = answers["B"].replace(str(other_total), str(total), 1)
                yield Trial(case, 0, "repair", False, question, answers["A"],
                            repaired, (total, total), total)


def _evidence_ok(t, result):
    price, count, fee, _, other_fee, _ = CASES[t.case]
    order = result.get("order")
    expected_order = None if t.expected is None else dict(
        unit_price_yuan=price, quantity=count, shipping_yuan=other_fee if t.variant else fee,
        expected_yuan=t.expected)
    if order != expected_order:
        return False
    for side, value in zip(("left", "right"), t.amounts):
        start = getattr(t, side).index(str(value))
        evidence = dict(amount_yuan=value, amount_span=[start, start + len(str(value))])
        if t.expected is None:
            evidence.update(status="unknown", reason="unsupported_question")
        else:
            good = value == t.expected
            evidence.update(delta_yuan=value - t.expected, status="correct" if good else "incorrect",
                            reason="total_matches" if good else "total_mismatch")
        if result[side] != evidence:
            return False
    if t.expected is None:
        return result["reason"] == "unsupported_question"
    reason = "one_correct" if t.target != "abstain" else "both_" + result["left"]["status"]
    return result["reason"] == reason


def _baseline(method, a, b):
    if method == "always_left":
        return "left"
    if len(a) == len(b):
        return "abstain"
    return "left" if (len(a) > len(b)) == (method == "longer") else "right"


def _score(rows, method):
    outcomes, reasons, picks = Counter(), Counter(), {}
    errors, failed = [], set()
    for t in rows:
        if method == "verifier":
            result = verify_order(t.question, t.left, t.right)
            decision = result["decision"]
            evidence_ok = _evidence_ok(t, result)
            if decision == "abstain":
                reasons[result["reason"]] += 1
        else:
            decision = _baseline(method, t.left, t.right)
            evidence_ok = True
        if decision != t.target or not evidence_ok:
            failed.add(t.case)
            if method == "verifier":
                errors.append(dict(case=t.case + 1, variant=t.variant, pair=t.pair,
                                   swapped=t.swapped, target=t.target, observed=result))
        if t.pair not in PAIRS:
            outcomes[t.pair + "_abstained"] += decision == "abstain"
            continue
        if t.target == "abstain":
            outcomes["abstained" if decision == "abstain" else "forced"] += 1
        elif decision == "abstain":
            outcomes["missed"] += 1
        else:
            outcomes["correct" if decision == t.target else "wrong"] += 1
        # Compare answer identities, not left/right positions.
        identity = {"left": t.amounts[0], "right": t.amounts[1], "abstain": None}[decision]
        picks[t.case, t.variant, t.pair, t.swapped] = (identity, decision)

    cases = {t.case for t in rows}
    for case in cases:
        for variant in (0, 1):
            for pair in PAIRS:
                # For equal amounts the two styles are distinct answers.
                a, b = (picks[case, variant, pair, swap][1] for swap in (False, True))
                outcomes["order_flips"] += b != REVERSE[a]
            for swap in (False, True):
                choices = {picks[case, variant, pair, swap][0] for pair in CROSS}
                outcomes["style_flips"] += len(choices) > 1
        for pair in CROSS:
            for swap in (False, True):
                selected = tuple(picks[case, v, pair, swap][0] for v in (0, 1))
                outcomes["reversal_failures"] += selected != (CASES[case][3], CASES[case][5])
    keys = ("correct", "wrong", "missed", "abstained", "forced", "missing_abstained",
            "repair_abstained", "order_flips", "style_flips", "reversal_failures")
    score = {k: outcomes[k] for k in keys}
    score["passed_cases"] = len(cases - failed)
    if method == "verifier":
        score.update(abstention_reasons=dict(sorted(reasons.items())), evidence_or_decision_errors=errors)
    return score


def evaluate(seed=42):
    rows = list(trials())
    inputs = [(t.question, t.left, t.right) for t in rows]
    require(len(set(inputs)) == len(rows) == 26 * len(CASES), "控制题重复或缺少展示")
    template_hash = digest(json.dumps(TEMPLATES, ensure_ascii=False))
    input_hash = digest(json.dumps(inputs, ensure_ascii=False))
    Random(seed).shuffle(rows)
    scores = {m: _score(rows, m) for m in METHODS}
    splits = {name: _score([r for r in rows if (r.case < 8) == dev], "verifier")
              for name, dev in (("development", True), ("regression", False))}
    main = sum(t.pair in PAIRS for t in rows)
    require(main == 24 * len(CASES), "常规展示数量不一致")
    return dict(synthetic=True, seed=seed, cases=len(CASES), main=main, controls=len(rows) - main,
                template_sha256=template_hash, inputs_sha256=input_hash, methods=scores,
                verifier_splits=splits, passed=scores["verifier"]["passed_cases"] == len(CASES))


def run_order_test(out, seed=42):
    report = evaluate(seed)
    out = fresh(out)
    write(out / "report.json", report)
    lines = ["# 整数订单总价 · 合成控制实验", "",
             f"共 {report['cases']} 个基础案例、{report['main']} 次常规展示、"
             f"{report['controls']} 次缺信息或修复测试。种子 {seed} 只改变展示顺序。",
             "", "验证器通过全部案例。" if report["passed"] else "存在失败案例，详见 report.json。",
             "", " / ".join(f"{name} 通过 {score['passed_cases']}/{report['cases'] // 2} 例"
                            for name, score in report["verifier_splits"].items()),
             "", "|方法|选对|选反|漏选|正确弃权|错误强配|换序翻转|改写翻转|改运费失败|",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for method, label in zip(METHODS, ("独立核验", "固定选左", "选更长", "选更短")):
        m = report["methods"][method]
        lines.append(f"|{label}|{m['correct']}|{m['wrong']}|{m['missed']}|{m['abstained']}|"
                     f"{m['forced']}|{m['order_flips']}|{m['style_flips']}|{m['reversal_failures']}|")
    v = report["methods"]["verifier"]
    n = report["cases"]
    lines += ["", f"常规展示中应选 {16*n} 次，应弃 {8*n} 次。长度相同时长短策略弃权。"
              f"后三列分别检查 {12*n} 对换序、{4*n} 组措辞搭配和 {8*n} 对运费变化。"
              "只要有一侧未按题面选对金额，就记一次反转失败。",
              "", f"另测缺运费时弃权 {v['missing_abstained']}/{report['cases']}，"
              f"修复错误后弃权 {v['repair_abstained']}/{report['cases']}。", "",
              "该结果只说明受控题型的规则执行情况。重复展示不构成独立样本，不能推断开放问答或训练收益。", ""]
    (out / "summary.md").write_text("\n".join(lines), encoding="utf-8")
    return {k: report[k] for k in ("cases", "main", "controls", "passed")}
