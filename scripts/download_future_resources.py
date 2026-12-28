#!/usr/bin/env python3
"""Download and verify the 459-question Future evaluation dataset + review ballots,
and reconstruct bit-exact Llama-3.1-8B M1 and Mf1 checkpoints from GitHub Release v1.1-m1-mf1.

Examples:
  # 1) Download & verify only the 459-question dataset + 5,884 review ballots (~4.2 MiB):
  python3 scripts/download_future_resources.py --out ./future_resources --only-data

  # 2) Auto-download ungated Llama-3.1-8B base via ModelScope (fast in mainland China, no token needed)
  #    and reconstruct bit-exact M1 + Mf1 checkpoints + 459-question dataset:
  python3 scripts/download_future_resources.py --out ./future_resources --auto-download-base modelscope

  # 3) Reconstruct M1 + Mf1 from an existing local Llama-3.1-8B base directory:
  python3 scripts/download_future_resources.py --out ./future_resources --base-dir /path/to/Llama-3.1-8B
"""
import argparse
import hashlib
import io
import json
import os
import shutil
import struct
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

import numpy as np

RELEASE_TAG = "v1.1-m1-mf1"
RELEASE_BASE_URL = f"https://github.com/Tanhhhhtjy/tsr-reproduction/releases/download/{RELEASE_TAG}"
DATA_RELEASE_BASE_URL = "https://github.com/Tanhhhhtjy/tsr-reproduction/releases/download/v1.1-data-459"
EVAL_TAR = "dream_fresh_459_eval_and_reviews.tar.gz"
EVAL_TAR_SHA256 = "2a10c04a1af051f3c676a2b3cb3884e3936df8760a9965b63adfe87fb7b789b0"
META_TAR = "m1_mf1_metadata_and_headers.tar.gz"
SUMS_TXT = "RELEASE_SHA256SUMS.txt"


def file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while True:
            b = f.read(16 * 1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def parse_safetensors_header(path: Path):
    with path.open("rb") as f:
        raw_len = f.read(8)
        (hlen,) = struct.unpack("<Q", raw_len)
        hbytes = f.read(hlen)
    header = json.loads(hbytes.decode("utf-8"))
    tensors = []
    for k, v in header.items():
        if k == "__metadata__":
            continue
        s, e = v["data_offsets"]
        tensors.append((s, e, k, v["dtype"], v["shape"]))
    tensors.sort(key=lambda x: x[0])
    return raw_len + hbytes, tensors


def parse_header_bytes(raw_hdr: bytes):
    (hlen,) = struct.unpack("<Q", raw_hdr[:8])
    assert 8 + hlen == len(raw_hdr)
    header = json.loads(raw_hdr[8:].decode("utf-8"))
    tensors = []
    for k, v in header.items():
        if k == "__metadata__":
            continue
        s, e = v["data_offsets"]
        tensors.append((s, e, k, v["dtype"], v["shape"]))
    tensors.sort(key=lambda x: x[0])
    return tensors


def fetch_logical_asset(base_url: str, assets_dir: Path, dname: str, expected_sums: dict, local_only: bool):
    dest = assets_dir / dname
    full_sha = expected_sums[dname]
    if dest.exists() and file_sha256(dest) == full_sha:
        print(f"[cached] {dname} (SHA-256 verified)", flush=True)
        return dest
    part_names = sorted(k for k in expected_sums if k.startswith(dname + ".part"))
    if local_only:
        if dest.exists():
            assert file_sha256(dest) == full_sha
            return dest
        assert part_names, f"Missing local asset {dname}"
    if part_names:
        part_paths = []
        for pname in part_names:
            ppath = assets_dir / pname
            if not local_only:
                download_file(f"{base_url}/{pname}", ppath, expected_sums[pname])
            else:
                assert file_sha256(ppath) == expected_sums[pname]
            part_paths.append(ppath)
        tmp_cat = assets_dir / (dname + ".assembling")
        with tmp_cat.open("wb") as out:
            for ppath in part_paths:
                with ppath.open("rb") as inp:
                    shutil.copyfileobj(inp, out, length=16 * 1024 * 1024)
        actual = file_sha256(tmp_cat)
        if actual != full_sha:
            raise RuntimeError(f"Reassembled {dname} SHA-256 mismatch: expected {full_sha}, got {actual}")
        os.replace(tmp_cat, dest)
        if not local_only:
            for ppath in part_paths:
                ppath.unlink(missing_ok=True)
        print(f"[assembled] {dname} ({len(part_paths)} parts, SHA-256 verified)", flush=True)
        return dest
    download_file(f"{base_url}/{dname}", dest, full_sha)
    return dest


def download_file(url: str, dest: Path, expected_sha256: str | None = None):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and expected_sha256 and file_sha256(dest) == expected_sha256:
        print(f"[cached] {dest.name} (SHA-256 verified)", flush=True)
        return
    print(f"[download] {url} -> {dest}", flush=True)
    if shutil.which("curl"):
        cmd = ["curl", "-fL", "--retry", "5", "--retry-delay", "3", "-o", str(dest) + ".part", url]
        subprocess.check_call(cmd)
    else:
        req = urllib.request.Request(url, headers={"User-Agent": "tsr-reproduction-downloader"})
        with urllib.request.urlopen(req, timeout=120) as resp, open(str(dest) + ".part", "wb") as out:
            shutil.copyfileobj(resp, out, length=8 * 1024 * 1024)
    os.replace(str(dest) + ".part", dest)
    if expected_sha256:
        actual = file_sha256(dest)
        if actual != expected_sha256:
            raise RuntimeError(f"SHA-256 mismatch for {dest.name}: expected {expected_sha256}, got {actual}")
        print(f"[verified] {dest.name} sha256={actual[:16]}...", flush=True)


def open_zstd_reader(zst_path: Path):
    if shutil.which("zstd"):
        proc = subprocess.Popen(["zstd", "-dc", str(zst_path)], stdout=subprocess.PIPE)
        assert proc.stdout is not None
        return proc.stdout, proc
    try:
        import zstandard as zstd  # type: ignore

        fh = zst_path.open("rb")
        dctx = zstd.ZstdDecompressor()
        reader = dctx.stream_reader(fh)
        return reader, fh
    except ImportError as exc:
        raise RuntimeError(
            "Neither `zstd` CLI nor Python `zstandard` package found. Install via `apt install zstd` or `pip install zstandard`."
        ) from exc


def read_exact(stream, n: int) -> bytes:
    chunks = []
    rem = n
    while rem > 0:
        b = stream.read(rem)
        if not b:
            raise EOFError(f"Unexpected EOF while reading {n} bytes from zstd stream (remaining={rem})")
        chunks.append(b)
        rem -= len(b)
    return b"".join(chunks) if len(chunks) > 1 else (chunks[0] if chunks else b"")


def reconstruct_model(tag: str, meta_dir: Path, model_manifest: dict, ref_dir: Path, assets_dir: Path, out_model_dir: Path):
    out_model_dir.mkdir(parents=True, exist_ok=True)
    # 1. Copy & verify metadata / tokenizer files
    for fn, finfo in sorted(model_manifest["files"].items()):
        src = meta_dir / tag / fn
        dst = out_model_dir / fn
        shutil.copyfile(src, dst)
        assert file_sha256(dst) == finfo["sha256"], f"Metadata hash mismatch on {tag}/{fn}"

    # 2. Index reference model tensors by tensor name (header-independent!)
    ref_idx = json.loads((ref_dir / "model.safetensors.index.json").read_text(encoding="utf-8"))["weight_map"]
    ref_headers = {}
    for rshard in sorted(set(ref_idx.values())):
        rh, rt = parse_safetensors_header(ref_dir / rshard)
        ref_headers[rshard] = (len(rh), {k: (s, e) for s, e, k, _, _ in rt})

    # 3. Reconstruct each safetensors shard & verify full-file SHA-256
    for sname, sinfo in sorted(model_manifest["shards"].items()):
        out_shard = out_model_dir / sname
        if out_shard.exists() and file_sha256(out_shard) == sinfo["sha256"]:
            print(f"[{tag}] {sname} already exists and matches SHA-256!", flush=True)
            continue

        delta_path = assets_dir / sinfo["delta_asset"]
        assert file_sha256(delta_path) == sinfo["delta_sha256"], f"Delta hash mismatch on {delta_path}"
        raw_hdr = (meta_dir / tag / "headers" / f"{sname}.header").read_bytes()
        assert hashlib.sha256(raw_hdr).hexdigest() == sinfo["header_sha256"]
        tensors = parse_header_bytes(raw_hdr)

        print(f"[{tag}] Reconstructing {sname} ({sinfo['bytes']/1024/1024/1024:.2f} GiB)...", flush=True)
        zstream, handle = open_zstd_reader(delta_path)
        ref_files = {}
        hasher = hashlib.sha256()
        tmp_out = out_model_dir / (sname + ".part")
        try:
            with tmp_out.open("wb") as fout:
                fout.write(raw_hdr)
                hasher.update(raw_hdr)
                for s, e, name, dt, sh in tensors:
                    nbytes = e - s
                    half = nbytes // 2
                    low = np.frombuffer(read_exact(zstream, half), dtype=np.uint8)
                    high = np.frombuffer(read_exact(zstream, half), dtype=np.uint8)

                    rshard = ref_idx[name]
                    rbase, rtmap = ref_headers[rshard]
                    rs, re_ = rtmap[name]
                    assert re_ - rs == nbytes, f"Base tensor byte size mismatch for {name}"
                    if rshard not in ref_files:
                        ref_files[rshard] = (ref_dir / rshard).open("rb")
                    fr = ref_files[rshard]
                    fr.seek(rbase + rs)
                    raw_r = fr.read(nbytes)
                    assert len(raw_r) == nbytes
                    br = np.frombuffer(raw_r, dtype=np.uint8).reshape(-1, 2)

                    out_arr = np.empty_like(br)
                    out_arr[:, 0] = np.bitwise_xor(br[:, 0], low)
                    out_arr[:, 1] = np.bitwise_xor(br[:, 1], high)
                    out_bytes = out_arr.tobytes()
                    fout.write(out_bytes)
                    hasher.update(out_bytes)
        finally:
            for f in ref_files.values():
                f.close()
            if isinstance(handle, subprocess.Popen):
                zstream.close()
                rc = handle.wait()
                assert rc == 0, f"zstd decompress exited with {rc}"
            else:
                zstream.close()
                handle.close()

        actual_sha = hasher.hexdigest()
        if actual_sha != sinfo["sha256"]:
            raise RuntimeError(f"Reconstructed {tag}/{sname} SHA-256 mismatch: expected {sinfo['sha256']}, got {actual_sha}")
        os.replace(tmp_out, out_shard)
        print(f"  -> [OK] {tag}/{sname} bit-exact SHA-256 verified ({actual_sha[:16]}...)", flush=True)


def auto_download_base(provider: str, dest_dir: Path) -> Path:
    dest_dir.mkdir(parents=True, exist_ok=True)
    if (dest_dir / "model.safetensors.index.json").exists():
        print(f"[base] Found existing base checkpoint at {dest_dir}", flush=True)
        return dest_dir
    if provider == "modelscope":
        print("[base] Downloading ungated LLM-Research/Meta-Llama-3.1-8B via ModelScope...", flush=True)
        try:
            from modelscope import snapshot_download  # type: ignore

            snapshot_download("LLM-Research/Meta-Llama-3.1-8B", local_dir=str(dest_dir))
        except ImportError:
            subprocess.check_call(["modelscope", "download", "--model", "LLM-Research/Meta-Llama-3.1-8B", "--local_dir", str(dest_dir)])
    elif provider == "hf":
        print("[base] Downloading ungated NousResearch/Meta-Llama-3.1-8B via HuggingFace...", flush=True)
        try:
            from huggingface_hub import snapshot_download  # type: ignore

            snapshot_download("NousResearch/Meta-Llama-3.1-8B", local_dir=str(dest_dir))
        except ImportError:
            subprocess.check_call(["huggingface-cli", "download", "NousResearch/Meta-Llama-3.1-8B", "--local-dir", str(dest_dir)])
    else:
        raise ValueError(f"Unknown provider: {provider}")
    return dest_dir


def main():
    ap = argparse.ArgumentParser(description="Download 459-question dataset & reconstruct bit-exact Llama-3.1-8B M1 and Mf1 checkpoints.")
    ap.add_argument("--out", type=Path, required=True, help="Output directory for dataset and reconstructed models")
    ap.add_argument("--base-dir", type=Path, default=None, help="Existing local Llama-3.1-8B base model directory")
    ap.add_argument("--auto-download-base", choices=["modelscope", "hf"], default=None, help="Automatically download ungated Llama-3.1-8B base")
    ap.add_argument("--only-data", action="store_true", help="Download and verify only the 459-question dataset & review ballots")
    ap.add_argument("--models", choices=["both", "M1", "Mf1"], default="both", help="Which checkpoints to reconstruct (Mf1 requires M1)")
    ap.add_argument("--assets-dir", type=Path, default=None, help="Use an existing local release_assets directory instead of downloading")
    ap.add_argument("--base-url", type=str, default=RELEASE_BASE_URL, help="Release download base URL")
    args = ap.parse_args()

    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    assets_dir = args.assets_dir.resolve() if args.assets_dir else (out_dir / "_release_cache")
    assets_dir.mkdir(parents=True, exist_ok=True)

    # 1. If --only-data, fetch directly from live v1.1-data-459 (or local --assets-dir)
    if args.only_data:
        eval_tar = assets_dir / EVAL_TAR
        if not args.assets_dir:
            download_file(f"{DATA_RELEASE_BASE_URL}/{EVAL_TAR}", eval_tar, EVAL_TAR_SHA256)
        else:
            assert file_sha256(eval_tar) == EVAL_TAR_SHA256
        with tarfile.open(eval_tar, "r:gz") as tf:
            tf.extractall(out_dir)
        subprocess.check_call([sys.executable, str(out_dir / "dream_fresh_459_eval_and_reviews" / "verify_459.py")])
        print(f"\nDone! 459-question dataset & reviews ready at: {out_dir / 'dream_fresh_459_eval_and_reviews'}")
        return

    # 2. Fetch RELEASE_SHA256SUMS.txt from v1.1-m1-mf1
    sums_path = assets_dir / SUMS_TXT
    if not args.assets_dir:
        download_file(f"{args.base_url}/{SUMS_TXT}", sums_path)
    expected_sums = {}
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            sha, fname = line.strip().split(None, 1)
            expected_sums[fname.strip()] = sha.strip()

    # 3. Download & verify 459-question dataset + review ballots
    eval_tar = assets_dir / EVAL_TAR
    if not args.assets_dir:
        download_file(f"{DATA_RELEASE_BASE_URL}/{EVAL_TAR}", eval_tar, expected_sums.get(EVAL_TAR, EVAL_TAR_SHA256))
    else:
        assert file_sha256(eval_tar) == expected_sums[EVAL_TAR]
    with tarfile.open(eval_tar, "r:gz") as tf:
        tf.extractall(out_dir)
    subprocess.check_call([sys.executable, str(out_dir / "dream_fresh_459_eval_and_reviews" / "verify_459.py")])

    # 3. Resolve Llama-3.1-8B base model directory
    if args.base_dir is not None:
        base_dir = args.base_dir.resolve()
    elif args.auto_download_base is not None:
        base_dir = auto_download_base(args.auto_download_base, out_dir / "Llama-3.1-8B-base")
    else:
        raise SystemExit("Please provide either `--base-dir /path/to/Llama-3.1-8B` or `--auto-download-base modelscope` (or `--only-data`).")

    # 4. Download metadata & safetensors headers
    meta_tar = assets_dir / META_TAR
    if not args.assets_dir:
        download_file(f"{args.base_url}/{META_TAR}", meta_tar, expected_sums.get(META_TAR))
    else:
        assert file_sha256(meta_tar) == expected_sums[META_TAR]
    with tarfile.open(meta_tar, "r:gz") as tf:
        tf.extractall(assets_dir)
    meta_root = assets_dir / "m1_mf1_metadata_and_headers"
    manifest = json.loads((meta_root / "manifest.json").read_text(encoding="utf-8"))

    # 5. Reconstruct M1 (and Mf1)
    local_only = args.assets_dir is not None
    m1_out = out_dir / "checkpoints" / "M1"
    for sinfo in manifest["models"]["M1"]["shards"].values():
        fetch_logical_asset(args.base_url, assets_dir, sinfo["delta_asset"], expected_sums, local_only)
    reconstruct_model("M1", meta_root, manifest["models"]["M1"], base_dir, assets_dir, m1_out)

    if args.models in ("both", "Mf1"):
        mf1_out = out_dir / "checkpoints" / "Mf1"
        for sinfo in manifest["models"]["Mf1"]["shards"].values():
            fetch_logical_asset(args.base_url, assets_dir, sinfo["delta_asset"], expected_sums, local_only)
        reconstruct_model("Mf1", meta_root, manifest["models"]["Mf1"], m1_out, assets_dir, mf1_out)

    print(f"\nAll requested resources reconstructed and bit-exact SHA-256 verified under: {out_dir}")


if __name__ == "__main__":
    main()
