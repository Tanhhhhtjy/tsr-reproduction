"""Frozen PCG64 state for seed 20261231. Standard-library-only paired draws."""
import hashlib, math, struct
from itertools import islice

INITIAL = 26512560705533671203551113235789849044
INC = 18600950501133750665464812850640560203
MULT = 47026247687942121848144207491837523525
MASK = (1 << 64) - 1
REPS = 10000

def generate(n):
    # Each size starts from the same seed. Two bounded uint32 draws per XSL-RR word.
    state = INITIAL
    limit = (1 << 32) % n
    while True:
        state = (MULT * state + INC) & ((1 << 128) - 1)
        x = ((state >> 64) ^ state) & MASK
        k = state >> 122
        word = ((x >> k) | (x << (64 - k))) & MASK
        z = (word & 4294967295) * n
        if (z & 4294967295) >= limit:
            yield z >> 32
        z = (word >> 32) * n
        if (z & 4294967295) >= limit:
            yield z >> 32

def resample(n, expected):
    """Check every bootstrap index, not just the resulting interval."""
    stream = generate(n)
    h = hashlib.sha256()
    pack = struct.Struct('<%dH' % n).pack
    for _ in range(REPS):
        row = tuple(islice(stream, n))
        h.update(pack(*row))
        yield row
    assert h.hexdigest() == expected[str(n)], n

def ci(values, denominator=40):
    v = sorted(values)
    assert len(v) == REPS
    def q(p):
        j, u = divmod(p * (REPS - 1), denominator)
        return v[j] + (v[j+1] - v[j]) * u / denominator
    return [q(1), q(denominator-1)]

def simultaneous(columns, digest):
    # Add all integer columns in separate 16-bit lanes. Each sum is below 65536.
    n = len(columns[0])
    assert all(len(col)==n and 0<=min(col) and max(col)*n<65536 for col in columns)
    items = [sum(v << (16*i) for i, v in enumerate(row)) for row in zip(*columns)]
    for draw in resample(n, digest):
        total = sum(map(items.__getitem__, draw))
        yield [(total >> (16*j)) & 65535 for j in range(len(columns))]
