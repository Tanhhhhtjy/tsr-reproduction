"""Explicit download of the ten public B42 inputs. Analysis only calls verify()."""
import hashlib
from urllib.request import urlopen

from .validate_data import WORK, file_hash, require

DATA = WORK / "b42"
RELEASE = "v1.2-future-b42-pool"
COMMIT = "9981551481ee2fbba2022fa1a69c917ea8923135"
REPO = "Tanhhhhtjy/tsr-reproduction"
JOINT = "future-b42-joint"
DPO = "m2-judge-dpo"
PICKS = "selections_v4r_blind.jsonl.gz"
# Only the enumerated data files are allowed. The manifests also list weights and code.
SOURCES = {
    "": ("0deda50525f9220a8a6cac64732333ec4289cbb2fc04c3ac74f0f3c351b9f625",
         ("b42-blind.tar.gz", "b42-labels.tar.gz")),
    JOINT: ("6393f35ffa6b53566940a7b2556ebc9b6ad9a384ce52916a064250e661352cc4", (PICKS,)),
    DPO: ("3ea92734c7ddb2233d774d67824ebec74aae31e6c9077a058de4c8c52e37cf5a",
          tuple(f"inputs/slots-{i}.jsonl" for i in range(1, 5))),
}


def _check(path, expected, url):
    if url and not path.exists():
        # The largest compressed input is <11 MB. Check bytes before writing.
        with urlopen(url, timeout=90) as response:
            data = response.read(12 * 1024 * 1024)
        require(hashlib.sha256(data).hexdigest() == expected, f"{path.name} 下载摘要不匹配")
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(data)
    require(path.is_file(), f"缺少 {path}，可先运行 python -m scripts.past_lcc.download_b42")
    require(file_hash(path) == expected, f"{path.name} SHA-256 不匹配")


def verify(root, *, download=False):
    hashes = {}
    for folder, (pin, names) in SOURCES.items():
        base = (f"https://raw.githubusercontent.com/{REPO}/{COMMIT}/experiments/{folder}"
                if folder else f"https://github.com/{REPO}/releases/download/{RELEASE}")
        manifest = root / folder / "SHA256SUMS"
        _check(manifest, pin, f"{base}/SHA256SUMS" if download else None)
        hashes[manifest.relative_to(root).as_posix()] = pin
        entries = {}
        for line in manifest.read_text(encoding="utf-8").splitlines():
            sha, name = line.split(maxsplit=1)
            entries[name] = sha
        for name in names:
            path = root / folder / name
            _check(path, entries[name], f"{base}/{name}" if download else None)
            hashes[path.relative_to(root).as_posix()] = entries[name]
    return hashes


if __name__ == "__main__":
    files = verify(DATA, download=True)
    print(f"已校验 {len(files)} 个文件，目录为 {DATA}")
