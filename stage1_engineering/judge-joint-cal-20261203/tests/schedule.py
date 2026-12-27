"""Frozen, data-order-only construction. One optimizer update per original BT block."""
import hashlib
import json
from fractions import Fraction

N = 1277
EVENTS = {"bt": N, "objective": 480, "open": 400, "dialogue": 639, "score": 638}
MASS = {"bt": Fraction(2, 5), "objective": Fraction(622, 1755), "open": Fraction(16, 351),
        "dialogue": Fraction(1, 10), "score": Fraction(1, 10)}

def canonical_hash(obj):
    raw = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return hashlib.sha256(raw).hexdigest()

def coefficient(kind):
    return MASS[kind] * N / EVENTS[kind]

def joint_schedule(human, v3):
    if [b["step"] for b in human] != list(range(1, N + 1)) or len(v3) != 80:
        raise ValueError("invalid original block order")
    result = []
    for i, block in enumerate(human):
        kind = "dialogue" if i % 2 == 0 else "score"
        key = v3[(i // 2) % 24][kind + "_KL"]
        result.append({"step": block["step"], "bt": block["pairs"], "ce": None, "kl": [kind, key]})
    for epoch in range(2):
        begin, end = epoch * N // 2, (epoch + 1) * N // 2
        original = v3[40 * epoch:40 * (epoch + 1)]
        ordered = {}
        for k in ("objective", "open"):
            ordered[k] = iter([item for b in original for item in b[k]])
        for j in range(440):
            kind = "objective" if (j + 1) * 240 // 440 > j * 240 // 440 else "open"
            step = begin + (2 * j + 1) * (end - begin) // 880
            if result[step]["ce"] is not None:
                raise ValueError("colliding supervised example")
            result[step]["ce"] = [kind, next(ordered[kind])]
        if any(next(stream, None) is not None for stream in ordered.values()):
            raise ValueError("unconsumed examples")
    return result
