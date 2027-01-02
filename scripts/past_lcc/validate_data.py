"""Archive identity, streaming input and private working directories."""
import hashlib
import json
from pathlib import Path

import ijson

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "work" / "past_lcc"
RUN = "tsr-stage1-a800-rebuild-20261119T095410Z"
CURRENT = "1_chosen_judgement.json"
PAST = "1_rejected_judgement.json"
TRAIN = "D1/train.json"
PINS = {
    CURRENT: "ac7c94a1b1d75db3e23d64cf1dec7487d44dfa2d7c4ca4b020dab23489575ac0",
    PAST: "da3a22258282c8d1c54bdbce14173e9fcc829cf11243974068fbea98ff765e23",
    TRAIN: "a050da1f36883e867d75fa88cc96f47a2cd6bdeba7f3df5786eee51819bba309",
}
TOKENIZER_PIN = "6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, obj):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write("\n")


def write_lines(path, rows):
    with path.open("x", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def lines(path):
    with path.open(encoding="utf-8-sig") as f:
        for i, line in enumerate(f, 1):
            try:
                row = json.loads(line)
            except ValueError:
                raise ValueError(f"{path.name} 第 {i} 行不是有效 JSON") from None
            require(isinstance(row, dict), f"{path.name} 第 {i} 行必须是对象")
            yield row


def fresh(path):
    # Do not overwrite a previous run or put review material in a tracked folder.
    path = path.resolve()
    if path.is_relative_to(ROOT):
        require(path.is_relative_to(WORK.resolve()) and path != WORK.resolve(),
                "项目内输出须放在 work/past_lcc/ 下的独立子目录")
    path.mkdir(parents=True, exist_ok=False)
    return path


def check_archive(data, profile, tokenizer=None):
    require(profile in ("a800", "custom", "demo"), "未知数据版本")
    missing = [k for k in PINS if not (data / k).is_file()]
    require(not missing, "缺少存档文件 " + "、".join(missing))
    hashes = {name: file_hash(data / name) for name in PINS}
    if profile == "a800":
        for name, expected in PINS.items():
            require(hashes[name] == expected, f"{name} 与 A800 原档 SHA-256 不一致")
    tok_hash = file_hash(tokenizer) if tokenizer else None
    if tok_hash and profile == "a800":
        require(tok_hash == TOKENIZER_PIN, "分词器与 M1 存档不一致")
    return {"profile": profile, "run": RUN if profile == "a800" else profile,
            "hashes": hashes, "tokenizer_sha256": tok_hash}


def candidates(path):
    # Both judgment files are JSON arrays. D1/train.json is JSON Lines.
    with path.open("rb") as f:
        require(f.peek(4096).lstrip().startswith(b"["), f"{path.name} 需要 JSON 数组")
        try:
            for i, row in enumerate(ijson.items(f, "item", use_float=True)):
                require(isinstance(row, dict) and isinstance(row.get("prompt"), str)
                        and row["prompt"].strip(), f"{path.name} 行 {i} 题目无效")
                for key in ("responses", "judgments"):
                    require(isinstance(row.get(key), list) and len(row[key]) == 7,
                            f"{path.name} 行 {i} 的 {key} 必须有 7 项")
                yield row
        except ijson.JSONError:
            raise ValueError(f"{path.name} 的 JSON 数组不完整或格式错误") from None


def aligned(data):
    for i, (current, past) in enumerate(zip(candidates(data / CURRENT),
                                          candidates(data / PAST), strict=True)):
        require(current["prompt"] == past["prompt"], f"行 {i} 两代题目不一致")
        yield i, current, past
