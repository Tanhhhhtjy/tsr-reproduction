"""Read-only verification of report links and a compact evidence manifest."""
from pathlib import Path
import re, sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *

report=(P/'REPORT.md').read_text()
for link in re.findall(r'\]\(([^)]+)\)', report):
    assert (P/link).exists(), link
files=[f for f in P.iterdir() if f.is_file() and f.name!='evidence-index.json']
for section in ['src','verified','logs']:
    files.extend(f for f in (P/section).rglob('*') if f.is_file())
manifests={}
for d in sorted((P/'receipts').iterdir()):
    keys=sorted(d.glob('*.json'))
    if not keys:continue
    manifests[d.name]={f.stem:sha(f) for f in keys}
assert sum(map(len,manifests.values()))==2316
write(P/'evidence-index.json',dict(files={str(f.relative_to(P)):sha(f) for f in sorted(files)},raw_receipt_hashes=manifests,linked_inputs_validated=True,raw_tensor_hash_location='tensor_sha within each receipt',sealed_original_route=str(RUN/'route.json')))
