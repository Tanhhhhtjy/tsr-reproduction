"""Aggregate two independent ratings without treating unobserved outcomes as negatives."""
from collections import Counter, defaultdict
from math import sqrt

from .validate_data import file_hash, lines, read, require

ERRORS = {"fact", "logic", "math", "instruction", "omission", "hallucination",
          "expression", "format", "none", "unknown"}


def load_votes(key, path):
    votes, reviewers, readers = {}, set(), {}
    for row in lines(path):
        i = row.get("id")
        require(i in key and i not in votes, "盲票 ID 重复或不属于这轮")
        expected = key[i]
        name = row.get("reviewer")
        require(isinstance(name, str) and name.strip() and name == name.strip(), "缺评审者编号")
        require(readers.setdefault(expected["reader"], name) == name, "同一评审包对应多位评审")
        marker = (name, expected["case_id"])
        require(marker not in reviewers, "同一评审不能重复评同一题")
        reviewers.add(marker)
        require(isinstance(row.get("reason"), str) and row["reason"].strip(), "缺少评审理由")
        decision = row.get("decision")
        if expected["kind"] == "pair":
            require(decision in ("first", "second", "tie", "unknown"), "无效比较结论")
            if decision in ("first", "second"):
                winner = expected["order"][int(decision == "second")]
                decision = "support" if winner == "H" else "reverse"
        else:
            require(decision in ("pass", "fail", "unknown"), "无效单答结论")
            require(row.get("error") in ERRORS, "缺少或无效的主错误类型")
            require(decision != "pass" or row["error"] == "none", "合格单答的 error 应为 none")
            require(decision != "fail" or row["error"] != "none", "不合格单答需标明错误")
        votes[i] = (decision, row.get("error"))
    return votes


def consensus(two):
    if not two:
        return "not_planned"
    if len(two) != 2 or None in two:
        return "missing"
    if "unknown" in two:
        return "unknown"
    if two[0] == two[1]:
        return two[0]
    return "disagree"


def rate(success, total):
    # Descriptive Wilson interval for completed observations, before finite population correction.
    if not total:
        return dict(numerator=success, denominator=0, rate=None, interval95=None)
    p, k = success / total, 1.959963984540054
    a = 1 + k*k/total
    center = (p + k*k/(2*total))/a
    half = k*sqrt(p*(1-p)/total + k*k/(4*total**2))/a
    return dict(numerator=success, denominator=total, rate=p,
                interval95=[max(0, center-half), min(1, center+half)])


def summarize_cases(rows):
    directions = Counter(r["pair"] for r in rows)
    comparable = [r for r in rows if r["pair"] in ("support", "reverse", "tie", "disagree", "unknown")]
    known = {"pass", "fail"}
    both = [r for r in rows if r["H"] in known and r["R"] in known]
    decided = [r for r in both if r["pair"] in ("support", "reverse", "tie")]
    reliable = sum(r["H"] == "pass" and r["R"] == "fail" and r["pair"] == "support" for r in rows)
    possible = sum(r["H"] != "fail" and r["R"] != "pass" and
                   r["pair"] not in ("reverse", "tie") for r in rows)
    return dict(n=len(rows), comparisons=dict(directions),
                single_H=dict(Counter(r["H"] for r in rows)),
                single_R=dict(Counter(r["R"] for r in rows)),
                errors_R=dict(Counter(r["error"] for r in rows)),
                reversal=rate(directions["reverse"], len(comparable)),
                both_bad=rate(sum(r["H"] == r["R"] == "fail" for r in both), len(both)),
                good_rejected=rate(sum(r["R"] == "pass" for r in rows), sum(r["R"] in known for r in rows)),
                reliable=rate(reliable, len(decided)),
                reliable_count_bounds=[reliable, possible])


def recurrence(path, audited):
    """One independently verified M0 error per case, paired with a matched control."""
    seen, counts = set(), Counter()
    for row in lines(path):
        cid = row["case_id"]
        require(cid in audited and cid not in seen, "错误复发记录需来自已双审确认的不同 M0 负例")
        prompt, category = audited[cid]
        require(row["error"] == category and isinstance(row["defect_id"], str)
                and row["defect_id"].strip(), "缺少具体错误标识或类型不一致")
        control = row["control_prompt_id"]
        require(isinstance(control, str) and len(control) == 64 and control != prompt,
                "需要不同题目的对照")
        seen.add(cid)
        for key in ("same", "control"):
            flags = row[key]
            require(isinstance(flags, list) and len(flags) == 7 and
                    all(v is None or type(v) is bool for v in flags), "每组需 7 个布尔值或 null")
        if None in row["same"] or None in row["control"]:
            counts["incomplete"] += 1
            continue
        counts["paired"] += 1
        for key in ("same", "control"):
            counts[key + "_any"] += int(any(row[key]))
            counts[key + "_slots"] += sum(row[key])
    n = counts["paired"]
    return dict(eligible=len(audited), submitted=len(seen), incomplete=counts["incomplete"],
                paired=n, same_any=rate(counts["same_any"], n),
                control_any=rate(counts["control_any"], n),
                same_slots=counts["same_slots"], control_slots=counts["control_slots"])


def analyze(key_file, votes_file, recurrences=None):
    index = read(key_file)
    votes = load_votes(index["key"], votes_file)
    results = defaultdict(list)
    for i, task in index["key"].items():
        role = (task["case_id"], task["role"])
        decision, error = votes.get(i, (None, None))
        results[role + (task["kind"],)].append(decision)
        if task["kind"] == "single":
            results[role + ("error",)].append(error)
    groups, transitions, audited = defaultdict(list), Counter(), {}
    for item in index["draw"]["cases"]:
        cid = item["case_id"]
        directions = {}
        for role in item["answers"]:
            if role == "H":
                continue
            def get(which, kind):
                if cid in index["removed"]:
                    return "withdrawn"
                return consensus(results[cid, which, kind])
            directions[role] = get(role, "pair")
            category = get(role, "error")
            if role == "R0" and get(role, "single") == "fail" and category in ERRORS - {"unknown", "none"}:
                audited[cid] = (item["prompt_id"], category)
            groups[item["group"] + "_M" + role[-1]].append(
                dict(pair=directions[role], H=get("H", "single"), R=get(role, "single"),
                     error=category))
        if item["group"] == "B":
            transitions[directions["R0"], directions["R1"]] += 1
    unresolved = {"missing", "unknown", "withdrawn", "not_planned"}
    loss = sum(n for (a, b), n in transitions.items()
               if a == "support" and b != "support" and b not in unresolved)
    possible = sum(n for (a, b), n in transitions.items()
                   if (a == "support" or a in unresolved) and b != "support")
    gain = sum(n for (a, b), n in transitions.items()
               if b == "support" and a != "support" and a not in unresolved)
    return dict(profile=index["draw"]["archive"]["profile"], seed=index["draw"]["seed"],
                key_sha256=file_hash(key_file), votes_sha256=file_hash(votes_file),
                recurrence=recurrence(recurrences, audited) if recurrences else None,
                planned_votes=len(index["key"]), received_votes=len(votes),
                missing_votes=len(index["key"])-len(votes), withdrawn=len(index["removed"]),
                groups={g: summarize_cases(rows) for g, rows in groups.items()},
                B=dict(transitions={a+"->"+b: n for (a, b), n in transitions.items()},
                       original_support=sum(n for (a, b), n in transitions.items() if a == "support"),
                       losses=loss, gains=gain, loss_count_bounds=[loss, possible]))
