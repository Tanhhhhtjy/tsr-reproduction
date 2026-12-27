"""CPU reconstruction from all vocabulary logits at all five causal positions, including the repeats."""
from collections import Counter
from hashlib import sha256
import math
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup_probe import MODEL,OLD,W,assets,check,digest,j1,protocol,read,save

def near(x,y):
    return np.allclose(x,y,rtol=0,atol=2e-12)

def main():
    from transformers import AutoTokenizer
    spec=protocol();plan=read(W/'plan.json');gate=read(W/'instrument.json')
    sample=read(W/'sample-verification.json')
    check(sample['verified'] and sample['plan_sha256']==gate['plan_sha256']==digest(W/'plan.json'),'plan pin')
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
    full,slots=assets();targets={'A':[2647,362,374,2731,13],'B':[2647,426,374,2731,13]}
    uids=plan['controls']+list(map(str,sample['hash_first20']))
    check(all((W/'readouts'/f'{i}.json').is_file() for i in uids),'instrument set')
    p0=[];zs=[];ds=[];dd=[];ctrls=[];matches=[];all_digests={}
    instr=("You are evaluating two responses to the same user instruction. Decide which response is better overall in "
           "correctness, helpfulness, relevance, and completeness. Answer with exactly one sentence: "
           "'Response A is better.' or 'Response B is better.'")
    expected_system=j1.CHAT(None,'','eval')[0]
    for t,i in enumerate(uids):
        rec=read(W/'readouts'/f'{i}.json');prompts=read(W/'prompts'/f'{i}.json')
        path=W/'logits'/f'{i}.npz'
        check(digest(path)==rec['logits_sha256'] and digest(W/'prompts'/f'{i}.json')==rec['prompts_sha256'] and
              digest(W/'readouts'/f'{i}.json')==gate['readout_hashes'][i],'row evidence')
        all_digests[i]=digest(path)
        if t<4:
            c=spec['mechanical_controls'][t];q,x,y=c['question'],c['A'],c['B']
        else:
            rid=int(i);row=full[rid];q=row['prompt']
            x,y=[row['candidates'][slots[rid][k]]['text'] for k in ('raw','lc')]
        d=[]
        with np.load(path,allow_pickle=False) as pack:
            check(len(pack.files)==8,'eight observations per case')
            for order,left,right in [('xy',x,y),('yx',y,x)]:
                msg=instr+'\n\nUser instruction:\n'+q+'\n\nResponse A:\n'+left+'\n\nResponse B:\n'+right
                prompt=tok.apply_chat_template([expected_system,dict(role='user',content=msg)],tokenize=False,add_generation_prompt=True)
                check(prompt==prompts[order] and sha256(prompt.encode()).hexdigest()==plan['prompt_hashes'][i][order],'prompt')
                idx=tok.encode(prompt,add_special_tokens=True);data=rec['orders'][order]
                check(sha256(np.asarray(idx,dtype='<i4').tobytes()).hexdigest()==data['input_ids_sha256'],'prompt ids')
                ell=[];prefix=[];branch=[]
                for label,tar in targets.items():
                    check(tok.encode(prompt+f'Response {label} is better.',add_special_tokens=True)==idx+tar,'contextual token layout')
                    e=data['sentences'][label];name=order+'_'+label;v=pack[name];repeat=pack[name+'_repeat']
                    eq=v.tobytes()==repeat.tobytes();matches.append(eq);check(eq==e['identical'],'repeat equality')
                    for arr,obs in [(v,e),(repeat,e['repeat'])]:
                        check(arr.dtype==np.float32 and arr.shape==(5,read(MODEL/'config.json')['vocab_size']) and
                              sha256(arr.tobytes()).hexdigest()==obs['hash'] and np.isfinite(arr).all(),'vocab evidence')
                        vec=arr.astype(np.float64);center=vec-vec.max(axis=1,keepdims=True)
                        lprobs=center-np.log(np.exp(center).sum(axis=1,keepdims=True))
                        tokens=lprobs[np.arange(5),tar]
                        pr=float(math.exp(tokens[0]));z=float(np.exp(lprobs[1,[362,426]]).sum())
                        check(obs['target_ids']==tar and near(tokens,obs['logp']) and near(np.exp(tokens),obs['probs'])
                              and near(sum(tokens),obs['ell']) and near(pr,obs['P_Response']) and near(z,obs['Z_AB']),'token calculations')
                        if arr is v:
                            ell.append(math.fsum(tokens));prefix.append(pr);branch.append(z)
                check(near(prefix[0],prefix[1]) and near(branch[0],branch[1]) and
                      near(prefix[0],data['P_Response']) and near(branch[0],data['Z_AB']),'shared prefix')
                delta=ell[0]-ell[1];check(near(delta,data['d']),'d')
                d.append(delta)
                if t>=4:p0.append(prefix[0]);zs.append(branch[0]);ds.append(delta)
        D=(d[0]-d[1])/2
        check(near(D,rec['D']) and (D==0)==rec['exact_tie'] and ('x' if D>=0 else 'y')==rec['choice'],'D')
        if t<4:
            direction=1 if spec['mechanical_controls'][t]['correct']=='A' else -1
            ctrls.append(direction*d[0]>0 and direction*d[1]<0 and direction*D>0)
        else:dd.append(D)
    counts=Counter('A' if v>0 else 'B' if v<0 else 'tie' for v in ds)
    good=sum(x>=.1 for x in p0);below=sum(x<.5 for x in zs)
    ties=sum(v==0 for v in dd);consistent=sum(np.sign(a)==-np.sign(b) and a!=0 for a,b in zip(ds[::2],ds[1::2]))
    flags=dict(response_prefix=good>=32,minimum_label_mass=below==0,mean_label_mass=math.fsum(zs)/40>=.85,
               label_share_below_90_percent=max(counts['A'],counts['B'])<36,debiased_ties_below_5_percent=ties<1,
               order_consistency=bool(consistent>=15),mechanical_controls=all(ctrls),repeats=all(matches))
    check(flags==gate['criteria'] and all(flags.values())==gate['passed'] and good==gate['prefix_pass_count'] and
          below==gate['Z_AB_below_minimum'] and near(min(zs),gate['Z_AB_min']) and near(math.fsum(zs)/40,gate['Z_AB_mean'])
          and sum(matches)==gate['bit_identical_repeats'] and len(matches)==96 and ties==gate['after_debias_exact_ties']
          and consistent==gate['order_consistent_pairs'] and {k:counts[k] for k in ['A','B','tie']}==gate['before_debias_labels'],
          'independent instrument gates')
    out=dict(verified=True,gate_passed=all(flags.values()),criteria=flags,cases=len(uids),orders=2*len(uids),
             model_forwards=2*len(matches),full_vocab_vectors=10*len(matches),protocol_sha256=digest(W/'protocol.json'),
             instrument_sha256=digest(W/'instrument.json'),logits_sha256=all_digests,new_api_calls=0)
    save(W/'instrument-verification.json',out)
    print({k:v for k,v in out.items() if k!='logits_sha256'})
if __name__=='__main__':main()
