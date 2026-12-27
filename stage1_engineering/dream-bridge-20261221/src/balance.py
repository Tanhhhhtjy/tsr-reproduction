"""Fix positive-match indexes from stage provenance, scores and lengths alone, before linking old opinions."""
import os,sys,collections,hashlib,statistics,json
from pathlib import Path
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
sys.path.insert(0,str(Path(__file__).resolve().parent))
from cross import h,R,A,E,P,put,pins,take
from attribution import old,files
files['fresh']='b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa'
def size(ids):
    def stat(key):
        L=[r[key] for r in ids]
        d=[r[key]-r['parent_L']for r in ids]
        return dict(mean=statistics.mean(L),total=sum(L),net=sum(d),mean_change=statistics.mean(d),absolute=sum(map(abs,d)),mean_abs=statistics.mean(map(abs,d)),median_abs=statistics.median(map(abs,d)),near=sum(abs(x)<=100 for x in d),long=sum(t>100 for t in d),short=sum(t< -100 for t in d))
    return dict(n=len(ids),changed=sum(z['match']!=z['orig']for z in ids),alt_same_H=sum(z['match']==z['parent']for z in ids),
        strict_closer=sum(abs(z['orig_L']-z['parent_L'])>abs(z['alt_L']-z['parent_L'])for z in ids),orig=stat('orig_L'),alt=stat('alt_L'))
def choose():
    take(Path(__file__));take(A/'LENGTH.md')
    v=json.loads(take(R/'checks/verification.json'))
    checked=lambda k:json.loads(take(R/'checks'/k,v['pins'][str((R/'checks'/k).relative_to(P))]))
    r=checked('cross-rows.json')
    check=checked('matched-index.json');d={a['i']:a for a in check}
    slots=old('supply','checks/slots.json')
    for t in check:
        if not t['audited']:continue
        available=[v for v in slots[str(t['i'])]['B'] if v['reason']=='eligible' and v['score']==5]
        assert available[0]['answer']==t['orig']
        winner=min(available,key=lambda z:(abs(z['L']-t['parent_L']),z['slot']))
        assert winner['answer']==t['match'] and winner['slot']==t['slot'] and winner['L']==t['alt_L']
    def replace(k):
        rows=[x for x in r if 'd'in x['D2']and(k=='all' or x['single'])]
        diffs=[(d[x['i']]['alt_L'] if x['i'] in d else x['D2']['h'])-x['D2']['r']for x in rows]
        return dict(n=len(rows),signed=sum(diffs),absolute=sum(map(abs,diffs)),mean=statistics.mean(diffs),mean_abs=statistics.mean(map(abs,diffs)),near=sum(abs(x)<=100 for x in diffs),gt100=sum(x>100 for x in diffs))
    past=old('fresh','run/order.json');ban=set(old('fresh','checks/ballots.json')['all_risk'])
    valid=set(past)-ban; assert len(valid)==459
    slots=old('fresh','run/slots.json')
    scores={z['key']:z['score'] for z in old('fresh','run/scores.json') if z['root'] in valid and z['error'] is None}
    assert len(scores)==5592
    idx=collections.defaultdict(list)
    for s in slots:
        if s['root'] not in valid or s['excluded'] is not None:continue
        if scores[s['key']]==5: idx[s['root'],s['arm']].append((s['slot'],s['key'],s['chars']))
    xy=[]
    for i in sorted(valid):
        H,B=(sorted(idx[i,q])for q in 'hb')
        assert all(past[i][q]['first']==(v[0][1] if v else None)for q,v in zip('hb',(H,B)))
        parent=H[0] if H else (None,None,None)
        orig=B[0] if B else parent
        alt=min(B,key=lambda t:(abs(t[2]-parent[2]),t[0])) if H and B else orig
        xy.append(dict(root=i,parent=parent[1],orig=orig[1],match=alt[1],n=len(B),both=bool(H and B),orig_L=orig[2],parent_L=parent[2],alt_L=alt[2],slot=alt[0]))
    assert len(set(v['root']for v in xy))==459
    put('front-index.json',xy)
    info=dict(all=size(check),singleton=size([z for z in check if z['single']]),archived=size([z for z in check if z['audited']]),front_both=size([z for z in xy if z['both']]),D2=replace('all'),D2_unique=replace('single'))
    info['pins']=pins;info['frozen_front']=h((R/'checks/front-index.json').read_bytes())
    info['no_grade_selection']=True
    put('balance.json',info)
    for n in ['all','archived','front_both']:
        t=info[n];print(n,t['changed'],t['strict_closer'],t['alt_same_H'],t['orig'],t['alt'])
    print(info['D2'])
if __name__=='__main__':choose()
