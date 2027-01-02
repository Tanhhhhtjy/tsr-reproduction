"""CPU replay of anonymized evidence. Python 3.10+, no third-party dependencies."""
from pathlib import Path
import base64, collections, hashlib, json, lzma, math, os, runpy, statistics, struct

if not __debug__:
    raise RuntimeError('Checks require assertions enabled')
ROOT=Path(__file__).resolve().parents[1]
P=ROOT/'prep'
N=ROOT/'numfix'
read=lambda p:json.loads(p.read_bytes())
def records(p):
    buf=base64.b64decode(p.read_bytes().strip(),validate=True)
    return [json.loads(r) for r in lzma.decompress(buf).splitlines()]

def manifest():
    paths=set()
    for row in (ROOT/'SHA256SUMS').read_text().splitlines():
        h,name=row.split('  ',1)
        p=ROOT/name
        assert not p.is_symlink() and p.resolve().is_relative_to(ROOT)
        assert p not in paths and hashlib.sha256(p.read_bytes()).hexdigest()==h,name
        paths.add(p)
    assert paths=={p for p in ROOT.rglob('*') if p.is_file() and p!=ROOT/'SHA256SUMS' and '__pycache__' not in p.parts}
    return len(paths)

def supply():
    s=read(P/'SUPPLY_AND_INDEPENDENCE.json')
    assert s==read(N/'SUPPLY_AND_INDEPENDENCE.json') and s['passed']
    h=s['hs2']
    n=h['safe']['n']-h['v4r_hs2']-h['d5_hs2']-h['earlier_text_exclusions']
    assert n==h['frame']['n']==sum(h['frame']['by_char'].values())
    trace=read(P/'verification/connectivity.json')
    root={}
    def find(k):
        while k!=root.setdefault(k,k):
            root[k]=root[root[k]]
            k=root[k]
        return k
    removed=0
    cuts=[]
    previous=h['frame']['by_char']
    for kind in ('exact','J5','span128'):
        t=h['stages'][kind]
        step=[row for row in trace['edges'] if row[0]==kind]
        assert len(step)==t['links']
        for _,members,detail in step:
            assert len(members)>=2
            if kind=='J5':
                assert 5*detail[0]>=4*detail[1]>0
            elif kind=='span128':
                assert detail==128
            else:
                assert detail is None
            for k in members[1:]:
                root[find(k)]=find(members[0])
        # Frame membership is withheld. Audit its counts using independent margins.
        current=t['remaining_by_char']
        assert previous.keys()==current.keys() and all(previous[k]>=current[k] for k in previous)
        new=sum(previous[k]-current[k] for k in previous)
        cuts.append(new)
        n-=new
        removed+=new
        assert removed==t['removed'] and n==t['kept']==sum(current.values())
        previous=current
    sizes=sorted(collections.Counter(find(i) for i in root).values())
    assert sizes==trace['sizes'] and len(sizes)==s['independent']['components_rebuilt']
    assert previous==h['remaining']['by_char'] and n==h['remaining']['n']
    assert h['assay_fit_shared_components']==s['independent']['overlap']==0
    assert all(previous[k]>=640 and h['fit']['by_char'][k]==512 and h['assay']['by_char'][k]==128 for k in ('short','long'))
    assert sorted([h['fit']['n'],h['assay']['n']])==s['independent']['sealed_counts']==[256,1024]
    total=n-previous['equal']
    prog=s['program']
    rows=records(P/'verification/program.jsonl.xz.b64')
    assert len(rows)==len(set(r[3] for r in rows))==prog['n']==512
    assert all(r[2] for r in rows) and prog['validated_orders']==2*len(rows)
    assert prog['overlap_numeric']==prog['overlap_question']==0
    assert collections.Counter(x[1] for x in rows)==prog['counts']
    assert len(prog['by_family'])==8
    for family,splits in prog['by_family'].items():
        count=collections.Counter(r[1] for r in rows if r[0]==family)
        assert count==dict(strict=32,equivalent=16,identical=16)
        assert dict(**count,winner_A=16,winner_B=16)==splits
    return dict(strict=total,retained=previous,steps=cuts,links=len(trace['edges']),components=len(sizes),program=len(rows))

def prep():
    s=read(P/'SUMMARY.json')
    q=read(P/'verification/independent-precheck.json')
    ms=q['measurements']
    assert q['cpu_recount_agrees'] and len(ms)==2
    rows=[r for m in ms for r in m['smoke']['replay']]
    errs=[x['error_l2'] for x in rows]
    assert len(errs)==4 and errs==s['probe_replay']['grad_rel']
    assert all(r['max_derivative_diff']<1e-7 and r['abs_loss_gap']<=1e-6 for r in rows)
    assert all(m[k]['tie_delta']==0 for m in ms for k in ['base','zero'])
    mem=min(m['smoke']['peaks']['spare_gib'] for m in ms)
    assert (mem>=3.5)==s['training_memory_pass']
    eligible={}
    counts={}
    for variant in ('base','zero'):
        for t in ('T1','T2'):
            label=variant+'_'+t
            ok=[]
            for w in [1,2,4,8]:
                tests=[m[variant]['grid'][t+'_'+group][str(w)] for m in ms for group in ('equal','mixed')]
                verdict=[]
                for a in tests:
                    good=(a['memory']['spare_gib']>=3.5 and a['first']==8 and a['top']==16 and
                          a['quality']['du']<=.1 and a['quality']['dz']<=.1)
                    assert good==a['ok']
                    verdict.append(good)
                if all(verdict):
                    ok.append(w)
                counts[label+'_'+str(w)]=sum(a['top'] for a in tests)
            eligible[label]=ok if 1 in ok else []
    assert eligible==s['admissible_widths']
    failures=[k for k,v in eligible.items() if not v]
    if max(errs)>1e-5:
        failures.append('gradient replay relative L2 > 1e-5')
    assert sorted(failures)==sorted(s['primary_failures'])
    assert failures and not s['passed'] and s['official_fit_steps']==0 and s['result']=='STOP_GEMMA_PREP_NUMERICAL'
    return dict(result=s['result'],grad_rel=errs,spare=mem,widths=eligible,top_matches_out_of_64=counts)

DIGITS=[236771,236770,236778,236800,236812,236810]
def bf(v):
    bits=struct.unpack('>I',struct.pack('>f',v))[0]
    assert bits%65536==0
    raw=bits>>16
    return 32768-raw if raw>=32768 else raw

def utility(v):
    y=[math.exp((x-max(v))/3) for x in v]
    return sum(i*w for i,w in enumerate(y))/sum(y)

def numfix(cards,receipt):
    s=read(N/'SUMMARY.json')
    assert len(cards)==2
    gates=[]
    far=near=0
    rows=[]
    flips=collections.Counter()
    missing=[]
    for c in cards:
        train=c['training']
        trials=train['trials']
        g1=(train['min_spare']>=3.50 and len(trials)==2 and all(
            abs(t['loss']-t['loss_b'])<=1e-6 and t['delta']<=1e-5 and t['analytic']<=1e-7
            and t['full_norm']>0 for t in trials))
        gen=c['speeds']
        assert len(gen)==120 and len(c['groups'])==120
        invalid=[(t['variant'],t['run'],t['direction']) for t in gen if t['turn']==2 and not t['valid']]
        missing+=invalid
        assert len(c['replay'])==c['n_rows']
        valid_replays=all(r['top'] and r['du']<=1e-6 and r['dz']<=1e-6 and r['exact'] and
                          r['vector_sha_same'] for r in c['replay'])
        assert valid_replays and all(r['exact_sequence'] for r in c['groups'])
        assert len(c['identical'])==12 and all(t['value']==0 for t in c['identical'])
        g2=valid_replays and not invalid and len(c['replay'])==480
        values={}
        g3=True
        assert len(c['all_fixed'])==160
        for r in c['all_fixed']:
            rows.append(r)
            x,y=r['teacher_six'],r['kv_six']
            i,j=r['teacher_top'],r['kv_top']
            assert len(x)==len(y)==6
            gap=max(sorted(a)[-1]-sorted(a)[-2] for a in (x,y))
            top_ok=(i==j)
            if gap>.50:
                far+=1
            else:
                near+=1
                if not top_ok and i in DIGITS and j in DIGITS:
                    a,b=DIGITS.index(i),DIGITS.index(j)
                    top_ok=all(0<=v[k]-v[l]<=.50 and 0<=bf(v[k])-bf(v[l])<=2
                               for v,k,l in [(x,a,b),(y,b,a)])
            assert (gap<=.5)==r['near'] and top_ok==r['top_ok']
            a,b=utility(x),utility(y)
            assert abs(abs(a-b)-r['du64'])<1e-10 and abs(abs(a-b)-r['du'])<3e-6
            values[r['code'],r['wrapper'],r['repeat'],r['side'],r['score']]=(a,b)
            passed=top_ok and r['du']<=.15 and r['dz']<=.01
            assert passed==r['passed']
            g3 &= passed
        assert len(values)==160 and len(c['pairs'])==120
        g4=True
        for r in c['pairs']:
            code=r['code'],r['model'],r['rep']
            def d(side,p):
                return values[code+(side,'A')][p]-values[code+(side,'B')][p]
            for p,k in enumerate(['whole','kv']):
                score=(d('AB',p)-d('BA',p))/2 if r['side']=='D' else d(r['side'],p)
                assert abs(score-r[k+'64'])<1e-10 and abs(score-r[k])<4e-6
            band='clear' if max(abs(r['whole']),abs(r['kv']))>=.5 else 'subthreshold'
            reverse=r['whole']*r['kv']<0
            gate=not (band=='clear' and reverse)
            assert reverse==r['opposite'] and gate==r['passed']
            g4 &= gate
            typ='D' if r['side']=='D' else 'd'
            flips[typ,band,'n']+=1
            flips[typ,band,'opposite']+=int(reverse)
        assert c['gates']==[g1,g2,g3,g4]
        gates.append(c['gates'])
    combined={'G'+str(j+1):all(bit) for j,bit in enumerate(zip(*gates))}
    assert combined==s['gates']==receipt['gates'] and list(combined.values())==[True,False,True,True]
    assert s['result']=='STOP_GEMMA_NUMFIX' and s['total_steps_formal']==0
    assert len(missing)==len(s['g2']['missing_generated_T2'])==4
    assert {(t['prompt'],t['direction']) for t in s['g2']['missing_generated_T2']}=={('W1-05','BA')}
    assert all(s['g4']['all'][typ][band][k]==count for (typ,band,k),count in flips.items())
    assert far==s['g3']['all']['far_same']==s['g3']['all']['far'] and near==s['g3']['all']['near']
    maxima={k:max(r[k] for r in rows) for k in ['du','dz']}
    assert all(v==s['g3']['all'][k]['max'] for k,v in maxima.items())
    assert min(c['training']['min_spare'] for c in cards)==s['g1']['memory_min_gib']
    return dict(result=s['result'],gates=combined,rows=sum(c['n_rows'] for c in cards),
                t2_valid=160-len(missing),far=far,near=near,maxima=maxima,
                clear_flips={k:[flips[k,'clear','opposite'],flips[k,'clear','n']] for k in ['d','D']},
                small_D_flips=flips['D','subthreshold','opposite'])

def estimate(cards,check):
    mod=runpy.run_path(str(ROOT/'src/budget.py'))
    z=read(N/'verification/fit-budget.json')
    inputs,=records(N/'verification/lengths.jsonl.xz.b64')
    r=dict(cards=cards,collective=check['sync'])
    config=z['assumption']
    measured=mod['speeds'](r,config)
    assert measured==z['measured']
    results={}
    for k,mode in [('central','natural_s'),('at_cap','cap_s')]:
        t=mod['plan'](measured,inputs,config,r,mode)
        assert t==z[k],k
        results[k]=[t['segments'],t['planned_gpu_h'],[v['segments'] for v in t['by_phase'].values()]]
    return results

def main():
    n=manifest()
    cards=records(N/'verification/cards.jsonl.xz.b64')
    audit=read(N/'NUMFIX_CHECK.json')
    out=dict(payloads=n,supply=supply(),prep=prep(),numfix=numfix(cards,audit),
             budget=estimate(cards,audit))
    print(json.dumps(out,sort_keys=True,allow_nan=False))

if __name__=='__main__':
    main()
