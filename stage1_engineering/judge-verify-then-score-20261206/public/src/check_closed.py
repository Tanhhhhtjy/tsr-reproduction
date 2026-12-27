"""Verify the previous evidence directly, avoiding any new inference or writes in that directory."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
index=read(CLOSED/'evidence-index.json')
assert sha(CLOSED/'evidence-index.json')==read(P/'freeze.json')['original_artifact_index']
for path,h in index.items():assert sha(CLOSED/path)==h,path
records=read(CLOSED/'receipt-hashes.json')
assert len(records)==776
for key,h in records.items():
    folder=CLOSED/'raw'/key
    assert sha(folder/'receipt.json')==h['receipt'] and sha(folder/'logits.safetensors')==h['tensor']
write(P/'closed-integrity.json',dict(checked_sha256=sha(CLOSED/'evidence-index.json'),indexed_files=len(index),raw_receipts=len(records),raw_logits=len(records),status='VERIFIED'))
