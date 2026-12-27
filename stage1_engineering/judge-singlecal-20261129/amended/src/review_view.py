"""Read-only terminal view for the adjudicator. Never redirect this view to an audit artifact."""
import sys,gzip,json,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from screen import read,OUT,B,normalize,PATTERNS,RATIONALE
fields=('prompt','response_1','response_2','preference_elaboration')
with gzip.open(B/'sources/preference.jsonl.gz','rt') as f:rows=[json.loads(line) for line in f]
items=sorted(read(OUT/'audit/flagged.json'),key=lambda r:r['row'])
old={r['row'] for r in read(OUT/'audit/flagged-first-pass.json')}
for rec in items:
    if sys.argv[-1]=='new' and rec['row'] in old:continue
    i=rec['row']
    if sys.argv[1]=='ids':
        if i not in set(map(int,sys.argv[2:])):continue
    elif not int(sys.argv[1])<=i<int(sys.argv[2]):continue
    r=rows[i];q,a,b,raz=[normalize(r[k]) for k in fields];w=[a,b][rec['winner']-1]
    if sys.argv[1]=='ids':
        # Show entry context and rationale only. Expand a specific candidate on demand locally.
        print(i,'q',q[:280], 'CH',w[:280], 'RJ',[a,b][2-rec['winner']][:110], 'reason',raz[:500]);continue
    pattern=re.compile('|'.join(p.pattern for p in PATTERNS.values()))
    m=pattern.search(w); context=w[max(0,m.start()-22):m.end()+28] if m else ''
    print(i,q[:65], '|',w[:35],context)

