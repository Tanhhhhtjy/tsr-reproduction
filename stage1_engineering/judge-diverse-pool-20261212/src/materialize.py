"""CPU-only release of hash-bound safe packets after candidate generation and adjudication."""
import argparse
import os
import shutil
import tempfile
from measurement import *

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--accepted-protocol-sha256',required=True)
    p.add_argument('--evidence',type=Path,required=True)
    p.add_argument('--evidence-manifest-sha256',required=True)
    args=p.parse_args()
    protocol=OUT/'protocol-draft.json'
    if hashfile(protocol)!=args.accepted_protocol_sha256:raise ValueError('accepted protocol mismatch')
    for name,h in read(protocol)['pins'].items():
        if hashfile(ROOT/name)!=h:raise ValueError('protocol dependency changed')
    src=args.evidence.resolve()
    if hashfile(src/'manifest.json')!=args.evidence_manifest_sha256:raise ValueError('unsealed input evidence')
    manifest=read(src/'manifest.json')
    names=('generated.json','scalar-rows.json','safety-votes.json')
    if set(manifest)!=set(names) or any(hashfile(src/n)!=manifest[n] for n in names):
        raise ValueError('evidence manifest mismatch')
    layouts,packets,maps,screens,keep=release(*[read(src/f) for f in names])
    os.umask(0o077)
    dest=OUT/'release'
    tmp=Path(tempfile.mkdtemp(prefix='.release-',dir=OUT))
    try:
        (tmp/'private').mkdir();(tmp/'packets').mkdir()
        dump_lines(tmp/'comparison-layouts.jsonl',layouts)
        for side in 'ab':
            put(tmp/f'private/map-{side}.json',maps[side])
            dump_lines(tmp/f'packets/reviewer-{side}.jsonl',packets[side])
        shutil.copyfile(OUT/'packets/READ_ME.md',tmp/'packets/READ_ME.md')
        put(tmp/'private/screens.json',screens)
        put(tmp/'release-verification.json',dict(protocol=hashfile(protocol),parent_inputs=hashfile(src/'manifest.json'),
            candidate_count=len(keep),eligible_orders=len(layouts),blind_pairs=len(maps['a']),
            pins={str(f.relative_to(tmp)):hashfile(f) for f in sorted(tmp.rglob('*')) if f.is_file()}))
        tmp.rename(dest)
    finally:
        if tmp.exists():shutil.rmtree(tmp)
if __name__=='__main__':main()
