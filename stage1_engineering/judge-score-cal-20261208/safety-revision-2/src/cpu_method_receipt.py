from common import *
from collections import Counter
def main():
    d=read(OUT/'checks/frame.json')
    p=read(PRE/'protocol-revised.json')
    manifest={str(x.relative_to(OUT)):fh(x) for x in sorted((OUT/'src').glob('*.py'))}
    f=OUT/'screen-freeze.json'
    save(OUT/'checks/pre-review-methods.json',dict(utc=utc(),model_screen_freeze=fh(f),parent_scientific_gates_sha256=th(packed(p['gates']).decode()),source_registry=manifest,
        inventory_hash=fh(OUT/'private/inventory.json'),coverage_hash=fh(OUT/'private/coverage.json'),unique_jobs=d['unique_scalar_jobs'],renderer_invocations=0,training_invocations=0,
        current_terms=fh(OUT/'checks/lexical-supplement.json'),unittest_log=fh(OUT/'checks/unit-tests.log'),interval_independent=fh(OUT/'checks/baseline-and-intervals.json'),
        blind_release='Release only on complete verified numeric-shard set. The two reviewers have independent IDs and do not receive origin flags or sample membership.'))
if __name__=='__main__':main()
