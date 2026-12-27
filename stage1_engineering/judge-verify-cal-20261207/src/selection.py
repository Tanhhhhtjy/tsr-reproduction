"""Manifest-bound post-generation selection. No model calls or new trajectories."""
import hashlib
from collections import Counter,defaultdict
from filtering import select_by_cell,bind_bt
from trace_checks import assess,semantic
from rules import marks,coverage_gate

def seed(key,index):
    if index not in range(8):raise ValueError("draw")
    return int.from_bytes(hashlib.sha256(f'VerifyCal/20261207/{key}/{index}'.encode()).digest()[:8],'big')%(2**63)

def adjudicate(sources,pairs,draws,decode):
    src={s['source']:s for s in sources};index={}
    if len(src)!=len(sources) or len(pairs)!=2*len(src):raise ValueError("incomplete sources")
    for p in pairs:
        s=src[p['source']];j=p['variant'];r=s['rows'][j]
        if (r['id'],r['slot'])!=(p['id'],p['winner_slot']):raise ValueError("wrong view")
        for i,k in enumerate(p['keys']):
            if k in index:raise ValueError("duplicate direction")
            index[k]=(s['family'],s['style'],r['question'],r['value'],s['rows'][1-j]['value'],r['slot']==i)
    seen=set();eligible=[];reasons=Counter()
    for rc in draws:
        k=rc['key'];i=rc['draw']
        if (k,i) in seen or rc['seed']!=seed(k,i) or k not in index:raise ValueError("draw lineage")
        seen.add((k,i))
        fam,style,q,g,f,pos=index[k]
        sp,reason=assess(rc['output_ids'],rc['stop'],decode,fam,q,g,f,pos);reasons[reason]+=1
        if reason=='OK':
            eligible.append(dict(**sp,key=k,draw=i,family=fam,style=style,positive=pos,prefix_ref=rc['receipt_sha']))
    if len(seen)!=8*len(index):raise ValueError("missing draws")
    selected,medians=select_by_cell(eligible)
    evidence=[]
    for p in pairs:
        w=p['winner_slot'];keys=p['keys']
        evidence.append(dict(id=p['id'],source=p['source'],family=p['family'],style=p['style'],
                             true_ok=keys[w] in selected,false_ok=keys[1-w] in selected))
    return selected,medians,reasons,evidence

def greedy_status(ids,decode,gold,foil,positive,receipt_sha):
    at=marks(ids,decode)
    if not at:return dict(score=None,body_reversed=True,prefix_ref=receipt_sha)
    j=at[0];s=decode(ids[:j]).rsplit('Score:',1)[0]
    v=semantic(s,gold,foil)
    return dict(score=ids[j]-15,body_reversed=v['true_veto' if positive else 'false_veto'],prefix_ref=receipt_sha)

def blind_review_ids(selected):
    if len(selected)<32:raise ValueError("STOP_D0_less_than_32")
    cells=defaultdict(list)
    def rank(k):return hashlib.sha256(('VerifyCal/blind32/20261207/'+k).encode()).digest()
    for k,r in selected.items():cells[r['style'],r['positive']].append(k)
    chosen={k for v in cells.values() for k in sorted(v,key=rank)[:4]}
    chosen.update(sorted(set(selected)-chosen,key=rank)[:32-len(chosen)])
    return sorted(chosen,key=rank)
