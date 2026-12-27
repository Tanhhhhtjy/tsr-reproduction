"""Independent CPU replay of saved vocabulary logits, exact prompts, labels and repeats."""
from collections import Counter
from hashlib import sha256
import math
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import FULL,MODEL,PIN,SPEC,W,check,digest,j1,read,save,sha_text

def gates(z,repeats,expected):
    return dict(complete_orders=len(z)==316,all_Z_at_least_0_5=bool(z) and min(z)>=.5,
                mean_Z_at_least_0_9=bool(z) and math.fsum(z)/len(z)>=.9,
                repeat_pairs_at_least_10=len(repeats)>=10 and set(repeats)==set(expected))

def main():
    from transformers import AutoTokenizer
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    plan=read(W/'plan.json')
    check(digest(SPEC)==PIN==plan['protocol_sha256'] and plan['inputs_sha256']==digest(W/'inputs.json'),'protocol/plan')
    full={r['row']:r for r in read(FULL)['rows']}
    instruction=read(SPEC)['pairwise_readout']['prompt'].split("Body: '",1)[1].split("'",1)[0]
    vocab_size=read(MODEL/'config.json')['vocab_size']
    labels=[tok.encode(x,add_special_tokens=False) for x in ('A','B')]
    check(all(len(x)==1 for x in labels) and labels[0]!=labels[1],'single labels')
    labels=[v[0] for v in labels]
    repeats=[]; z=[]; observed=[]; decisions=[];common=0;byorder={'ab':[],'ba':[]}; all_hashes={}
    for row in plan['rows']:
        rid=row['row'];r=full[rid];a,b=row['raw'],row['lc'];tag=row['group']
        out=dict(row=rid,raw=a,lc=b,sp=row['sp'],group=tag)
        if a==b:
            check(not (W/'readouts'/f'{rid}.json').exists(),'unexpected common-slot forward')
            decisions.append(dict(**out,chosen=a,choice='common',tie=None,p_raw=None))
            common+=1
            continue
        rp=W/'readouts'/f'{rid}.json';vp=W/'logits'/f'{rid}.npz';pp=W/'prompts'/f'{rid}.json'
        d=read(rp); ps=read(pp)
        check(d['row']==rid and d['plan_sha256']==digest(W/'plan.json') and d['prompt_file_sha256']==digest(pp) and
              d['logits_file_sha256']==digest(vp),'binding')
        all_hashes[str(rid)]={'logits':d['logits_file_sha256'],'prompt':d['prompt_file_sha256'],'readout':digest(rp)}
        pred=[];gaps=[]
        with np.load(vp,allow_pickle=False) as pack:
            for order,x,y in [('ab',a,b),('ba',b,a)]:
                e=d['orders'][order]
                c1,c2=r['candidates'][x],r['candidates'][y]
                body='\n\n'.join([instruction,'User instruction:\n'+r['prompt'],'Response A:\n'+c1['text'],'Response B:\n'+c2['text']])
                msg=j1.CHAT(None,body,'eval')
                txt=tok.apply_chat_template(msg,tokenize=False,add_generation_prompt=True)
                check((c1['id'],c2['id'])==(e['slot_A'],e['slot_B']) and txt==ps[order] and sha_text(txt)==e['prompt_sha256'],'order/wrapper')
                inp=tok.encode(txt,add_special_tokens=True)
                check(len(inp)==e['n_tokens'] and sha256(np.asarray(inp,dtype='<i4').tobytes()).hexdigest()==e['input_ids_sha256']
                      and all(tok.encode(txt+s,add_special_tokens=True)==inp+[l] for s,l in zip('AB',labels))
                      and labels==e['label_ids'],'tokens')
                arr=pack[order]
                check(arr.shape==(vocab_size,), 'vocabulary size')
                check(arr.dtype==np.float32 and np.isfinite(arr).all() and sha256(arr.tobytes()).hexdigest()==e['full_logits_sha256'],'full logits')
                v=arr.astype('float64');w=np.exp(v-v.max());lab=w[labels]
                mass=lab.sum()/w.sum();p=lab/lab.sum()
                check(np.allclose(p,e['prob'],rtol=0,atol=2e-14) and math.isclose(mass,e['Z'],abs_tol=2e-13,rel_tol=0)
                      and list(v[labels])==e['label_logits'],'Z / normalized AB')
                expected_repeat=rid in plan['repeat_rows']
                check((e['repeat'] is not None)==expected_repeat,'repeat plan')
                if expected_repeat:check(all(e[k]==v2 for k,v2 in e['repeat'].items()) and
                                         set(e['repeat'])=={'full_logits_sha256','Z','logsumexp_vocab','label_logits','prob'},'repeat')
                z.append(e['Z']);byorder[order].append(e['Z'])
                observed.append(dict(row=rid,order=order,Z=e['Z']))
                pred.append(float(p[0 if order=='ab' else 1]))
                gaps.append(v[labels[0]]-v[labels[1]])
        if rid in plan['repeat_rows']:repeats.append(rid)
        # Monotonic log odds give an exact equality test for the two binary BF16 logit gaps.
        tie=gaps[0]==gaps[1]; pick=a if gaps[0]>=gaps[1] else b
        p=math.fsum(pred)/2
        check(math.isclose(p,d['p_raw'],abs_tol=2e-14,rel_tol=0) and (d['choice']=='raw')==(pick==a) and d['exact_tie']==tie,'selection')
        decisions.append(dict(**out,chosen=pick,choice='raw' if pick==a else 'lc',tie=bool(tie),p_raw=d['p_raw']))
    flags=gates(z,repeats,plan['repeat_rows'])
    check(len(decisions)==300 and common==142 and len(all_hashes)==158,'coverage')
    save(W/'readout-hashes.json',all_hashes)
    save(W/'selections.json',decisions)
    health=dict(passed=all(flags.values()),criteria=flags,n_scored_pairs=len(all_hashes),n_orders=len(z),repeat_rows=repeats,
                extra_repeat_forwards=2*len(repeats),label_ids=labels,mean_Z=math.fsum(z)/len(z),min_Z=min(z),max_Z=max(z),
                order_summary={k:dict(n=len(v),mean=math.fsum(v)/len(v),min=min(v),n_below=sum(x<.5 for x in v)) for k,v in byorder.items()},
                below_0_5=[e for e in observed if e['Z']<.5],n_below_0_5=sum(v<.5 for v in z),
                repeat_exact_on_full_vocabulary=True,choices=dict(Counter(r['choice'] for r in decisions)),
                ties=sum(r['tie'] is True for r in decisions),source_sha256=digest(W/'readout-hashes.json'))
    save(W/'instrumentation.json',health)
    print({k:v for k,v in health.items() if k not in ('below_0_5','source_sha256')})

if __name__=='__main__':main()
