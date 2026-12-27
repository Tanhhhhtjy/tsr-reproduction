"""Rebuild a static receipt; pass --check for a byte-for-byte read-only verification."""
import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
sys.path.insert(1,str(HERE.parent/'src'))

def serialize(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()

def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('kind',choices=['layouts','archive','tests'])
    cli.add_argument('--check',action='store_true')
    args=cli.parse_args()
    assert os.environ['CUDA_VISIBLE_DEVICES']=='' and __debug__
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(HERE.parents[1]/'judge-visibility-probe-20261129/assets/qwen',local_files_only=True,trust_remote_code=False)
    if args.kind=='layouts':
        from layouts import run
    elif args.kind=='archive':
        from old_receipts import run
    else:
        from tests import run
    data=run(tok)
    assert set(sys.modules).isdisjoint({'torch','peft','vllm'})
    raw=serialize(data);output=HERE/(args.kind+'.json')
    if args.check:assert output.read_bytes()==raw
    else:output.write_bytes(raw)
    print(output.name,hashlib.sha256(raw).hexdigest(), 'verified' if args.check else 'written')

if __name__=='__main__':main()
