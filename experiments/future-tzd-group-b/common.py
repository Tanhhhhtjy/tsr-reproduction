"""Imports and file helpers shared by the archived training and generation scripts."""
import hashlib
import json
import math
from pathlib import Path

from pilot import ENGINE, SYSTEM


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def fh(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def lines(path):
    with Path(path).open(encoding="utf-8") as source:
        return [json.loads(line) for line in source if line.strip()]


def save(path, data):
    path = Path(path)
    path.parent.mkdir(mode=0o700, exist_ok=True, parents=True)
    value = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != value:
            raise ValueError(f"Frozen file changed {path}")
        return
    with path.open("x", encoding="utf-8") as output:
        output.write(value)
