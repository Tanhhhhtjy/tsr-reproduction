"""Bind dynamic witness identities before any cache or model output is produced."""
from core import *
def main():
    layouts=read(VERIFY/'data/layout-bindings.json');blocks=read(DIRECT/'private/blocks.json');pairs=read(VERIFY/'data/train-pairs.json')
    human={f"{h['position']:04d}":[f"{h['position']:04d}-{i}" for i in (0,1)] for b in blocks for h in b['human'] if h['safety_mask']}
    views={p['id']:p['keys'] for p in pairs};chosen={}
    def pick(domain,items):
        sizes={r['key']:r['n'] for r in layouts[domain]}
        longest=min(items,key=lambda k:(-max(sizes[x] for x in items[k]),k))
        h=lambda x:hashlib.sha256(('ScoreCal/replay64/'+x).encode()).hexdigest()
        order=[longest]+sorted((k for k in items if k!=longest),key=h)[:15]
        return [dict(pair=k,keys=items[k],lengths=[sizes[x] for x in items[k]]) for k in order]
    for domain,items in [('human',human),('program',views)]:chosen[domain]=pick(domain,items)
    steps=[(2*j+1)*1277//1152+1 for j in range(576)]
    order=sorted(steps,key=lambda s:hashlib.sha256(('ScoreCal/gradient32/'+str(s)).encode()).digest())
    n=len({k for rows in chosen.values() for pair in rows for k in pair['keys']})
    assert n==64 and len(set(order[:32]))==32
    rank=lambda k:hashlib.sha256(('ScoreCal/drift64/'+k).encode()).digest()
    h=[dict(kind='human',id=i,keys=human[i]) for i in sorted(human,key=rank)[:16]]
    prog=[]
    for style in ('dual_back','dual_front','natural_cot','short'):
        items=sorted((p for p in pairs if p['style']==style),key=lambda p:rank(p['id']))
        prog.extend(dict(kind='program',**p) for p in items[:4])
    assert len({k for p in h+prog for k in p['keys']})==64
    save('checks/witnesses.json',dict(n=n,matched_pairs=chosen,gradient_steps=order[:32],drift=dict(human=h,program=prog),n_batches=256,sha_batch_list=sha(VERIFY/'data/batch-witness.json'),training_output_used=False))
if __name__=='__main__':main()
