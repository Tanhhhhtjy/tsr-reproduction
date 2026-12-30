"""CPU-only descriptive readback of the stopped G1. No sampling or model inference."""
from pathlib import Path
import re,math,sys,os
from collections import Counter,defaultdict
A=Path(__file__).resolve().parent
sys.path.insert(0,str(A.parent/'src'))
from base import *
import jobs
def math_answer(q,f):
    nums=[int(x)for x in re.findall(r'\d+',q)]
    a={}
    if f=='courier':
        rate,minval,*scan=nums;ok=[x for x in scan if x%2 and x>minval]
        assert len(scan)==6
        gold=rate*len(ok);a.update(eligible=len(ok),rate=rate)
    elif f in ('net_packs','studio'):
        a0,b,c=nums; spare=2 if f=='studio'else 0
        n=a0+b if spare else a0-b
        x,rest=divmod(n,c)
        gold=x+(rest>0)+spare
        a.update(exact=rest==0,q=x,r=rest,den=c)
    elif f=='quorum4':
        x,y,r,s=nums
        tags=re.findall(r'tag (\w+)',q)
        count=sum([r>x,'Relay: active.'in q,'Hatch: sealed.'in q,s>y])
        gold=tags[int(count<3)];a.update(qualified=count)
    elif f=='odd3':
        _,_,switches=q.partition('Switch P ')
        bits=re.findall(r'is (on|off)',switches);assert len(bits)==3
        tags=re.findall('tag ([A-Z][a-z]+)',q)
        gold=tags[int(bits.count('on')%2==0)]
    else:
        assert f=='unless_mutex';x,y=nums
        first,other=re.findall(r'(?:issues|forces) (\w+)',q)
        hi=y>x;on='Pump: on.'in q;lock='Interlock: armed.'in q
        override=hi and on and lock
        gold=first if (hi or on)and not override else other
        a.update(hi=hi,on=on,armed=lock,override=override)
    return str(gold),a
def run():
    clear_devices();verify_pin()
    verdict=read(D/'summary.json')
    assert verdict['route']=='STOP_D5'and not verdict['disposable_steps']and not verdict['formal_at_decision']
    assert not any((D/'training/steps').glob('*'))and not any((FIT/'v5/run/training/formal/steps').glob('*'))
    assert not list((D/'grants').glob('0[2-6]-*.json'))
    assert not list((FIT/'v5/run/segments').glob('[0-9][0-9]'))
    ui=jobs.interface();w=jobs.corpus()[0];z=read(D/'seals/blind-notes.json')
    tapes=read(A/'raw-blind.json')
    groups=defaultdict(list);error=[];counts=Counter();details=[];buckets=defaultdict(Counter);quote={}
    for k,r in w.items():
        f=r['family'];gold,v=math_answer(r['question'],f);assert gold==r['gold']
        raw=tapes[jobs.qid(k)]
        assert raw['route']=='Reference' and raw['tape'][-1] in END
        text=ui.decode(eosfree(raw['tape'])).strip()
        line=text.splitlines()[-1]
        result=re.fullmatch(r'Reference:\s*(\w+)',line).group(1)
        assert result==z[k]['value']
        correct=result==gold
        row=dict(view=k,family=f,version=r['variant'],source=r['source'],route=raw['route'],credit=int(correct),
                  answer_digest=th(text),gold_digest=th(gold),observed_digest=th(result))
        groups[r['source']].append((f,gold,result))
        if f=='courier':buckets[f]['true_count_'+str(v['eligible'])]+=1
        elif f in ('net_packs','studio'):buckets[f]['divisible'if v['exact']else'remainder']+=1
        elif f=='unless_mutex':buckets[f]['armed'if v['armed']else'bypassed']+=1
        if not correct:
            explanation=None
            if f=='courier':
                assert int(result)==3*v['rate']and v['eligible']==2 and 'Qualifying count = 3'in text
                explanation='three_not_two'
            elif f in ('net_packs','studio'):
                assert int(result)==int(gold)+1
                explanation='one_extra_divisible'if v['exact']else'one_extra_remainder'
                if not v['exact']:
                    assert f=='studio'
                    test=re.search(r'Check q = (\d+)',text)
                    assert int(test[1])==v['q']+1
                    assert str(v['q']*v['den'])in text
            elif f=='unless_mutex':
                assert v['armed']
                explanation='misapply_exception'if v['override']else'one_true_no_exception'
            assert explanation
            row.update(error=explanation)
            counts[explanation]+=1;error.append(k)
        else:row['error']=None
        details.append(row)
    assert len(groups)==48 and all(len(s)==2 and s[0][1]!=s[1][1]for s in groups.values())
    stats=Counter();per=defaultdict(Counter)
    for rows in groups.values():
        f=rows[0][0];n=sum(a==b for name,a,b in rows)
        same=len({t for _,_,t in rows})==1
        stats['both' if n==2 else 'single'if n else'none']+=1
        stats['same_prediction']+=same
        per[f]['double']+=int(n==2);per[f]['views']+=n;per[f]['same_prediction']+=same
    b=verdict['estimates']['base_Q']
    assert b['views']==sum(t['credit']for t in details) and b['both']==stats['both']
    assert all(t['double']==b['family'][f]['double'] and t['views']==b['family'][f]['views']for f,t in per.items())
    assert len(error)==13 and set(per)==set(b['family'])
    write(A/'G1-private-readback.json',details)
    return dict(source_counts=stats,by_family=per,view_errors=counts,denominators=buckets,
        all_routes_reference=True,n=96,total_correct=b['views'],measured_steps=0,affects_gate=False,
        private_details=hashfile(A/'G1-private-readback.json'),verified=hashfile(A/'verified.json'),summary=hashfile(D/'summary.json'))
if __name__=='__main__':
    obj=run();write(A/'g1-breakdown.json',obj);print(compact(obj))
