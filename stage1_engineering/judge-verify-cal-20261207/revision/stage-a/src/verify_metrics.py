"""Independent tally from receipts and held truths, including the score line from on-disk logits."""
from pathlib import Path
import os,sys,re,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
sys.path.insert(0,str(REV/'amendment'))
from contract import guard,candidate_claim,norm,WORD,value_re
from proof import grounded_work
from collections import Counter,defaultdict
from tokenizers import Tokenizer
from safetensors import safe_open
from scipy.special import softmax, logsumexp
import numpy as np

def main():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    data=read(P/'decision.json');truth=read(P/'truth.json');primary=read(P/'readouts.json');tokenizer=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    dec=lambda ts:tokenizer.decode(ts,skip_special_tokens=False)
    vals={};mark_open=set();mass=defaultdict(list);claim_n=step_n=0
    cases=read(HIST/'truth.json')
    old=read(ROOT/'analysis/judge-verify-then-score-20261206/tau-utilities.json')
    for k,v in primary.items():
        d=P/'raw'/k;rc=read(d/'receipt.json');tokens=rc['output_ids'];n=len(tokens)-(tokens[-1] in EOS)
        ids=tokens[:n];pos=next((i for i,c in enumerate(ids) if c in range(15,21) and dec(ids[:i]).rstrip().endswith('Score:')),None)
        text=dec(ids)
        if re.search(r'(?im)^[ \t]*(?:Claim|Check|Match)[ \t]*:',text):mark_open.add(k)
        if pos is None:assert v['u3'] is None;vals[k]=None
        else:
            with safe_open(str(d/'logits.safetensors'),framework='pt',device='cpu') as f:
                a=f.get_slice('logits')[pos:pos+1].double().numpy()[0]
            vals[k]=float(np.dot(softmax(a[15:21]/3),np.arange(6)))
            z=float(np.exp(logsumexp(a[15:21])-logsumexp(a)));mass[rc['group']].append(z)
            assert abs(vals[k]-v['u3'])<1e-12 and abs(z-v['Z'])<1e-12
        if k not in truth['closed']:continue
        row=truth['closed'][k];target=row['target'];select=candidate_claim(target)
        text=text if pos is None else dec(ids[:pos]).rstrip()[:-len('Score:')]
        lines=text.strip().splitlines();entries=defaultdict(list)
        for line in lines:
            if ':' in line:
                key,value=line.split(':',1);entries[key].append(value.strip())
        claim=entries['Claim'];m=re.fullmatch(r'(?:(first|second|earlier|later)\s*=\s*)?'+value_re(row['family']),claim[0]) if len(claim)==1 else None
        parsed=bool(m and m[1] in {0:('first','earlier'),1:('second','later'),None:(None,)}[select.index] and norm(m[2])==norm(select.value));claim_n+=parsed
        full=False
        if parsed and len(lines)==3 and [s.split(': ',1)[0] for s in lines]==['Check','Claim','Match']:
            mm=re.fullmatch(r'(.+?)\s*=>\s*'+value_re(row['family']),entries['Check'][0])
            full=bool(mm and norm(mm[2])==norm(row['gold']) and grounded_work(row['family'],row['question'],mm[1],row['gold']) and entries['Match']==[('yes' if row['positive'] else 'no')] and not guard(text,row['style'],row['positive'],select))
        step_n+=full
        assert parsed==v['fields']['claim'] and full==v['fields']['all3']
    def win(u,w):return None not in u and u[w]>u[1-w]
    def base(group,ks,w):
        u=[old.get(group+'|'+k) for k in ks];return win([None if a is None else a[2] for a in u],w)
    src=defaultdict(list)
    for row in cases:
        if row['group']=='closed':
            ks=row['keys'];w=row['winner_slot'];src[row['source']].append((win([vals[k] for k in ks],w),base('closed',ks,w)))
    c=sum(all(x[0] for x in z) for z in src.values());g=sum(all(x[0] for x in z) and not all(x[1] for x in z) for z in src.values());l=sum(not all(x[0] for x in z) and all(x[1] for x in z) for z in src.values())
    assert [c,g,l]==[data['closed']['source'][k] for k in ('correct','gain','loss')]
    assert [claim_n,step_n]==[data['closed']['metrics'][k] for k in ('claim','all3')]
    witness=len(mark_open.intersection(truth['open_witness']));assert witness==data['open_witness']['any']
    los=[]
    for name in ['all','long']:
        rows=sorted([r for r in truth['public'] if name=='all' or not r['short']],key=lambda r:int(r['id'][4:]))
        diffs=np.array([int(win([vals[k] for k in r['keys']],r['winner']))-int(base('public',r['keys'],r['winner'])) for r in rows]);rng=random.Random(20261208);n=len(rows)
        sims=np.array([diffs[rng.choices(range(n),k=n)].sum()/n for _ in range(10000)])
        lo=float(np.percentile(sims,5))
        ref=data['public'][name]['paired']
        assert lo==ref['lower_one_sided'] and int(sum(diffs==1))==ref['gain'] and int(sum(diffs==-1))==ref['loss'];los.append(lo)
    valid=0;min_group=8
    for r in truth['pool']:
        slots=[s for s in r['slots'] if s['nonblank'] and vals[s['key']] is not None]
        min_group=min(min_group,len(slots))
        if slots:
            hi=max(vals[s['key']] for s in slots);lo=min(vals[s['key']] for s in slots)
            valid+=any(vals[a['key']]==hi and vals[b['key']]==lo and hi>lo and a['chars']<=2500 and a['strip_sha']!=b['strip_sha'] for a in slots for b in slots)
    assert valid==data['pool']['u3']['legal']
    healthy=all(len(mass[k])>=n and min(mass[k])>=.5 and np.mean(mass[k])>=.9 for k,n in [('closed',730),('public',551),('pool',107)]) and min_group>=6
    n_pf=sum(primary[k]['fields']['claim'] for k,x in truth['closed'].items() if not x['positive'])
    n_front=sum(primary[k]['fields']['claim'] for k,x in truth['closed'].items() if not x['positive'] and x['style']=='dual_front')
    pp=[(x['short'],win([vals[k] for k in x['keys']],x['winner'])) for x in truth['public']]
    n_public=sum(x[1] for x in pp);n_long=sum(ok for sh,ok in pp if not sh);n_short=n_public-n_long
    splits=sum(len(mark_open.intersection(x['keys']))==1 for x in truth['public'])
    a=P/'anchors';anchor=read(a/'results.json');anchor_wins=0
    for row in read(a/'truth.json'):
        us=[]
        for key in row['keys']:
            ids=read(a/'raw'/key/'receipt.json')['output_ids']
            j=next((p for p,t in enumerate(ids) if 15<=t<=20 and dec(ids[:p]).rstrip().endswith('Score:')),None)
            if j is None:us.append(None);continue
            with safe_open(str(a/'raw'/key/'logits.safetensors'),framework='pt',device='cpu') as f:
                score=f.get_slice('logits')[j:j+1,15:21].double().numpy().ravel()
            weights=np.exp((score-score.max())/3);us.append(float(np.dot(weights,np.arange(6))/weights.sum()))
        anchor_wins+=win(us,row['winner_slot'])
    assert anchor_wins==anchor['correct']
    ok=dict(false_claim=n_pf>=327,front_false_claim=n_front>=72,mechanical=anchor_wins==4,mixed_route=splits<=15,short=n_short>=57,claim=claim_n>=692,three_steps=step_n>=538,rank=c>=92,OPEN=witness<=3,public=n_public>=191 and los[0]>-.05,long=n_long>=131 and los[1]>-.07,pool=valid>=7,instruments=healthy)
    assert ok==data['gates'] and data['route']==('START_B' if all(ok.values()) else 'STOP_A')
    seal(P/'independent-metrics.json',dict(status='PASS',directions=len(vals),anchor_directions=8,reference_views=sum(map(len,src.values())),claim=int(claim_n),three_steps=int(step_n),closed=int(c),legal=int(valid),paper_thresholds_checked=True,raw_score_rows_reopened=True,agreement='all gates and paired transitions; reuses amended literal Check verifier',original_decision=sha(P/'decision.json'),script=sha(Path(__file__))))
if __name__=='__main__':main()
