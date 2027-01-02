"""Recompute both policies from the same slots. No model imports or scoring calls."""
from collections import Counter

from tsr.length_pairing import select_first_distinct_pair
from tsr.score_validation import remove_invalid_candidates

from .validate_data import TRAIN, aligned, digest, lines, require

EMPTY = {"scores": [], "responses": []}


def select(current, past):
    return select_first_distinct_pair(current, past, max_chosen_characters=2500)


def group(solo, joint):
    if not joint["valid"]:
        require(not solo["valid"], "引入 M0 后原有配对消失，不能划入 D 类")
        return "D"
    if not solo["valid"]:
        return "A"
    require(solo["chosen"] == joint["chosen"], "正例变化，不能纳入固定正例对照")
    if solo["rejected"] == joint["rejected"]:
        return "C"
    require(joint["rejected"]["source"] == "M0", "非预期负例来源")
    return "B"


def check_train(row, prompt, joint, pos):
    require(row is not None and row.get("prompt") == prompt, f"D1 行 {pos} 题目或顺序不符")
    for side in ("chosen", "rejected"):
        messages = row.get(side)
        require(isinstance(messages, list) and len(messages) >= 2
                and messages[-2] == {"role": "user", "content": prompt}
                and messages[-1] == {"role": "assistant", "content": joint[side]["text"]},
                f"D1 行 {pos} 的 {side} 与重建结果不符")


def reconstruct(data, profile):
    train = lines(data / TRAIN)
    records, failures, sizes = [], Counter(), Counter()
    invalid = n_train = 0
    for i, cur, old in aligned(data):
        x, y = map(remove_invalid_candidates, (cur, old))
        bad = 14 - len(x["scores"]) - len(y["scores"])
        invalid += bad
        solo, joint = select(x, EMPTY), select(x, y)
        tag = group(solo, joint)
        sizes[tag] += 1
        entry = dict(row_id=i, prompt_id=digest(cur["prompt"]), group=tag,
                     invalid_scores=bad, m1_valid=len(x["scores"]), m0_valid=len(y["scores"]),
                     current_all_equal=len(set(x["scores"])) == 1,
                     current_all_five=len(x["scores"]) == 7 and set(x["scores"]) == {5},
                     solo_failure=solo.get("reason"), joint_failure=joint.get("reason"))
        texts = {}
        if joint["valid"]:
            check_train(next(train, None), cur["prompt"], joint, n_train)
            entry["d1_index"] = n_train
            n_train += 1
            keep = {"H": joint["chosen"], "R0" if tag in "AB" else "R1": joint["rejected"]}
            if tag == "B":
                keep["R1"] = solo["rejected"]
            entry["answers"] = {}
            for role, answer in keep.items():
                model = "M0" if answer["source"] == "M0" else "M1"
                pool = y if model == "M0" else x
                index = next(j for j, (s, t) in enumerate(zip(pool["scores"], pool["responses"]))
                             if s == answer["score"] and t == answer["text"])
                texts[role] = answer["text"]
                entry["answers"][role] = dict(source=model, score=answer["score"],
                                              slot=pool["original_candidate_indices"][index],
                                              id=digest(answer["text"]))
        else:
            failures[joint["reason"]] += 1
        # Raw text is kept only in memory, never in the analysis row manifest.
        records.append((entry, cur["prompt"], texts))
    require(records and next(train, None) is None, "输入为空或 D1 有多余行")
    counts = dict(rows=len(records), slots=len(records)*14, invalid_scores=invalid,
                  d1=n_train, m1_only=sizes["B"]+sizes["C"], groups=dict(sizes),
                  rejected=dict(failures),
                  added_all_five=sum(r["current_all_five"] for r, _, _ in records if r["group"] == "A"))
    if profile == "a800":
        require(counts == dict(rows=5000, slots=70000, invalid_scores=3, d1=3965,
                               m1_only=1447, groups=dict(A=2518, B=430, C=1017, D=1035),
                               rejected=dict(nonpositive_score_gap=971,
                                             no_chosen_within_character_limit=63,
                                             no_distinct_text_pair=1), added_all_five=2507),
                f"A800 基准计数不一致 {counts}")
    return records, counts
