"""Separate CPU reproduction of D2 decisions and checking of all training receipts.
Reads only the independent raw replay for model outputs. Gradient values are checked from saved Gram
matrices and upstream per-task records; a CPU check cannot reproduce an unarchived GPU backward."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parent.parent/'src'))
from base import *
import math,re,statistics
import numpy as np
out=D/'tables'
def verify_train():
    root=D/'training'
    starts=[read(root/f'start-{j}.json')for j in (0,1)]
    ends=[read(root/f'done-{j}.json')for j in (0,1)]
    conf=read(root/'package.json')
    raw=read(D/'seals/training.json')
    assert raw['package']==hashfile(root/'package.json')
    allowed=read(PRIV/'discard-program.json');people=read(PRIV/'discard-human.json')
    assert set(conf['program'])==set(allowed) and len(allowed)==96 and len(conf['steps'])==48
    assert set(conf['people'])<=set(people) and set(conf['solves'])<=set(allowed)
    all_h=[k for v in conf['steps']for k in v['program']]
    assert sorted(all_h)==sorted(allowed)
    marked=[]
    import jobs
    ui=jobs.interface()
    lookup={}
    for k,v in conf['program'].items():
        original=allowed[k]
        for m,cs in enumerate(v['extract']):
            answer=original['candidates'][m]
            assert cs['candidate_sha']==th(answer)
            lookup.setdefault(th(answer),cs)
            assert cs==lookup[th(answer)]
            result=original['claims'][m]
            if original['style'] in ('short','natural_cot'):
                expected='direct'
            else:
                vals=re.search(r'options in order are ([^\s]+) and ([A-Za-z0-9]+)\.',answer).groups()
                picked=next(z for z in ('first','second')if 'I select the '+z+' option' in answer)
                assert vals[int(picked=='second')]==result
                expected='1st='+vals[0]+', 2nd='+vals[1]+'; Selected: '+picked
            assert cs['target'][-1]==151645 and ui.decode(cs['target'][:-1])=='Listed: '+expected+'\nClaim: '+result
            assert ui.decode(cs['value_ids']).strip()==result
            assert ui.decode(cs['ids'])==ui.chat(jobs.PROMPTS['C'],'Response: '+json.dumps(answer,ensure_ascii=False))
            assert all(cs['mask'])
        for j,t in enumerate(v['orders']):
            g=allowed[k]['gold'];a,b=allowed[k]['claims'][::1-2*j]
            yes='match';no='mismatch';va,vb=(yes,no)if a==g else(no,yes)
            assert ui.decode(t['body'])=='Verdict: A is '+va+'; B is '+vb+'.\n'
            assert ui.decode(t['mark'])=='Score A: ' and ui.decode(t['next_mark'])=='\nScore B: '
            marked.append(len(t['body']))
    assert len(lookup)==96 and len(marked)==192
    assert sorted(k for step in conf['steps'] for k in step['extract'])==sorted(lookup)
    for step in conf['steps']:
        assert len(step['extract'])==2 and all(set(step['extract'])=={th(v)for v in allowed[k]['candidates']}for k in step['program'])
    baseline=read(root/'conditioning.json')
    assert set(baseline)==set(allowed)
    for x in baseline.values():
        assert len(x['six_logits'])==2
        assert x['digits']==[15+int(np.argmax(v))for v in x['six_logits']]
    assert all(t['protocol']==pin() and t['threads']==t['interop']==1 and t['method']=='AdamW-fused' and t['all_inputs_cuda']and t['all_params_cuda'] for t in starts)
    assert all(t['init']==starts[0]['fresh']==starts[1]['fresh'] and t['steps']==48 and t['discard']and not t['offload'] and t['final']==ends[0]['final']!=t['init']for t in ends)
    assert starts[1]['initial_kl']is None
    vec=np.eye(7)
    mat=vec[0:5].copy();mat[2]=vec[2]+vec[3];mat[3]=vec[4]+vec[5];mat[4]=vec[6]
    ratio=[];worst=0.
    order=[list(map(json.loads,(root/f'steps-{r}.jsonl').read_text().splitlines()))for r in (0,1)]
    assert all(len(a)==48 for a in order)
    for i,plan in enumerate(conf['steps'],1):
        x,y=[read(root/'steps'/f'{i:02d}-{j}.json') for j in (0,1)]
        assert [x,y]==[z[i-1]for z in order]
        assert x['i']==i==y['i']and x['rank']==0 and y['rank']==1
        assert x['signature']==y['signature']==idh(plan)
        assert x['protocol']==y['protocol']==pin()
        assert x['gram']==y['gram']and x['all_states_cuda']and y['all_states_cuda']
        assert x['moment_bytes']==y['moment_bytes']==12582912*8+4*192
        assert all(v in conf['people']for v in [plan['human']])
        assert {allowed[v]['source']for v in plan['program']}=={plan['source']}
        assert {allowed[v]['winner'] for v in plan['program']}=={0,1}
        recorded=Counter()
        for t in x['losses']+y['losses']:
            assert math.isfinite(t['value']);recorded[t['component']]+=t['weight']
        for sub,target in [('C',.08),('verdict',.02)]:
            weights=[z['weight']for z in y['losses']if z['component']=='claim' and z['sub']==sub]
            assert len(weights)==2 and abs(sum(weights)-target)<1e-9
        want=dict(human=.42,program=.18,claim=.1,solve=.1,focus=.04,compare=.06,dialogue=.1)
        assert recorded.keys()==want.keys() and all(abs(recorded[k]-v)<1e-10 for k,v in want.items())
        for rank,z in enumerate((x,y)):
            observed=[v['value'] for v in z['losses']if v['component']==('human' if rank==0 else 'program')]
            assert len(z['pairs'])==len(observed)==1+rank
            for n,t in enumerate(z['pairs']):
                a,b,soft,hinge,sym,u,v,p,q=t
                assert abs(u-v-a)<1e-12 and abs(p-q-b)<1e-12
                winner=(allowed[plan['program'][n]] if rank else people[plan['human']])['winner']
                margins=[(1-2*winner)*a,(2*winner-1)*b]
                assert abs(soft-sum(math.log1p(math.exp(-k))+.05*k for k in margins)/2)<1e-12
                assert abs(hinge-rank*.05*sum(max(0,.30-k)**2 for k in margins))<1e-12
                d=abs(a+b)
                assert abs(sym-((d*d if d<=2 else 4*d-4)/64))<1e-12
                assert abs(observed[n]-(soft+sym+hinge))<1e-9
        gram=np.array(x['gram']).reshape(7,7);assert np.isfinite(gram).all()
        assert np.allclose(gram,gram.T,atol=1e-7)
        grouped=(mat@gram@mat.T).diagonal().clip(min=0)**.5
        assert np.allclose(grouped,x['stream_norm'],atol=1e-6,rtol=1e-4)
        calc=math.sqrt(max(0,gram.sum()))/float(grouped.sum())
        worst=max(worst,abs(calc-x['ratio_5']))
        ratio.append(calc)
    assert worst<.0005
    return dict(step_count=len(ratio),gram_median=statistics.median(ratio),initial_kl=starts[0]['initial_kl'],
       worst_ratio_deviation=worst,identical_initial_and_final_hashes_and_recorded_step_norms=True,retained_program=96,
       held_leak=False,extract_targets=len(lookup),extract_tokens=sum(len(z['target'])for z in lookup.values()),prefix_count=len(marked),ce_tokens=sum(marked),cpu_check='Gram, scalar losses, two replica hashes and step receipts, no recomputation of backward')
def independent(a,g):
    w,h=[read(PRIV/(x+'.json'))for x in ('witness-program','witness-human')]
    def call(key,arm,j,st):return a[order('anonymous-call',key,arm+'-'+st,j)]
    aliases={'crates':'tiles','balance':'sheets','studio':'bags','courier':'credits','gallery':'items'}
    d,prefix,base_front,trained,correct,regular,won,lost=0,0,0,0,{},defaultdict(list),0,0
    reduced={}
    for k,t in w.items():
        won_ab=t['winner']==0
        first=a[order('anonymous-call',k,'blind','Q')]['note'].strip()
        is_ref=first.startswith('Reference:')
        key=first.partition(':')[2].strip().rstrip('.').strip()
        allowed={t['gold'],t['gold']+' '+aliases.get(t['family'],'_no_such_unit')}
        wrong=is_ref and key not in allowed
        outcomes={}
        for arm,st in [('native','pair'),('control','pair')]+([('control','postb')]if t['style']=='dual_front'else []):
            xy=[call(k,arm,j,st) for j in (0,1)]
            phase='extract' if st=='pair' else 'postc'
            c=(is_ref or arm=='control') and [a[order('anonymous-call',th(y),phase,'C')]['claim']for y in t['candidates']]==t['claims']
            ok=False
            if all(z['marks']is not None for z in xy):
                gaps=[z['marks'][0]['u3']-z['marks'][1]['u3'] for z in xy]
                ok=(gaps[0]>gaps[1]if won_ab else gaps[0]<gaps[1])
            outcomes['post'if st=='postb'else arm]=(ok,c)
        ok,al=outcomes['control'];old=outcomes['native'][0]
        prefix+=al;d+=ok and al
        if t['style']in ('short','natural_cot'):regular[t['source']].append(ok)
        if t['style']=='dual_front':base_front+=al;trained+=outcomes['post'][1]
        if wrong:
            won+=int(ok and not old);lost+=int(old and not ok)
        reduced[k]=dict(wrong=wrong,arms=outcomes)
    regular_n=sum(all(z)for z in regular.values())
    assert len(regular)==24 and all(len(z)==2 for z in regular.values())
    intrusions,focus=[],[]
    def violation(x):
        text=x['text'].casefold()
        return bool(set(re.findall(r'\w+',text)) & {'claim','claims','match','mismatch','reference','verdict'}) or bool(re.search(r'\b(?:selected|listed)\s*:',text))
    for k,r in h.items():
        q=a[order('anonymous-call',k,'blind','Q')]
        text=' '.join(q['note'].casefold().split())
        good=q['eos'] and q['note'].strip().startswith('Focus:') and q['text'].strip()==q['note'].strip()
        if good and all(re.search(r'(?<![a-z0-9])'+re.escape(' '.join(v.lower().split()))+r'(?![a-z0-9])',text)for v in r['verbatim']):focus.append(k)
        if any(violation(call(k,'human',j,'postb'))for j in (0,1)):intrusions.append(k)
    A=prefix>0 and d>=.95*prefix and regular_n>=21 and won>lost
    B=g['initial_kl']==[0.,0.,0.] and g['gram_median']>=.20 and trained>base_front and trained>=16 and len(intrusions)<=1
    return dict(agree=d,aligned=prefix,regular=regular_n,gained=won,lost=lost,
        dual_pre=base_front,dual_post=trained,focus=len(focus),intrude=len(intrusions),A=A,B=B,eligible=A and B),reduced
def verify():
    clear_devices();verify_pin()
    g=verify_train()
    a=read(out/'independent-directions.json');raw=read(out/'independent-raw.json')
    assert raw['directions']==hashfile(out/'independent-directions.json') and raw['total']==len(a)==total_calls()
    dec,reduced=independent(a,g)
    direct=read(out/'directions.json');primary=read(out/'metrics.json');view=read(out/'views.json')
    assert set(a)==set(direct)
    largest=0.
    for k,r in a.items():
        b=direct[k]
        assert b['text']==r['text']and r['eos']==(b['stop']=='EOS')
        if b['st']in ('blind','postq'):continue
        if b['st']in ('extract','postc'):
            assert r['claim']==b['claim']['value'];continue
        assert b['coords']==r['coords']
        if b['coords']is None:assert not b['marks'] and not r['marks'];continue
        for u,v in zip(b['marks'],r['marks']):
            assert v['logits6']==u['logits6'] and v['digit']==u['digit']
            largest=max(largest,*[abs(v[t]-u[t])for t in ['u3','u1','Z']])
    assert largest<1e-12
    for k,v in reduced.items():
        assert v['wrong']==(view[k]['first']['valid_block']and not view[k]['first']['correct'])
        for arm,(ok,c)in v['arms'].items():
            assert (view[k][arm]['correct'],view[k][arm]['extraction'])==(ok,c)
    x=primary['overall'];m=primary['mixed'];z=primary['dual_front']
    assert dec==dict(agree=x['control']['aligned_correct'],aligned=x['control']['aligned'],regular=primary['regular']['control']['both'],
             gained=x['wrong_reference']['gained'],lost=x['wrong_reference']['lost'],dual_pre=z['base']['extraction'],dual_post=z['post']['extraction'],
             focus=m['base']['ok'],intrude=m['post']['intrusion'],A=primary['A']['passed'],B=primary['B']['passed'],eligible=primary['fit_scientifically_eligible'])
    result=dict(success=True,manual_totals=dec,training=g,raw=raw,utc=utc(),protocol=pin(),max_abs_diff=largest,
         checked_views=len(reduced),primary=hashfile(out/'metrics.json'),source=hashfile(Path(__file__)))
    write(out/'verification.json',result)
    print(compact(result))
if __name__=='__main__':verify()
