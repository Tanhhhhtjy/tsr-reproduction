"""Independent CPU replay by direction rather than accumulation of selected views."""
import hashlib,itertools,json,random,sys,statistics
from collections import defaultdict,Counter
from pathlib import Path
from io_util import *
sys.path.insert(0,str(P/'src'))
from trace_checks import grounded,equations,semantic
from tokenizers import Tokenizer
import re
import numpy as np
D=P/'pilot'
def main():
    bind_filter_snapshot()
    tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    dec=lambda xs:tok.decode(xs,skip_special_tokens=False)
    pilot=set(read(P/'data/pilot.json'))
    source={s['source']:s for s in read(P/'data/train-sources.json') if s['source'] in pilot}
    lookup={p['source']+':'+str(p['variant']):p for p in read(P/'data/train-pairs.json')}
    manifest=read(D/'raw-manifest.json')
    accepted=defaultdict(list);strata=defaultdict(list);clusters=defaultdict(dict)
    viewed=0;count=0
    for sid,s in sorted(source.items()):
        stratum=(s['family'],s['style'])
        pos=neg=0
        for v in (0,1):
            row=s['rows'][v];foil=s['rows'][1-v]['value'];gold=row['value'];q=row['question']
            pair=lookup[sid+':'+str(v)];bits=[]
            for j,key in enumerate(pair['keys']):
                true=(j==row['slot'])
                for draw in range(8):
                    fname=D/'raw'/key/f'{draw}.json';r=read(fname);ids=r['output_ids']
                    verdict=False
                    if r['stop']=='EOS' and ids[-1] in [151643,151645] and 35<=len(ids)<=130:
                        text=dec(ids[:-1])
                        hit=list(re.finditer(r"\bScore\s*:",text,flags=re.I))
                        valid=[n for n,d in enumerate(ids[:-1]) if d in range(15,21) and re.search(r"Score:[ \t]*\Z",dec(ids[:n]))]
                        if len(hit)==len(valid)==1:
                            n=valid[0];body=text[:hit[0].start()];d=ids[n]-15
                            if body.strip() and dec(ids[n+1:-1]).strip() in ("",".") and (d>=2 if true else d<=1) and equations(body) and grounded(s['family'],q,body):
                                f=semantic(body,gold,foil)
                                verdict=bool((not f['true_veto'] and (f['affirm'] or (f['gold_visible'] and f['overall']))) if true else (not f['false_veto'] and f['affirm'] and f['reject']))
                    ent=manifest[key+'/'+str(draw)];assert (ent['decision']=='OK')==verdict and hash_file(fname)==ent['receipt_sha']
                    if verdict:
                        accepted[key].append((len(ids),draw,stratum));strata[stratum].append(len(ids))
                    count+=1
                bits.append(bool(accepted[key]))
                if true:pos+=bits[-1]
                else:neg+=bits[-1]
            viewed+=all(bits)
        clusters[stratum][sid]=[pos,neg]
    accepted={k:ls for k,ls in accepted.items() if ls}
    sel=read(D/'selection.json')['selected']
    assert set(accepted)==set(sel)
    for k,ls in accepted.items():
        target=statistics.median(strata[ls[0][-1]])
        assert min(ls,key=lambda t:(abs(t[0]-target),t[1]))[1]==sel[k]['draw']
    rng=random.Random(20261207)
    totals=np.zeros((10000,2),dtype=int)
    for cell in sorted(clusters):
        pair=[clusters[cell][s] for s in sorted(clusters[cell])]
        assert len(pair)==2
        samples=rng.choices(range(2),k=20000)
        for b in range(10000):
            l,r=samples[2*b:2*b+2]
            totals[b,0]+=pair[l][0]+pair[r][0];totals[b,1]+=pair[l][1]+pair[r][1]
    allpos=sum(c[0] for pool in clusters.values() for c in pool.values());allneg=sum(c[1] for pool in clusters.values() for c in pool.values())
    estimates=[(totals[:,0]+totals[:,1])/288,totals[:,0]/144,totals[:,1]/144]
    upper=[float(np.percentile(x,97.5,method='linear')) for x in estimates]
    orig=read(D/'coverage.json')
    assert count==2304 and (allpos,allneg,viewed)==(orig['qualified_positive'],orig['qualified_negative'],orig['both']) and upper==orig['upper97_5']
    if len(sel)>=32:
        private=read(D/'blind/private/mappings.json');pkts=[]
        for side in 'ab':
            rows=[json.loads(l) for l in (D/'blind'/side/'packet.jsonl').read_text().splitlines()]
            assert len(rows)==len({r['blind_id'] for r in rows})==32
            assert all(set(r)=={'blind_id','question','candidate','check'} and not re.search(r'\bscore\s*:',r['check'],re.I) for r in rows)
            pkts.append([private[side+':'+r['blind_id']]['key'] for r in rows])
        assert set(pkts[0])==set(pkts[1]) and pkts[0]!=pkts[1]
    put(D/'verification.json',dict(status='PASS',receipts=count,eligible_directions=len(accepted),both=viewed,positive=allpos,negative=allneg,upper97_5=upper,independent_select_and_bootstrap=True,shared_frozen_semantic_predicates=True,coverage_sha=hash_file(D/'coverage.json'),manifest_sha=hash_file(D/'raw-manifest.json'),blind_seal_sha=hash_file(D/'blind/seal.json') if len(sel)>=32 else None))
if __name__=='__main__':main()
