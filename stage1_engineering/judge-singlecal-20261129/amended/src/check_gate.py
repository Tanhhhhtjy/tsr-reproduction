"""Reconstruct the development decision from candidate receipts, original winner labels and B0 receipts."""
import collections,random,statistics,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *
def main():
    gate=load(OUT/'formal/stage1.json');fit=load(OUT/'formal/fit.json')
    source,rows,_,_=frozen_data()
    b0={ (r['split'],r['row']):r for r in load(PARENT/'preflight/B0.json')['rows']}
    flags=[];mass=[];subset=collections.defaultdict(list);ties=0;mechanical=[]
    for ref in source:
        g,i=ref['split'],ref['row']
        if g=='train':continue
        loc=OUT/'formal/stage1/SingleCal'/(g+'-'+str(i));r=load(loc/'receipt.json')
        assert r['raw_sha256']==sha(loc/'last.safetensors') and r['adapter_sha256']==fit['adapter_sha256']
        assert [k['prompt_sha256'] for k in r['source']]==[k['prompt_sha256'] for k in ref['views']]
        s1,s2=r['scores'];prediction=1 if s1>s2 else 2 if s2>s1 else 0
        if g=='mechanical':
            c=ctrl()[i];mechanical.append(prediction==1+'AB'.index(c['correct']));continue
        raw=rows[i];win=1 if raw['preference_strength']<0 else 2
        sizes=[len(raw[f'response_{j}']) for j in (win,3-win)]
        correct=int(prediction==win);ties+=prediction==0
        subset['all'].append(correct);subset['short' if sizes[0]<sizes[1] else 'long' if sizes[0]>sizes[1] else 'equal'].append(correct)
        if 5*abs(sizes[0]-sizes[1])<=max(sizes):subset['near'].append(correct)
        baseline=b0[g,i];bc=(baseline['prediction']==win-1)
        flags.append(correct-int(bc));mass.extend(r['Z'])
    rng=random.Random(20261123);resamples=sorted(sum(rng.choices(flags,k=len(flags)))/len(flags) for _ in range(1000))
    ci=dict(point=sum(flags)/290,lo=resamples[24],hi=resamples[974])
    assert ci==gate['paired_gain']
    expected=dict(mechanical=sum(mechanical)==4,swap_agreement=290-ties>=232,short=sum(subset['short'])>=65,near=sum(subset['near'])>=49,
                  long=sum(subset['long'])>=146,gain=ci['lo']>0,minZ=min(mass)>=.5,meanZ=statistics.mean(mass)>=.9)
    assert [len(subset[k]) for k in ('all','short','near','long')]==[290,118,74,172] and len(mass)==580 and len(mechanical)==4
    assert expected==gate['gates'] and all(expected.values())==gate['passed']
    put('formal/independent-stage1.json',dict(verified=True,passed=all(expected.values()),gates=expected,paired_gain=ci,
        counts={k:[sum(v),len(v)] for k,v in subset.items()},strict_mechanical=[sum(mechanical),len(mechanical)],minZ=min(mass),meanZ=statistics.mean(mass),
        exact_ties=ties,receipts=294,protocol_hash=sha(PROTOCOL),summary_hash=sha(OUT/'formal/stage1.json')))
if __name__=='__main__':main()

