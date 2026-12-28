"""Local human-readable triage view. Never execute any submitted content. Only supplied TRAIN snippets."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import re
def clean(s):return ' '.join(s.split())
def human(i,p):
    q=parties(p[0]);q0=clean(q[0]);ql=clean(q[-1])
    lines=[x for r in p[1:]for x in r.splitlines()if x.strip()]
    s0=q0[:75]
    if len(q)>1:s0+=' / '+ql[:47]
    elif len(q0)>85:s0+=' .. '+q0[-40:]
    s0+=' || '+' / '.join(clean(v)[:23]for v in p[1:])
    return f'{i} {s0}'
def inputs(name='screen-packet'):
    return [item for k,item in sorted(read(HROOT/(name+'.json')).items())]
if __name__=='__main__':
    hidden_cpu()
    r=inputs()
    if sys.argv[1]=='triage':
        for i in range(int(sys.argv[2]),min(int(sys.argv[3]),len(r))):print(human(i,r[i]))
    if sys.argv[1]=='full':
        for s in sys.argv[2:]:
            i=int(s);print(i,clean(r[i][0]),' | ',*[clean(v)for v in r[i][1:]],sep='\n')
