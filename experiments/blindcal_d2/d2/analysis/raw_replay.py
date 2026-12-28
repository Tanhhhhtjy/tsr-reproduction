"""Independent CPU decoder: byte offsets from safetensors header and scalar softmax, every greedy argmax."""
from pathlib import Path
import sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parent.parent/'src'))
from base import *
import re,struct,math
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
def reparse(path,tape,sha256,coord):
    h=hashlib.sha256();n=len(tape)
    result=[]
    with path.open('rb')as fp:
        prefix=fp.read(8);h.update(prefix);head,=struct.unpack('<Q',prefix)
        assert head<32768
        data=fp.read(head);h.update(data)
        spec=json.loads(data)['logits']
        assert spec['dtype']in ('BF16','F32') and spec['shape']==[n,152064]
        size=152064*(2 if spec['dtype']=='BF16'else 4)
        assert spec['data_offsets']==[0,size*n]
        for start in range(0,n,12):
            end=min(start+12,n);s=fp.read((end-start)*size)
            h.update(s)
            if spec['dtype']=='BF16':
                a=(np.frombuffer(s,dtype='<u2').astype('<u4')<<16).view('<f4')
            else:a=np.frombuffer(s,dtype='<f4')
            a=a.reshape(end-start,152064)
            assert np.isfinite(a).all() and np.array_equal(a.argmax(1),tape[start:end])
            if coord:
                for ix in coord:
                    if start<=ix<end:result.append(alt(a[ix-start],tape[ix]))
        assert not fp.read(1)
    assert h.hexdigest()==sha256
    return result or None
def names():
    w,h,tr,hp=jobs.corpus()
    q={};o={}
    for k,z in {**w,**h,**tr,**hp}.items():
        q[job_id(k,'blind','Q')]=(k,z)
        if k in h:q[job_id(k,'postq','Q')]=(k,z)
        for j in (0,1):
            if k in w:
                for arm in ['native','control']:o[job_id(k,arm+'-pair',j)]=(k,z,arm,j)
                if z['style']=='dual_front':o[job_id(k,'control-postb',j)]=(k,z,'control',j)
            if k in h or k in hp:o[job_id(k,'human-pair',j)]=(k,z,'human',j)
            if k in h:o[job_id(k,'human-postb',j)]=(k,z,'human',j)
    assert len(q)==272 and len(o)==592
    return q,o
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
def ctable(phase,notes):
    w,h,_,p=jobs.corpus();cache={}
    if phase==C:h={**h,**p}
    for k,r in {**w,**h}.items():
        if phase==V and k in w and r['style']!='dual_front':continue
        if k in h and notes[Q if phase==C else T,k]['kind']!='Reference':continue
        for text in r['candidates']:
            key=job_id(th(text),phase,'C')
            assert cache.setdefault(key,text)==text
    return cache
def replay():
    clear_devices();verify_pin()
    q,o=names();ui=jobs.interface()
    out=D/'tables';cc={};marks={};notes={};claims={};by={};counts=Counter();n_bytes=0
    for st in STAGES:
        if '--follow' in sys.argv:
            while not (D/'seals'/(st+'.json')).exists():
                if read(D/'progress.json')['status']in ('BLOCKED','INCOMPLETE')or (D/'devices/return.json').exists():raise RuntimeError('missing seal '+st)
                time.sleep(4)
        if st in (C,V):cc.update(ctable(st,notes))
        for r in (0,1):
            for ln in (D/'records'/f'rows-{r}.jsonl').read_bytes().splitlines():
                try:ob=json.loads(ln)
                except ValueError:continue
                if ob['stage']!=st:continue
                assert ob['k'] not in by
                by[ob['k']]=ob
        idx=read(D/'seals'/(st+'-index.json'));seal=read(D/'seals'/(st+'.json'))
        assert seal['protocol']==pin()and seal['index']==hashfile(D/'seals'/(st+'-index.json'))
        path=stage_dir(st);manifest=read(path/'manifest.json')
        assert seal['manifest']==hashfile(path/'manifest.json')
        assert seal['receipts'].keys()==manifest['batches'].keys()
        for g,b in manifest['batches'].items():
            root=D/'raw'/st/g;rp=root/'receipt.json'
            rec=read(rp);sig=hashfile(rp)
            inp=read(path/(g+'.json'))
            assert inp['protocol']==rec['binding']==input_pin()
            assert rec['protocol']==pin()and rec['input']==b['sha']==hashfile(path/(g+'.json'))
            assert sig==seal['receipts'][g]
            assert rec['stage']==st and rec['batch']==g and sorted(rec['rows'])==sorted(b['keys'])
            assert rec['uuid']==UIDS[rec['rank']] and rec['adapter']==(st in [T,V,U])
            assert rec['adapter_digest']==(read(D/'training'/('done-'+str(rec['rank'])+'.json'))['final'] if st in [T,V,U] else None)
            cap=256 if st in (Q,T)else 64 if st in (C,V) else 128 if len(inp["items"][0][1]["slots"])==5 else 224
            assert cap==inp['cap']
            coordinates.check_rope(inp['items'],cap)
            top=max(len(t['ids']) for key,t in inp['items'])
            for key,t in inp['items']:
                assert key not in marks
                row=rec['rows'][key]
                assert idx[key]['row']==row==by[key]['row']and sig==by[key]['receipt'] and g==by[key]['batch']==idx[key]['batch']
                assert row['layout']==t['sha'] and row['seed']is None and t['seed']is None and row['temperature']==0
                assert row['attended']==sum(t['mask']) and row['physical']==len(t['ids'])and row['outside_left_pad']+row['physical']==top
                ids=row['ids'];n=len(ids)
                assert not set(ids[:-1])&set(END)and row['cap']==cap and 0<n<=cap and ((ids[-1]in END and row['stop']=='EOS')or (ids[-1]not in END and n==cap and row['stop']=='CAP'))
                note=None;off=None;claim=None
                if key in q:
                    assert st in (Q,T)
                    k,z=q[key]
                    coordinates.check_blind(ui,t,z['question'],0,k)
                    note=coordinates.independently_extract(ui,ids)
                    kind=ui.decode(note).strip().partition(':')[0] or 'none'
                    value=span(ui,note,'Reference',128) if kind=='Reference'else note
                    assert kind in ('Reference','Focus','none') and value is not None
                    notes[st,k]=dict(kind=kind,ids=value)
                elif key in cc:
                    assert st in (C,V)
                    coordinates.check_extract(ui,t,cc[key])
                    data=span(ui,eosfree(ids),'Claim',32)or ui.enc(' NONE')
                    claims[key]=data;claim=ui.decode(data).strip()
                else:
                    assert st in (B,U)
                    k,z,arm,j=o[key]
                    answers=z['candidates'][::1-2*j]
                    if arm=='control':
                        prior=span(ui,ui.enc('Reference: '+z['gold']),'Reference',128)
                        obj=True
                    else:
                        h=notes[Q if st==B else T,k];obj=h['kind']=='Reference';prior=h['ids']
                    a=[claims[job_id(th(y),C if st==B else V,'C')]for y in answers] if obj else None
                    assert row['ref_digest']==idh(prior)
                    assert t['kind']==('B_obj'if obj else 'B_open')
                    coordinates.check_B(ui,t,z['question'],prior,*answers,a)
                    off=offset(ui,ids)
                file=root/(key+'.safetensors')
                vals=reparse(file,ids,row['logits_sha256'],off)
                counts[st]+=1;counts['tokens']+=n;n_bytes+=file.stat().st_size
                marks[key]=dict(claim=claim,coords=off,marks=vals,text=ui.decode(eosfree(ids)),eos=row['stop']=='EOS',
                             note=ui.decode(note)if key in q else None,raw=row['logits_sha256'])
        assert counts[st]==count(st)
        print(st,counts[st],counts['tokens'],n_bytes,flush=True)
    assert by.keys()==marks.keys()==q.keys()|o.keys()|cc.keys() and len(marks)==total_calls()
    write(out/'independent-directions.json',marks)
    write(out/'independent-raw.json',dict(total=len(marks),bytes=n_bytes,counts=counts,protocol=pin(),all_argmax=True,
        bindings=True,source=hashfile(Path(__file__)),directions=hashfile(out/'independent-directions.json')))
if __name__=='__main__':replay()
