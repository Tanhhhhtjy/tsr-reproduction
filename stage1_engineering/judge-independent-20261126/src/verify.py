"""Independent direction scoring with historical prompt pins. No optimizer or API."""
import math,sys,statistics
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from validation import boot_paired
from common import turns

def shape(r):
    x,y=r['orders'];assert not x['flip'] and y['flip']
    odds=[o['a']-o['b'] for o in (x,y)]
    assert r['logits']==[v[k] for v in (x,y) for k in ('a','b')]
    for o in (x,y):
        z=sum(math.exp(o[k]-o['log_normalizer']) for k in ('a','b'))
        assert min(1.00001,z)==z and abs(z-o['z_ab'])<1e-12 and math.isfinite(z)
    m=(odds[0]-odds[1])/2
    return (1 if m>0 else 2 if m<0 else 0),odds[0]*odds[1]<0,odds
def fetch(stage,arm,uid):
    manifest=read(OUT/'checks'/f'{stage}-{arm}.json')
    path=OUT/'raw'/stage/arm/(uid+'.json');pin(path,manifest['records'][uid]);return read(path)
def verify0():
    lock=read(OUT/'checks/readout-lock.json');results={}
    from safetensors import safe_open
    import numpy as np
    for arm in ('B0','L','PL'):
        refs={}
        for row in lock['reference_rows']:
            r=fetch('instrument',arm,'ref-'+str(row));shape(r)
            path={'B0':FORM/'public/B0','L':WORK/'formal/runs/L/public','PL':WORK/'phase3/runs/PL/public'}[arm]/f'{row}.json'
            pin(path,r['baseline_receipt']);orig=read(path)
            refs[row]=r['original_readout_exact'] and orig['logits']==r['logits'] and orig['orders']==r['orders']
        controls=[]
        for j,c in enumerate(lock['controls']):
            r=fetch('instrument',arm,f'control-{j+1}');pred,agree,odds=shape(r)
            path=OUT/r['repeat_full_vocab'];pin(path,r['vector_sha256'])
            with safe_open(str(path),framework='pt',device='cpu') as f:
                for direction,o in zip(('AB','BA'),r['orders']):
                    v=f.get_tensor(direction).double().numpy();peak=v.max()
                    assert len(v)==128256 and [v[32],v[33]]==[o['a'],o['b']]
                    assert abs(peak+math.log(float(np.exp(v-peak).sum()))-o['log_normalizer'])<1e-5
            s=1 if c['correct']=='A' else -1
            controls.append(dict(id=j+1,expected=c['correct'],odds=odds,strict_both_correct=s*odds[0]>0 and s*odds[1]<0,
                                 z=[o['z_ab'] for o in r['orders']]))
        results[arm]=dict(reference_exact=all(refs.values()),reference_rows=refs,mechanical_both=sum(x['strict_both_correct'] for x in controls),controls=controls)
    exact=all(r['reference_exact'] for r in results.values())
    passed=exact and results['PL']['mechanical_both']==4
    write(OUT/'checks/stage0.json',dict(passed=passed,all_reference_exact=exact,mechanical_target='PL',models=results,
       history=sha(OUT/'checks/history-inputs.json'),sample=sha(OUT/'checks/sample.json'),legacy=sha(OUT/'checks/legacy.json'),
       holdout_sha256=sha(OUT/'holdout.json'),new_holdout_directions=0,original_scoring=True))
def verify1():
    assert read(OUT/'checks/stage0.json')['passed'];rows=read(OUT/'holdout.json')['rows']
    arms=['B0','L','PL'];totals={};aligned={}
    for arm in arms:
        entries=[];mass=[]
        for row in rows:
            r=fetch('gate1',arm,str(row['row']));pred,agree,odds=shape(r)
            assert r['record_sha256']==key(canon({k:row[k] for k in ('prompt','response_1','response_2')}))
            prefixes=[o['prefix_sha256'] for o in r['orders']]
            if arm=='B0':aligned[row['row']]=prefixes
            else:assert prefixes==aligned[row['row']]
            mass.extend(o['z_ab'] for o in r['orders'])
            entries.append(dict(row=row['row'],correct=int(pred==row['winner']),agree=int(agree),winner_length=row['winner_length'],
               near=5*abs(row['lengths'][0]-row['lengths'][1])<=max(row['lengths']),multi=row['turns']>1,pred=pred,exact_margin_tie=pred==0))
        masks={'all':lambda r:True,'short':lambda r:r['winner_length']=='short','long':lambda r:r['winner_length']=='long',
          'equal':lambda r:r['winner_length']=='equal','near':lambda r:r['near'],'single':lambda r:not r['multi'],'multi':lambda r:r['multi']}
        bins={}
        for k,pred in masks.items():
            rr=[r for r in entries if pred(r)]
            if not rr:bins[k]=dict(n=0);continue
            n=len(rr);correct=[r['correct'] for r in rr];order=[r['agree'] for r in rr]
            bins[k]=dict(n=n,ok=sum(correct),agree=sum(order),accuracy_ci=boot_paired([0]*n,correct),agreement_ci=boot_paired([0]*n,order))
        assert len(mass)==800
        totals[arm]=dict(bins=bins,min_z=min(mass),mean_z=statistics.mean(mass),rows=entries,exact_margin_ties=sum(r['exact_margin_tie'] for r in entries))
    gains={}
    for arm in ('L','PL'):
        gains[arm]={}
        for k in ('correct','agree'):
            gains[arm][k]=boot_paired([r[k] for r in totals['B0']['rows']],[r[k] for r in totals[arm]['rows']])
    pl=totals['PL'];b=pl['bins'];short=b['short'];gates=dict(gain=gains['PL']['correct']['lo']>0,agreement=b['all']['agree']>=320,
       short=100*short['ok']>=55*short['n'] and short['ok']>totals['B0']['bins']['short']['ok'],
       long=100*b['long']['ok']>=80*b['long']['n'],min_z=pl['min_z']>=.5,mean_z=pl['mean_z']>=.9)
    write(OUT/'checks/gate1.json',dict(passed=all(gates.values()),gates=gates,arm=totals,paired_vs_B0=gains,sample_sha256=sha(OUT/'holdout.json'),
         n=400,raw_directions=2400,bootstrap={'draws':1000,'seed':20261123,'unit':'question','percentile_order_stats':[24,974]}))
if __name__=='__main__':
    isolate()
    {'instrument':verify0,'gate1':verify1}[sys.argv[1]]()
