"""Independent statistics from original human labels, raw token extraction results and archived baselines."""
from pathlib import Path
import sys,math,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
sys.path.insert(0,str(SELF/'src'))
from design import gain_interval,pool_pair,winning_slot
def main():
    s=read(P/'summary.json');v=read(P/'readouts.json');a=SELF/'amended';c=ENG/'judge-qwen-cal-20261130'
    base=read(a/'metrics/Qwen-D-pairs.json')['public'];cal={r['id']:r for r in read(c/'formal/verification/public-pairs.json') if r['category']=='public'}
    base=sorted(base,key=lambda r:int(r['id'].split('-')[1]));assert len(base)==len(cal)==287
    sub={k:[] for k in ('all','short','long','near','strictly_longer','equal')}
    avail=0
    for x in base:
        id=x['id'];w=x['winner'];q=[read(a/f'inputs/{id}/{j}.json')['target'] for j in (0,1)]
        lab='short' if len(q[w])<len(q[1-w]) else 'long';strictly=len(q[w])>len(q[1-w])
        val=[v[f'{id}_{j}']['u'] for j in (0,1)];p=winning_slot(val)
        old=winning_slot(x['scores']);cc=winning_slot(cal[id]['score']);assert w==cal[id]['direct_winner']
        box=(p==w,old==w,cc==w,p is not None,None in val)
        for k in ['all',lab]+(['near'] if 5*abs(len(q[0])-len(q[1]))<=max(map(len,q)) else [])+(['strictly_longer'] if strictly else ['equal'] if len(q[0])==len(q[1]) else []):sub[k].append(box)
    for k,items in sub.items():
        rep=s['public'][k];assert rep['n']==len(items)
        if not items:continue
        F,B,C,st,mis=map(list,zip(*items));assert [sum(F),sum(st),sum(mis),len(F)-sum(st)-sum(mis)]==[rep[n] for n in ('correct','strict','missing','ties')]
        for label,bb in [('raw_ok',B),('cal_ok',C)]:
            r=rep['paired'][label];g=sum(x and not y for x,y in zip(F,bb));l=sum(y and not x for x,y in zip(F,bb))
            assert (g,l,sum(bb))==(r['gain'],r['loss'],r['baseline_correct'])
            exact=min(1.,2*sum(math.comb(g+l,i) for i in range(min(g,l)+1))/2**(g+l))
            assert abs(exact-r['p_two'])<1e-12
            assert max(abs(x-y) for x,y in zip(gain_interval(F,bb),r['ci']))<1e-12
    g=read(P/'per-pool.json')['probe'];baseline_by_id={z['id']:z for z in read(a/'metrics/Qwen-D-pool.json')['groups']}
    for x in g:
        id=x['id'];rec=read(a/f'raw/Qwen/unique/{id}/generation/receipt.json')
        texts=[entry['text'] for entry in rec['slots']];us=[v[f'{id}_{j}']['u'] if texts[j].strip() else None for j in range(7)]
        pair=pool_pair(us,texts);assert pair==(tuple(x['pair']) if x['pair'] else None)
        vv=[u for u in us if u is not None];high=max(vv) if vv else None
        assert x['overcap']==any(u is not None and u==high and len(t)>2500 for t,u in zip(texts,us))
        assert x['wide']==(pair is not None and max(vv)-min(vv)>=.10)
    n=sum(t[0] for t in sub['all']);long=sum(t[0] for t in sub['long'])
    expected='HARMED' if n<=190 or long<=130 else 'MAINTAINED' if n>=204 and long>=147 else 'INTERMEDIATE'
    assert expected==s['route'] and s['pool']['raw']['legal']==s['pool']['raw']['wide']==3 and s['pool']['raw']['overcap']==13
    write(P/'statistics-verification.json',dict(sha256=sha(P/'summary.json'),protocol=package_pin(),status='VERIFIED',bootstrap_seed=20261130,bootstrap_draws=10000,public_questions=len(base),pool_groups=len(g),overcap_checked=True,exact_and_paired_CI_match=True,route=expected))
if __name__=='__main__':main()
