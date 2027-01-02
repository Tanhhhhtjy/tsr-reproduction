"""Offline CPU verification with exact counts, paired intervals and two regressions.
All reads are relative to this directory. No model, original corpus or network required.
"""
from pathlib import Path
from collections import Counter
import hashlib, json, math, os, random, re, sys
import numpy as np

assert __debug__ and os.environ.get('CUDA_VISIBLE_DEVICES') == ''
assert os.environ.get('NVIDIA_VISIBLE_DEVICES') == 'void'
root = Path(__file__).resolve().parents[1]
def sha(b):
    return hashlib.sha256(b).hexdigest()
def digest(k):
    return sha((root/k).read_bytes())
def get(k):
    return json.loads((root/k).read_bytes())
def lines(k):
    return [json.loads(s) for s in (root/k).read_bytes().splitlines()]
def verify(x, y):
    np.testing.assert_allclose(x, y, rtol=1e-10, atol=1e-11)
def receipts():
    seen = {}
    for row in (root/'SHA256SUMS').read_text().splitlines():
        h, n = row.split('  ',1)
        path = root/n
        assert n not in seen and path.resolve().is_relative_to(root)
        assert not path.is_symlink() and digest(n) == h, n
        seen[n] = h
    assert set(seen) == set(str(q.relative_to(root)) for q in root.rglob('*')
                            if q.is_file() and '__pycache__' not in q.parts) - {'SHA256SUMS'}
    files = source['files']
    assert source['index_sha256'] == 'bca38f6e033b4757b152eb8908bcddd21710b9571e014448920e6a53c4819c0d'
    for k in source['identical']:
        assert files[k] == seen[k], k
    for f in ('protocol.json','freeze.json','SUMMARY.json','resource-ledger.json'):
        assert get(f)['source_sha256'] == files[f]
    assert freeze['protocol_sha256'] == protocol['source_sha256'] == summary['protocol_sha256']
    assert freeze['source_sha256'] == summary['freeze_sha256']
    for f in ('inputs/slots-6.jsonl','inputs/schedule-6.json'):
        assert seen[f] == freeze['files'][f]
    for f,h in summary['verified'].items():
        if f in files:
            assert files[f] == h
    assert summary['open'] == get('verification/open-stats.json')['judges']
    assert summary['training'] == get('verification/training.json')
    assert summary['judges'] == get('verification/judge.json')
    assert get('verification/report.json')['summary'] == files['SUMMARY.json']
    cont = get('verification/continuity.json')
    assert cont['incident'] == seen['recovery/incident.json'] == files['runtime/incidents/01/incident.json']
    assert cont['stage_integrity'] and cont['no_refit']
    assert cont['duplicate_answers'] == cont['duplicate_judgments'] == 0
    assert cont['raw']['student']['unique'] == 3200
    assert cont['consumed_grants'] == 2
    incident = get('recovery/incident.json')
    assert incident['judge_calls'] == 0 and incident['no_protocol_or_worker_change']
    assert cont['blind_plan'] == incident['recheck']['plan']
    assert cont['software'] == incident['frozen_bind']
    for j in judges:
        assert cont['raw'][j]['unique'] == summary['judges']['judges'][j]['valid'] == 1822
    ledger = get('resource-ledger.json')
    assert ledger['all_returned'] and ledger['external_api'] == 0 and ledger['n'] == 2
    assert all(0 < t['local_seconds'] <= 2100 and t['mem_available_min'] >= 220 for t in ledger['leases'])
    verify(sum(t['local_seconds'] for t in ledger['leases'])/1800,ledger['allocated_hours'])
    return len(seen)
def selection():
    original = lines('inputs/screen-338.jsonl')
    kept = lines('inputs/slots-6.jsonl')
    lengths = lines('inputs/lengths-6.jsonl')
    assert len(original) == len({s[0] for s in original}) == 338
    assert len(kept) == len(lengths) == 283
    tags, kept_slots, long_count, both = Counter(), [], 0, 0
    for uid, a, b, x, y, tag, same in original:
        assert re.fullmatch(r'qa[34]_[0-9]+',uid) and a != b and 0 <= min(a,b) <= max(a,b) < 7
        assert abs(x-y) <= 300 and same in (0,1)
        long_count += int(x>2350)
        if tag!='-':
            tags[tag]+=1
            both+=int(x>2350)
        elif x<=2350:
            kept_slots.append((uid, a, b, x, y, same))
    assert (long_count,both) == (27,3)
    assert tags == {'summary_head':15,'remind_head':13,'conf_head':1,'note_head':2}
    assert len(kept_slots) == 338-sum(tags.values())-long_count+both == 283
    assert sum(t[-1] for t in kept_slots) == 268
    w = ''
    for (u,i,j,x,y,_),row in zip(kept_slots, kept, strict=True):
        assert row['uid']==u and row['chars']==[x,y]
        assert row['left'][0]==row['right'][0] and row['left'][1]==i and row['right'][1]==j
        assert row['selector'][0]==row['selector'][1]>=.30 and row['hashes'][1]!=row['hashes'][2]
        w += f'{u}/{i}/{j}\n'
    fp = sha(w.encode())
    assert fp == '58228576c611921abd92fcedb96c734a9418c471f6f4db2a68aba7c94f85a8fa'
    assert fp == protocol['selection']['slot_fingerprint'] == summary['selection']['slot_fingerprint']
    ds = [r[3]-r[4] for r in kept_slots]
    assert (sum(v<0 for v in ds),sum(v>0 for v in ds),sum(ds)) == (94,189,19812)
    assert sum(u+v for _,u,v in lengths)==165790 and max(p+max(u,v)for p,u,v in lengths)==916
    plans = get('inputs/schedule-6.json')
    assert set(plans)=={'42','43'}
    for seed, batches in plans.items():
        order = list(range(283))
        random.Random(int(seed)).shuffle(order)
        expected = [[order[j:min(j+2,283)] for j in range(i,min(i+8,283),2)] for i in range(0,283,8)]
        assert len(batches)==36 and batches==expected and list(map(len,batches[-1]))==[2,1]
        r = summary['training']['models']['M2_mild_s'+seed]
        assert r['n']==283 and r['steps']==36 and r['input_answer_tokens']==165790
        assert abs(r['first']-math.log(2)) < 1e-4
    return fp
def read_columns():
    data = get('verification/paired-numeric.json')
    assert data['judges']==judges
    docs, groups = data['models'], data['vocabulary']
    sizes = data['constraint_counts']
    assert sum(sizes)==834 and len(sizes)==541
    names=['M1']+[tag+s for tag in ('A2s','C5s','M2_mild_s')for s in ('42','43')]
    assert sorted(names)==sorted(docs)
    op,iv,gs = [[{'models':{}} for _ in range(n)]for n in (459,541,600)]
    for m in names:
        open_rows, check_rows, math_rows = (docs[m][k] for k in ('open','ifeval','gsm8k'))
        assert (len(open_rows),len(check_rows),len(math_rows))==(459,541,600)
        for q,row in zip(op,open_rows,strict=True):
            x,end,blank,*scores = row
            assert x>=0 and end in (0,1) and blank in (0,1)
            obs = {'chars':x,'legal':x<=2500 and end==1 and blank==0}
            q['models'][m] = obs
            if m=='M1':
                assert not scores
                continue
            assert len(scores)==4
            base=q['models']['M1']
            for idx,j in enumerate(judges):
                l,r=scores[2*idx:2*idx+2]
                if l is None:
                    assert r is None and x==base['chars'] and obs['legal']==base['legal']
                    gap=0.
                else:
                    assert max(abs(l),abs(r))<=5.0
                    gap=math.fsum([l,r])*.5
                sign=int(gap>0)-int(gap<0)
                cap=sign if obs['legal'] and base['legal'] else int(obs['legal'])-int(base['legal'])
                obs[j]={'raw':sign,'cap':cap,'chars':x-base['chars'],'delta':gap}
        for q,k,n in zip(iv,check_rows,sizes,strict=True):
            assert 0<=k<=n and n>0
            q['models'][m]={'strict':int(k==n)}
        for q,codes in zip(gs,math_rows,strict=True):
            obs={}
            for field,index in zip(data['fields'],codes,strict=True):
                assert 0<=index<len(groups[field])
                obs[field]=groups[field][index]
            assert (obs['branch']=='parsed')==(obs['state']!='U')
            obs['exact']=int(obs['state']=='Y')
            obs['parsed']=int(obs['state']!='U')
            q['models'][m]=obs
        assert sum(check_rows)==summary['profile'][m]['constraints']
        assert sum(r['models'][m]['exact'] for r in gs)==summary['profile'][m]['exact']
        assert sum(r['models'][m]['parsed'] for r in gs)==summary['profile'][m]['readable']
    return op,iv,gs

def model(group,s):
    return ('M2_mild_s' if group=='Mild' else group+'s')+str(s)

def boot_bounds(dx):
    # Compress the two fixed seeds by question. Resample whole questions.
    n=len(dx)
    z=dx.mean(axis=1)
    rng=np.random.Generator(np.random.PCG64(20261231))
    samples=np.concatenate([z[rng.integers(0,n,(200,n))].mean(1) for _ in range(50)])
    return np.quantile(samples,[.025,.975])

def compare(op,iv,gs):
    limits=protocol['development']['thresholds']
    measures={'J-Raw':op,'J-PairCal':op,'over':op,'ifeval':iv,'parsed':gs,'exact':gs}
    assert limits==dict(zip(measures,[1139,1174,91,330,864,372]))
    total={}; groups={}; raw={}
    for group in ('A2','C5','Mild'):
        mat={}; plain={}
        for key,panel in measures.items():
            rows=[]; direct=[]
            for q in panel:
                seed=[q['models'][model(group,s)] for s in [42,43]]
                if key in judges:
                    rows.append([1+u[key]['cap']for u in seed])
                    direct.append([1+u[key]['raw']for u in seed])
                elif key=='over':
                    rows.append([int(u['chars']>2500)for u in seed])
                elif key=='ifeval':
                    rows.append([u['strict']for u in seed])
                else:
                    rows.append([u[key]for u in seed])
            mat[key]=np.array(rows,dtype=np.int64)
            if key in judges:
                plain[key]=np.array(direct)
            assert mat[key].sum(0).tolist()==summary['by_seed'][group][key]
        groups[group]=mat; raw[group]=plain
        total[group]={k:int(a.sum()) for k,a in mat.items()}
    assert total==summary['counts']==portable['totals']
    assert list(total['A2'].values()) == [1185,1229,205,332,575,223]
    assert list(total['C5'].values()) == [1044,1114,86,337,866,368]
    ok={};paired=0
    ref=get('verification/paired-detail.json')
    den=[2*len(v)*(2 if k in judges else 1)for k,v in measures.items()]
    assert den==protocol['development']['denominators']
    for k in measures:
        observed=total['Mild'][k]
        margin=(observed-limits[k])*(-1 if k=='over' else 1)
        assert margin==summary['gate_margins'][k]
        ok[k]=margin>=0
        for c in ('A2','C5'):
            label='Mild-vs-'+c
            xx=(groups['Mild'][k]-groups[c][k])/(2 if k in judges else 1)
            target=summary['paired'][label][k]
            assert target==portable['paired_pp'][label][k]
            verify(xx.mean()*100,target['pp'])
            ci=boot_bounds(xx)
            verify(ci*100,target['ci95_pp'])
            assert [int((xx>0).sum()),int((xx<0).sum()),int((xx==0).sum())]==[target[n] for n in ['plus','minus','stable']]
            if k in judges:
                expect=ref['judge'][k][label]['cap']
                dz=(raw['Mild'][k]-raw[c][k])*.5
                rr=ref['judge'][k][label]['raw']
                verify(dz.mean(),rr['point'])
                verify(boot_bounds(dz),rr['ci95'])
                shift=summary['transfers'][c+'-to-Mild'][k]
                verify((xx.mean()-dz.mean())*100,shift['cap_adjustment_pp'])
                verify(dz.mean()*100,shift['raw_pp'])
            else:
                item={'ifeval':'ifeval','over':'open_over','parsed':'gsm_read','exact':'gsm_correct'}[k]
                expect=ref['metrics'][label][item]
            verify(xx.mean(0),expect['seed_points']);verify(xx.mean(),expect['point']);verify(ci,expect['ci95'])
            paired+=1
    gates=[ok['J-Raw'] and ok['J-PairCal'],ok['over'],ok['ifeval'] and ok['parsed'] and ok['exact']]
    route='REVIEW_INDEPENDENT_VALIDATION_ONLY' if all(gates) else 'STOP_M2_MILD'
    ref=get('verification/integer-gates.json')
    assert ref['aggregated']==ref['from_rows']==total['Mild']
    decision=dict(values=total['Mild'],thresholds=limits,gates=gates,passed=ok,route=route)
    assert decision==ref['verdict']==summary['result']
    assert route==portable['route']==summary['route'] and gates==portable['groups']
    return decision,paired

def regression(op):
    # Bootstrap multiplicities are shared by both seeds, but regressions are refit per seed.
    n=len(op)
    cols=['raw_win','raw_net','cap_win','cap_net','mean_margin','residual','equal_length_intercept','mean_char_delta']
    checks=0
    for j in judges:
        for group in ('A2','C5','Mild'):
            ref=summary['open'][j][group+'-vs-M1']
            phis=[]
            for s in (42,43):
                rows=[q['models'][model(group,s)][j]for q in op]
                x,y,w,c=(np.asarray([v[k]for v in rows],float)for k in ('chars','delta','raw','cap'))
                phis.append(np.column_stack((w,c,y,x,x*y,x*x)))
            def fit(weights):
                # E[XY]/E[X²] is the slope through zero. Also fit with an intercept.
                w,c,y,x,xy,xx=(weights@np.hstack(phis)/n).reshape(-1,2,6).transpose(2,0,1)
                assert (xx>x*x).all()
                resid=y-x*xy/xx
                beta0=y-x*(xy-x*y)/(xx-x*x)
                return np.stack(((1+w)/2,w,(1+c)/2,c,y,resid,beta0,x),axis=2)
            rng=np.random.Generator(np.random.PCG64(20261231))
            sims=[]
            for _ in range(50):
                inds=rng.integers(0,n,(200,n))
                sims.append(fit(np.array([np.bincount(ids,minlength=n) for ids in inds])))
            all_stats=np.concatenate([fit(np.ones((1,n))),*sims])
            for s,arr in [('42',all_stats[:,0]),('43',all_stats[:,1]),('mean',all_stats.mean(axis=1))]:
                target=ref[s]['scores']
                assert set(target)==set(cols)
                for i,k in enumerate(cols):
                    est=target[k]
                    verify(arr[0,i],est['point'])
                    verify(np.quantile(arr[1:,i],[.025,.975]),est['ci95'])
                    verify(np.quantile(arr[1:,i],.05),est['lower95'])
                    assert est['identifiable_draws']==10000
                checks+=1
    return checks

def transfers(gs):
    reference=get('verification/transitions.json')['transitions']
    tables=0
    for old in ['A2','C5','M1']:
        key=old+'-to-Mild'
        pairs=[(q['models'][model(old,s) if old!='M1' else 'M1'],q['models'][model('Mild',s)])
               for q in gs for s in [42,43]]
        for field in ('state','branch','tail','last_block','narrow'):
            found=Counter(a[field]+' -> '+b[field] for a,b in pairs)
            assert found==reference[key]['all'][field]
            assert sum(found.values())==1200
            tables+=1
        for val,k in [('U','parsed_changes'),('W','within_parsed')]:
            plus=sum(a['state']==val and b['state']=='Y' for a,b in pairs)
            minus=sum(a['state']=='Y' and b['state']==val for a,b in pairs)
            assert summary['transfers'][key][k]=={'gained':plus,'lost':minus,'net':plus-minus}
    return tables

if __name__ == '__main__':
    protocol=get('protocol.json')
    source=get('source-hashes.json')
    freeze=get('freeze.json')
    summary=get('SUMMARY.json')
    portable=get('verification/portable-check.json')
    judges=['J-Raw','J-PairCal']
    manifest_count=receipts()
    witness=selection()
    op,iv,gs=read_columns()
    decision,paired=compare(op,iv,gs)
    fits=regression(op)
    matrices=transfers(gs)
    assert (paired,fits,matrices)==(12,18,15)
    print(json.dumps(dict(technical_check='PASS',manifest_entries=manifest_count,source_files=source['index_entries'],
        selection=dict(pairs=283,steps=[36,36],fingerprint=witness),panels=[len(op),len(iv),len(gs)],
        paired_intervals=paired,additional_raw_intervals=4,regression_blocks=fits,metrics_per_block=8,
        draws=10000,transition_tables=matrices,scientific_decision=decision),sort_keys=True,indent=2))
