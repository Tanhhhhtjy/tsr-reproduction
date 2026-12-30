"""Independent scalar readout and offset parser reused from the D2 audit. Full raw bytes are replayed separately."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import re,math
import numpy as np
import coordinates,jobs
def offset(ui,ids):
    y=eosfree(ids);s=ui.decode(y)
    v=list(re.finditer(r'(?<!\w)Score (A|B):',s))
    if len(v)!=2 or v[0].group(1)+v[1].group(1)!='AB':return None
    result=[]
    for m in v:
        k=m.end()
        while k<len(s)and s[k] in '\t ':k+=1
        if k>=len(s)or s[k]not in '012345':return None
        tail=s[k+1:]
        if tail and not tail[0].isspace() and not (tail[0] in '.,;:!?)' and (len(tail)==1 or not tail[1].isdecimal())):return None
        match=[i for i,t in enumerate(y)if t==int(s[k])+15 and ui.decode(y[:i])==s[:k]and ui.decode(y[:i+1])==s[:k+1]]
        if len(match)!=1:return None
        result.append(match[0])
    return result
def alt(l,d):
    six=[float(z)for z in l[15:21]]
    ensure(l.argmax()==d and d in range(15,21))
    def calc(tau):
        p=[math.exp((v-max(six))/tau)for v in six]
        return math.fsum(i*q for i,q in enumerate(p))/math.fsum(p)
    denom=np.exp(l.astype('f8')-max(six))
    return dict(u3=calc(3),u1=calc(1),digit=d-15,Z=float(np.sum(denom[15:21])/np.sum(denom)),logits6=six)
def span(ui,tape,label,width):
    text=ui.decode(tape)
    k=[i for i,s in enumerate(text.split('\n')) if s.lstrip(' \t').startswith(label+':')]
    if len(k)!=1:return None
    parts=text.split('\n')
    if any(line.strip()for line in parts[k[0]+1:]):return None
    left,_,right=parts[k[0]].partition(':')
    if not right.strip()or '\r'in right.strip():return None
    prefix='\n'.join(parts[:k[0]]+[left+':'])
    cuts=[i for i in range(len(tape))if ui.decode(tape[:i])==prefix]
    if not cuts:return None
    start=cuts[-1]
    for end in range(len(tape),start,-1):
        if ui.decode(tape[end:]).strip():break
        t=tape[start:end]
        if len(t)<=width and ui.decode(t).strip()==right.strip()and not any(x in ui.special or x>=ui.vocab_len for x in t):
            return t
    return None
from audit_sampling import replay,restore
import native
def readout(ui,ids,mat):
    hit=offset(ui,ids)
    direct=ui.coordinates('B',ids)
    assert (hit is None)==(direct is None)
    if hit is None:return dict(valid=False)
    assert hit==list(direct)
    primary=[];independent=[]
    for i in hit:
        r=restore(mat[i])
        independent.append(alt(r,ids[i]))
        primary.append(layout.entry(ids[i],r))
        assert primary[-1]['digit']==independent[-1]['digit']
        for col in ('u1','u3','Z'):
            assert abs(independent[-1][col]-primary[-1][col])<2.e-13
    return dict(valid=True,coord=hit,scores=primary,scalar=independent)
def incremental(ui,stage,k,item,row,mat):
    assert row['seed']is None and row['temperature']==0.0 and row['rope']=='absolute_physical_zero_based'
    assert item['ref_digest']==row['ref_digest'] and row['outside_left_pad']==0
    ids=row['ids'];tape=eosfree(ids);end=ids[-1]in END
    if stage in (Q,T):
        tag=layout.note(ui,ids)
        expected=coordinates.independently_extract(ui,ids)
        assert tag['ids']==expected
        if tag['kind']=='Reference':
            assert tag['value_ids']==span(ui,tape,'Reference',128)
        fields=dict(route=tag['kind'],reason=tag['reason'],note=idh(tag))
    elif stage in (C,V):
        it=layout.take_claim(ui,ids)
        expected=span(ui,tape,'Claim',32)
        assert (expected or ui.enc(' NONE'))==it['ids'] and bool(expected)==it['valid']
        fields=dict(valid=it['valid'],formatted=it['formatted'],claim=idh(it))
    elif stage in (B,U):
        fields=readout(ui,ids,mat)
        fields.update(route=item['kind'],ref=item['ref_digest'])
    else:raise ValueError(stage)
    return dict(**fields,ids=idh(ids),stop=row['stop'],layout=item['sha'],tokens=len(ids),full_argmax=True)
def replay_stage(stage):
    prereq()
    ui=jobs.interface()
    file=RUN/'seals'/(stage+'.json')
    info=read(file)
    probe=RUN/'audit'/(stage+'.json')
    if probe.exists():
        rec=read(probe)
        assert rec['seal']==hashfile(file)and rec['module_sha']==hashfile(__file__)and rec['tokens']==sum(len(e['row']['ids'])for e in info['rows'].values())
        return rec
    data,summary=replay(stage,lambda k,x,y,m:incremental(ui,stage.split('-')[-1],k,x,y,m))
    for gid,h in info['batches'].items():
        gp=RUN/'raw'/stage/gid
        batch=check_frozen(gp/'receipt.json',h)
        assert batch['adapter']==(stage in (T,V,U))
        assert batch['backend']=='flash-packed-bf16' and batch['model']=='Qwen2.5-14B-Instruct'
        if batch['adapter']:
            assert batch['adapter_digest']==read(RUN/'training/formal/done-0.json')['last']
        else:assert batch['adapter_digest']is None
    table=RUN/'audit'/(stage+'-directions.json')
    write(table,data)
    check=dict(**summary,stop=Counter(a['stop'] for a in data.values()),reader=hashfile(HERE_F/'audit_sampling.py'),
        module_sha=hashfile(__file__),routes=Counter(a.get('route','Claim') for a in data.values()),
        scores_or_claim_valid=sum(v.get('valid',False)for v in data.values()),per_direction=hashfile(table))
    write(probe,check)
    return check
if __name__=='__main__':
    for st in sys.argv[1:]:print(compact(replay_stage(st)),flush=True)
