"""Fetch only the requested v1.2 assets. Blind evaluation is the default."""
import argparse
import hashlib
import shutil
import subprocess
import tarfile
import tempfile
from pathlib import Path

BASE_URL = "https://github.com/Tanhhhhtjy/tsr-reproduction/releases/download/v1.2-future-b42-pool"
FOLDERS = {
    "blind": "b42-blind",
    "labels": "b42-labels",
    "replay": "b42-replay",
    "adapter": "llama31-8b-future-b42-step87",
}


def check(path, expected):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != expected:
        raise ValueError(f"SHA-256 mismatch: {path}")


def manifest(path):
    rows = path.read_text(encoding="utf-8").splitlines()
    return {name: digest for digest, name in (line.split() for line in rows)}


def fetch(folder, out, checksums):
    name = folder + ".tar.gz"
    target = out / folder
    with tempfile.TemporaryDirectory(dir=out) as work:
        archive = Path(work) / name
        local = out / name
        if local.is_file():
            archive = local
        else:
            subprocess.run([
                "curl", "--fail", "--location", "--retry", "3", "--connect-timeout", "20",
                "--output", str(archive), f"{BASE_URL}/{name}",
            ], check=True)
        check(archive, checksums[name])
        staged = Path(work) / folder
        staged.mkdir()
        with tarfile.open(archive, "r|gz") as bundle:
            for member in bundle:
                path = Path(member.name)
                if not member.isfile() or path.parent != Path(folder) or path.name == "..":
                    raise ValueError(f"Unexpected entry: {member.name}")
                with bundle.extractfile(member) as src, (staged / path.name).open("xb") as dst:
                    shutil.copyfileobj(src, dst)
        sums = staged / "SHA256SUMS"
        files = manifest(sums)
        for filename, expected in files.items():
            check(staged / filename, expected)
        if target.exists():
            check(target / sums.name, hashlib.sha256(sums.read_bytes()).hexdigest())
            for filename, expected in files.items():
                check(target / filename, expected)
        else:
            staged.rename(target)
    print(f"Verified {target}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--only", nargs="+", choices=FOLDERS, default=["blind"])
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    sums = manifest(Path(__file__).with_name("SHA256SUMS"))
    for key in args.only:
        fetch(FOLDERS[key], args.out, sums)


if __name__ == "__main__":
    main()
