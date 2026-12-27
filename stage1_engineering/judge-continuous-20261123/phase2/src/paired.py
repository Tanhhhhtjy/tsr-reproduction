"""Post-route descriptive paired comparisons, using raw public readouts only."""
import collections,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from weights import bucket
from common import read_rows
from validation import boot_paired
def compare(state):
    selected=load(B/'schedule.json')['validation_direct'];rows=read_rows()
    result={}
    for label,arm in state['arms'].items():
        if not arm.get('development_sha256'):continue
        parent='L' if label=='L2' else 'L2'
        src=FIRST/'runs/L/public' if parent=='L' else arm_dir(parent)/'public'
        dst=arm_dir(label)/'public'
        cells=collections.defaultdict(list)
        for i in selected:
            old=load(src/f'{i}.json');new=load(dst/f'{i}.json')
            r=rows[i];winner=old['winner'];assert new['winner']==winner==(1 if r['preference_strength']<0 else 2)
            a,b=[len(r[f'response_{k}']) for k in (winner,3-winner)]
            assert (old['prompt_sha256'],old['row'])==(new['prompt_sha256'],i)==(new['prompt_sha256'],new['row'])
            o,n=[int(v['prediction']==winner) for v in (old,new)]
            j,k=[int(v['agreement']) for v in (old,new)]
            tag='short' if a<b else 'long' if a>b else 'equal'
            for key in ('all',tag,bucket(a,b)+'/'+tag):
                cells[key].append((o,n,j,k))
        stats={}
        for key,vals in cells.items():
            o,n,j,k=map(list,zip(*vals))
            stats[key]=dict(n=len(n),correct=sum(n),agreement=sum(k),corrected=sum(b>a for a,b in zip(o,n)),lost=sum(b<a for a,b in zip(o,n)),stable_wrong=sum(a==0 and b==1 for a,b in zip(n,k)),accuracy_delta=boot_paired(o,n),agreement_delta=boot_paired(j,k))
        result[label]=dict(reference=parent,by_cell=stats)
    put(OUT/'paired-contrasts.json',dict(post_route_only=True,comparisons=result))

