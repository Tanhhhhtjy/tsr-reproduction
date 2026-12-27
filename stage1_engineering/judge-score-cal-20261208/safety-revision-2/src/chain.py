"""Freeze final review provenance and sampling/rendering invariants, excluding mutable monitor files."""
from common import *
from review_io import once
def seal_chain(tag):
    d=OUT/'checks/review-chain.json';files=set()
    for j in range(1,int(tag[1:])+1):
        rnd=f'r{j}'
        for group in [rnd]+(['r1-priority','r1-remainder',*[p.name for p in sorted((OUT/'rounds').glob('r1-mid*'))]] if j==1 else []):
            base=OUT/'rounds'/group
            if not base.exists():continue
            files.update(p for p in base.glob('*.json') if p.name not in ['miss-estimate.json','audit-gate.json'])
            for side in 'abc':
                for sub,filename in [('private',f'{group}-{side}.json'),('packets',f'{group}-{side}.json'),('votes',f'{group}-{side}.json')]:
                    f=OUT/sub/filename
                    if f.is_file():files.add(f)
    for sub in ['sources','model/batches']:files.update((OUT/sub).rglob('*.json'))
    for f in ['src/admission.py','src/stats.py','src/program_templates.py','src/extend_after_miss.py','src/review_io.py','model/resource-ledger.json','checks/assets.json','checks/independent-layouts.json','checks/scalar-verification.json','checks/program-template-instances.json','checks/program-template-proof.json','checks/lexical-supplement.json','checks/prior-adjudication-coverage.json','src/open_census.py','checks/contingency-after-r3.json','checks/extension-static.json','src/test_extensions.py','src/verify_multi.py','src/census_diagnostics.py','src/final_tests.py','src/final_multiround.py','checks/independent-layouts.json']:
        files.add(OUT/f)
    once(d,dict(final_round=tag,sha256={str(f.relative_to(OUT)):fh(f) for f in sorted(files)}))
