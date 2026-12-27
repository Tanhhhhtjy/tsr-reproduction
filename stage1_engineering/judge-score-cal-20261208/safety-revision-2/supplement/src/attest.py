"""Rehash all declared evidence after sealing. This receipt sits outside the hashed input collection."""
import hashlib
import json
from pathlib import Path

output = Path(__file__).resolve().parents[1]
project = output.parents[3]

def load(path):
    return json.loads(path.read_bytes())

def checksum(path):
    with path.open('rb') as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1 << 20), b''):
            digest.update(chunk)
        return digest.hexdigest()

protocol = output / 'protocol-supplement.json'
sealed = load(protocol)
for relative, expected in sealed['evidence'].items():
    assert checksum(project / relative) == expected, relative
parent = output.parent / 'protocol-revised-v2.json'
assert checksum(parent) == sealed['parent_revision_sha256']
parent_files = load(parent)['required_artifacts']
for relative, expected in parent_files.items():
    assert checksum(parent.parent / relative) == expected, relative
assert checksum(protocol) == load(output / 'summary.json')['protocol_sha256']
assert not sealed['launch_allowed']
public = sealed['effective_gates']['public']
assert public['n'] == 272 and public['absolute']['strict'] == 220
assert sealed['effective_gates']['closed']['per_arm_valid_min'] > sealed['availability']['closed_scannable_directions']
receipt = dict(status='PASS', pinned_files=len(sealed['evidence']), parent_pins=len(parent_files),
               supplement_sha256=checksum(protocol), parent_sha256=checksum(parent), launch_allowed=False)
(output / 'seal-integrity.json').write_text(json.dumps(receipt, indent=2, sort_keys=True) + '\n')
