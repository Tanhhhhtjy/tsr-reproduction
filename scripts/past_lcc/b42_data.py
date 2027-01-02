"""Read B42 without extracting archives. Keep the replay view free of review outcomes."""
from dataclasses import dataclass
import gzip
import hashlib
import json
import tarfile

from .download_b42 import JOINT, PICKS
from .validate_data import digest, require

OUTCOMES = ("clean", "inverted", "both", "neither")
PINS = {
    "questions.jsonl": "b54b83437444a3eafb5e20cfa31c398e952b14066897b1d96cf4f8e2bde8013d",
    "pools.jsonl": "50780eb00007e622c5ad7aa36efa5be3b5634d18cef79f2e469d49c065749586",
    "labels.jsonl": "681b2e8045c69c1fb33f018e0c8b67b68c181c62d498770fae40bfb9242e6c95",
    "routing.jsonl": "2b08fa91fb322157d31213da14d77f0e2b4e687275f3f00a27fcc67436f613e9",
    "selections_v4r_blind.jsonl": "f776f237b3090e99bd6f1686ad55f2f65fab8cb1aa5559eb23ba0d3d1b5bb8e0",
}


def canonical(rows):
    return "".join(json.dumps(r, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                   + "\n" for r in rows)


def _rows(stream, name):
    h = hashlib.sha256()
    for line in stream:
        h.update(line)
        yield json.loads(line)
    require(h.hexdigest() == PINS[name], f"{name} 解压后 SHA-256 不匹配")


def _member(root, name):
    archive = "b42-labels" if name == "labels.jsonl" else "b42-blind"
    with tarfile.open(root / (archive + ".tar.gz"), "r|gz") as tar:
        for item in tar:
            if item.name == f"{archive}/{name}" and item.isfile():
                with tar.extractfile(item) as f:
                    yield from _rows(f, name)
                return
    raise ValueError(f"{archive} 中缺少 {name}")


def project(row):
    """The release bundles original routing information and reviews in one file."""
    if row["arm"] not in ("B", "M1"):
        return None
    results = row["results"]
    require([r["slot"] for r in results] == list(range(7)), "路由槽位异常")
    scores = [r["self_score"] for r in results]
    selected = [r["slot"] for r in results if r["selected"] is True]
    require(len(selected) <= 1 and all(type(s) is int and 1 <= s <= 5 for s in scores),
            "原始选择或自评分异常")
    if row["arm"] == "M1":
        require(all(r["selected"] is None for r in results), "M1 原始选择应为空")
    return dict(uid=row["uid"], pool_id=row["pool_id"], arm=row["arm"], scores=scores,
                selected=selected[0] if selected else None)


@dataclass(frozen=True)
class Pool:
    pid: str
    texts: tuple
    scores: tuple
    original: int | None
    hi: int | None
    lo: int | None
    gap: float | None


def load_inputs(root):
    routing = [r for z in _member(root, "labels.jsonl") if (r := project(z)) is not None]
    require(len(routing) == 1536 and digest(canonical(routing)) == PINS["routing.jsonl"],
            "原始选择与自评分未匹配 tjy 的路由摘要")
    questions = {r["uid"]: r["question"] for r in _member(root, "questions.jsonl")}
    require(len(questions) == 768, "B42 题数异常")
    with gzip.open(root / JOINT / PICKS) as f:
        picks = {r["pool_id"]: r for r in _rows(f, PICKS.removesuffix(".gz"))}
    texts = {}
    for row in _member(root, "pools.jsonl"):
        pid, uid = row["pool_id"], row["uid"]
        pick = picks[pid]
        require(pid not in texts and uid == pick["uid"] and row["question"] == questions[uid],
                "题目与候选池不匹配")
        require([c["slot"] for c in row["candidates"]] == list(range(7)), "候选槽位异常")
        values = texts[pid] = tuple(c["text"] for c in row["candidates"])
        valid = [i for i, s in enumerate(values) if s.strip() and len(s) <= 2500]
        unique = {values.index(values[i]) for i in valid}
        hi, lo = pick["chosen_slot"], pick["rejected_slot"]
        require(len(valid) == pick["eligible_count"] and len(unique) == pick["unique_eligible_count"]
                and (hi in unique if unique else hi is None)
                and (lo in unique - {hi} if len(unique) > 1 else lo is None), "v4r 选择无效")
    require(len(texts) == len(picks) == 3072, "B42 候选池数异常")
    bank = {}
    for r in routing:
        pid = r["pool_id"]
        pick = picks[pid]
        require(pick["uid"] == r["uid"], "路由题号不匹配")
        bank[r["uid"], r["arm"]] = Pool(pid, texts[pid], tuple(r["scores"]), r["selected"],
                                        pick["chosen_slot"], pick["rejected_slot"], pick["direct_delta"])
    require(set(bank) == {(uid, a) for uid in questions for a in ("M1", "B")}, "路由不完整")
    # Only bank and questions go into replay. The other arms stay anonymous until audit.
    return questions, bank, texts


def passed(text, r):
    return (bool(text.strip()) and len(text) <= 2500 and r["finish"] == "stop"
            and r["G"] in ("3", "4") and r["Q"] in ("3", "4"))


def load_reviews(root, questions, texts):
    reviews, pools = {}, {}
    for row in _member(root, "labels.jsonl"):
        pid, uid, arm = row["pool_id"], row["uid"], row["arm"]
        results = row["results"]
        require(pid not in reviews and (uid, arm) not in pools
                and [r["slot"] for r in results] == list(range(7)), "评审池重复或缺失槽位")
        for text, r in zip(texts[pid], results, strict=True):
            require(len(text) == r["chars"] and r["stop"] == (r["finish"] == "stop")
                    and passed(text, r) is r["passed"], "B42 结束状态、长度或双审标签无法复算")
        pools[uid, arm] = pid
        reviews[pid] = results
    require(reviews.keys() == texts.keys() and
            pools.keys() == {(u, a) for u in questions for a in ("M1", "More", "A", "B")},
            "评审标签覆盖异常")
    return reviews, pools
