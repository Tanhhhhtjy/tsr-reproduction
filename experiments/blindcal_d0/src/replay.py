"""Independent CPU verification of inputs and *all* emitted tokens, including the 576 draws.
No model or optimizer is loaded. Score digits are located again from output character spans.
"""
import sys,math,re,random,struct,itertools,ast
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from coordinates import check_B,check_blind,check_rope,independently_extract
from jobs import interface
import numpy as np
OUT=D/'tables'
def matrix(filepath):
    with filepath.open('rb')as fh:
        n=struct.unpack('<Q',fh.read(8))[0]
        ensure(n<32768)
        hdr=json.loads(fh.read(n))
        x=hdr['logits'];raw=fh.read()
    ensure(x['data_offsets']==[0,len(raw)] and x['shape'][1]==152064)
    if x['dtype']=='BF16':
        t=np.left_shift(np.frombuffer(raw,dtype='<u2').astype('<u4'),16).view('<f4')
    else:
        ensure(x['dtype']=='F32');t=np.frombuffer(raw,dtype='<f4')
    return t.reshape(x['shape'])
def offsets(ui,ids):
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
    def read(tau):
        p=[math.exp((v-max(six))/tau)for v in six]
        return math.fsum(i*q for i,q in enumerate(p))/math.fsum(p)
    all_z=np.exp(l.astype('f8')-max(six))
    return dict(u3=read(3),u1=read(1),digit=d-15,Z=float(np.sum(all_z[15:21])/np.sum(all_z)))
def verify_generation(yy,mat,seed):
    ensure(mat.shape==(len(yy),152064))
    ensure(np.isfinite(mat).all())
    if seed is None:
        ensure(np.array_equal(mat.argmax(1),yy),'greedy replay failure')
        return 1
    rng=random.Random(seed);closest=1
    for i,j in enumerate(yy):
        z=mat[i].astype('f8');w=np.exp((z-z.max())/.8)
        u=rng.random()*w.sum()
        begin=w[:j].sum()
        end=begin+w[j]
        ensure(begin-2e-11<=u<=end+2e-11,'sample inverse CDF')
        closest=min(closest,min(end-u,u-begin)/w.sum())
    return float(closest)
def call_maps(pg,hum):
    return {Q:{order('anonymous-call',v,'q',0):(v,0) for v in (*pg,*hum)},
        S:{order('anonymous-call',v,'q',j):(v,j)for v in pg for j in (1,2,3)},
        B:{order('anonymous-call',v,a,b):(v,a,b)for v in pg for a in ('native','control')for b in (0,1)}}
def independently_decode():
    clear_devices()
    protocol=verify_pin();ui=interface()
    pg=read(PRIV/'program.json');hum=read(PRIV/'human.json')
    q=read(PRIV/'questions.json')
    maps=call_maps(pg,hum);notes={};b_scores={};records={};first={};bodies={}
    resources={};replayed={};ab_slots={};seals={};receipts=Counter()
    for rank in [0,1]:
        for line in (D/'records'/f'rows-{rank}.jsonl').read_text().splitlines():
            x=json.loads(line);ensure(x['k']not in records)
            records[x['k']]=x
    ensure(len(records)==1568)
    closest=1.
    for stage in STAGES:
        seen=set();stats=Counter();byid=maps[stage]
        seal=read(D/'seals'/(stage+'.json'));seals[stage]=seal['wall']
        root=stage_dir(stage)
        ensure(hashfile(root/'manifest.json')==seal['manifest']and seal['protocol']==pin())
        ensure(seal['index']==hashfile(D/'seals'/(stage+'-index.json')))
        idx=read(D/'seals'/(stage+'-index.json'));ensure(set(idx)==set(byid))
        meta=read(root/'manifest.json')
        ensure(set(meta['batches'])==set(seal['receipts']))
        for ix,(gid,details)in enumerate(meta['batches'].items()):
            info=root/(gid+'.json')
            feed=read(info);path=D/'raw'/stage/gid
            h=hashfile(path/'receipt.json')
            data=read(path/'receipt.json')
            ensure(data['binding']==meta['protocol']==feed['protocol']==input_pin() and data['protocol']==pin())
            ensure(h==seal['receipts'][gid]and details['sha']==data['input']==hashfile(info))
            ensure(data['uuid']==UIDS[data['rank']] and data['stage']==stage and data['batch']==gid and data['adapter']is False)
            ensure(data['n']==len(feed['items'])==len(data['rows']))
            ensure([k for k,_ in feed['items']]==details['keys'])
            ensure(feed['cap']==(224 if stage==B else 256))
            check_rope(feed['items'],feed['cap'])
            top=max(len(x['ids'])for k,x in feed['items'])
            for key,t in feed['items']:
                ensure(key not in seen and key in byid);seen.add(key)
                z=data['rows'][key];tape=z['ids'];inf=byid[key];view=inf[0]
                ensure(z==records[key]['row']==idx[key]['row']and gid==idx[key]['batch']==records[key]['batch'] and records[key]['receipt']==h)
                ensure(t['seed']==z['seed']and z['layout']==t['sha']and z['outside_left_pad']==top-len(t['ids']))
                ensure(z['cap']==feed['cap']and z['attended']==sum(t['mask'])and z['physical']==len(t['ids']))
                ensure(len(tape)<=z['cap']and not set(END).intersection(tape[:-1]))
                ensure((z['stop']=='CAP'and len(tape)==z['cap']and tape[-1]not in END)or(z['stop']=='EOS'and tape[-1]in END))
                if stage in (Q,S):
                    check_blind(ui,t,q[view],inf[1],view)
                    ensure(z['temperature']==(0 if stage==Q else .8))
                    first[key]=ui.decode(eosfree(tape))
                    if stage==Q:notes[view]=independently_extract(ui,tape)
                else:
                    _,arm,swap=inf;r=pg[view]
                    ensure(z['temperature']==0)
                    ref=notes[view]if arm=='native'else ui.enc('Reference: '+r['gold'])
                    check_B(ui,t,r['question'],ref,*r['candidates'][::1-2*swap])
                    ensure(z['ref_digest']==idh(ref))
                    ab_slots[(view,swap,arm)]=(z['outside_left_pad'],t['slots'][1:],len(t['ids']))
                    bodies[key]=ui.decode(eosfree(tape))
                file=path/(key+'.safetensors')
                ensure(hashfile(file)==z['logits_sha256'])
                logits=matrix(file);closest=min(closest,verify_generation(tape,logits,z['seed']))
                if stage==B:
                    pts=offsets(ui,tape)
                    b_scores[key]=dict(points=pts,marks=[alt(logits[i],tape[i])for i in pts]if pts else None)
                del logits
                stats['n']+=1;stats['tokens']+=len(tape);stats['caps']+=z['stop']=='CAP';stats['bytes']+=file.stat().st_size
                receipts[f"{stage}/{data['rank']}"]+=1
            if ix%10==0:print(utc(),stage,ix,stats['n'],flush=True)
        ensure(set(byid)==seen and len(seen)==stats['n']==NREQ[stage])
        ensure(stats['tokens']==seal['tokens']and stats['caps']==seal['caps'])
        replayed[stage]=stats
    ensure(closest>1.e-11)
    ensure(all(ab_slots[k,j,'control']==ab_slots[k,j,'native']for k in pg for j in (0,1)))
    ensure(all(read_val['ids']==notes[k]for k,read_val in read(D/'seals/native-blocks.json').items()))
    ensure(seals[Q]<seals[S]<=read(D/'seals/before-comparison.json')['wall']<=read(D/'seals/pair-layout.json')['wall']<seals[B])
    write(OUT/'independent-raw.json',dict(derived=b_scores,blind_texts=first,pair_texts=bodies,stages=replayed,lanes=receipts,
        min_sampling_quantile_clearance=closest,all_ids_checked=True,digests_checked=1568,protocol=pin()))
    print('Logits, draws, coordinates, scores and receipt seals verified.',compact(replayed))

def verify_metrics():
    clear_devices();verify_pin()
    from scipy.stats import binomtest
    pg=read(PRIV/'program.json');hum=read(PRIV/'human.json')
    aux=read(OUT/'independent-raw.json');s=read(OUT/'primary-stats.json')
    primary=read(OUT/'primary-scores.json')
    pairs=read(OUT/'primary-view.json')
    ct=read(D/'seals/text-analysis.json')
    # Different numerical readout and direct physical-order reconstruction.
    dif=0.;coords=0;by_view={};maxdu=0
    for k,r in pg.items():
        by_view[k]={}
        for a in ('native','control'):
            ds=[]
            for j in (0,1):
                uid=order('anonymous-call',k,a,j);row=aux['derived'][uid];v=primary[uid]
                ensure(row['points']==v['offsets']and v['output']==aux['pair_texts'][uid])
                if row['points']is not None:
                    for m,w in zip(row['marks'],v['marks']):
                        for field in ('u1','u3','Z','digit'):
                            dif=max(dif,abs(m[field]-w[field]))
                        coords+=1
                    ds.append((row['marks'][0]['u3']-row['marks'][1]['u3'])*(1-2*j))
            pp=pairs[k][a]
            if len(ds)==2:
                raw=sum(ds)/2
                maxdu=max(maxdu,abs(raw-pp['gap']))
                right=raw*(1-2*r['winner'])>0;flip=ds[0]*ds[1]<0
                ensure(right==pp['correct']and flip==pp['flip'])
            else:
                ensure(pp['gap']is None)
                right=False;flip=False
            by_view[k][a]=(right,flip)
    ensure(max(dif,maxdu)<1.e-12)
    results={};armss=['native','control']
    for key in ('all','legacy','proxy',*OLD,*PROXY,*STYLES):
        roots=defaultdict(list);kept=Counter()
        for k,r in pg.items():
            if key not in ('all','legacy'if r['family']in OLD else 'proxy',r['style'],r['family']):continue
            roots[r['source']].append(k)
            for a in armss:
                ok,f=by_view[k][a]
                z=[primary[order('anonymous-call',k,a,j)]['claims']for j in [0,1]]
                faith=all(v['reason']=='ok'for v in z)
                if faith:ensure(all(x['identified']==r['claims'][::1-2*n]and x['derived']==r['gold'] for n,x in enumerate(z)))
                ensure(faith==pairs[k][a]['faithful'])
                kept[a+'/ok']+=ok
                kept[a+'/retained']+=(f or not ok)and faith
                kept[a+'/hard']+=f or not ok
                kept[a+'/reverse']+=f
        mat=Counter()
        for sid,twins in roots.items():
            ensure(len(twins)==2)
            right=[int(all(by_view[k][a][0]for k in twins))for a in armss]
            mat[''.join(map(str,right))]+=1
        m=s['metrics'][key]
        for i,a in enumerate(armss):
            z=m[a]
            ensure(z['both']==sum(n for qr,n in mat.items()if qr[i]=='1')and z['one']==kept[a+'/ok'])
            ensure(z['hard']==kept[a+'/hard']and z['hard_keep']==kept[a+'/retained']and z['flips']==kept[a+'/reverse'])
        gain=mat['01'];loss=mat['10']
        pv=binomtest(gain,gain+loss,.5,alternative='greater').pvalue if gain+loss else 1.
        ensure(abs(pv-m['exact_one_sided'])<1e-13 and (m['gained'],m['lost'])==(gain,loss))
        results[key]=dict(cross=mat,counts=kept,p=float(pv))
    # Independent training key check and text-to-truth binding for every accepted CE example.
    available=set()
    for k,v in pg.items():
        earliest=None
        for j in range(4):
            call=order('anonymous-call',k,'q',j)
            rr=ct['typed'][call];text=aux['blind_texts'][call]
            ensure(rr['text']==text and rr['checked']==(rr['reason']=='ok'))
            if not rr['checked']:continue
            ensure(rr['work']=='ok'and rr['block']['eos']and rr['correct']and rr['block']['value'].split()[0].rstrip('.')==v['gold'])
            if earliest is None:earliest=call
        ensure(earliest==ct['chosen'].get(k))
        if earliest:available.add(k)
    for k,v in hum.items():ensure(aux['blind_texts'][order('anonymous-call',k,'q',0)]==ct['human'][k]['text'])
    ct_source=Counter(pg[k]['source']for k in available)
    yields={}
    for f in (*OLD,*PROXY):
        yields[f]=sum(ct_source[n]==2 for n in set(v['source']for v in pg.values()if v['family']==f))
        ensure(yields[f]==s['supply'][f]['anytime_both'][-1])
    flags=[json.loads(t)for t in (D/'review/votes.jsonl').read_text().splitlines()]
    base=results['all'];proxy=results['proxy']['cross'];c=base['cross']
    b1=(c['01']+c['11']>=84 and proxy['01']+proxy['11']>=21 and
        ((c['10']+c['11']>=84 and proxy['10']+proxy['11']>=21) or (c['01']>c['10']and base['p']<=.05)))
    b2=(sum(yields[f]for f in OLD)>=54 and min(yields[f]for f in OLD)>=4 and len(flags)==32 and
        not any(x['critical']for x in flags)and all(sum(1 for row in ct['human'].values() if row['classification']==v and row['ok'])>=14 for v in ('open','mixed')))
    n=base['counts']['native/hard']
    b3=bool(n>=12 and base['counts']['native/retained']>=math.ceil(n/2))
    ensure([b1,b2,b3]==[s[g]['passed']for g in ['G1','G2','G3']])
    out=dict(utc=utc(),protocol=pin(),stages=aux['stages'],replayed_calls=sum(s['n']for s in aux['stages'].values()),
        scores=coords,max_score_abs_diff=dif,max_gap_abs_diff=maxdu,agreement=True,ceilings=yields,
        by_group=results,thresholds=[b1,b2,b3],review_archive=hashfile(D/'review/votes.jsonl'),
        seals={p.name:hashfile(p)for p in (D/'seals').glob('*.json')},
        statistics={n:hashfile(OUT/n)for n in ['independent-raw.json','primary-scores.json','primary-view.json','primary-stats.json']},
        scope='independent tensor binary reader, candidate-blind layout reconstruction, every greedy and sampled token, marker positions, margins, transitions and cutoffs; semantic grammar shared, scorer checks accepted claims against separate slot labels, external-to-scorer blinded trajectory review')
    write(OUT/'verification.json',out)
    print('independent replay',out['replayed_calls'],out['max_score_abs_diff'],out['thresholds'])
if __name__=='__main__':
    if sys.argv[1:]==['--metrics']:verify_metrics()
    elif sys.argv[1:]==['--decode']:independently_decode()
    else:raise ValueError('--decode or --metrics')
