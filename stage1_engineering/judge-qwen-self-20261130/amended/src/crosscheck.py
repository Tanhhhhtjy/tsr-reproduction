"""Second implementation: recover primary scores directly from tensors and first native text mark.
No primary scorer imports, no use of its selected slots, flags, or reconstructed point table as input.
"""
import sys,gzip,re,math,time,itertools,random
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import numpy as np
from safetensors import safe_open
from transformers import AutoTokenizer
from scipy.stats import binomtest
def main():
    assert read(F/'verification/raw-verification.json')['verified']
    ids=read(F/'inputs/ids.json');questions=read(E/'self-prompts.json');g=read(O/'evidence/gold-closed.json');truth={};keys=set(ids)
    with gzip.open(R/P['data']['public']['source'],'rt') as f:
        for j,s in enumerate(f):
            i='hs2-'+str(j)
            if i not in keys:continue
            row=json.loads(s);lengths=tuple(len(row['response_'+str(k)]) for k in [1,2])
            w=0 if row['preference_strength']<0 else 1
            truth[i]=(w,lengths[w]<lengths[1-w],abs(lengths[0]-lengths[1])*5<=max(lengths))
    assert len(truth)+4==len(ids)
    gs={};corrects={}
    for m in ('B0','Qwen'):
        root=R/P['models'][m]['root'];t=AutoTokenizer.from_pretrained(root,local_files_only=True,trust_remote_code=False)
        for a in (['D'] if m=='B0' else ['D','S']):
            st={'public':[],'anchor':[]};mech=short=long_=near=ordered=legal=spread=0;good={};group_valid=[]
            def point(i,j):
                d=folder(m,'unique',i,a,j);r=read(d/'receipt.json')
                match=re.search(r'(?:\A|\n)Score: ([012345])(?=\Z|\s|[.,;:!?)](?![0-9]))',r['text'])
                if match is None:return None,None
                k=int(match.group(1));ids_=r['output_ids']
                for step,id_ in enumerate(ids_):
                    if id_!=15+k:continue
                    if t.decode(ids_[:step],skip_special_tokens=False,clean_up_tokenization_spaces=False)==r['text'][:match.start(1)]:break
                else:raise AssertionError('alignment')
                with safe_open(d/'logits.safetensors',framework='pt',device='cpu') as f:
                    v=f.get_tensor('score_'+str(step)).double().numpy()
                # Same strict float64 contract as primary; tolerances verify continuous scalars, never break ties.
                dv=v[15:21];w=np.exp(dv-np.max(dv));w=w/w.sum()
                return float(np.dot(w, np.arange(6))),float(np.exp(dv-v.max()).sum()/np.exp(v-v.max()).sum())
            for i in ids:
                x,z=point(i,0);y,tz=point(i,1);sec='public' if i in truth else 'anchor'
                st[sec].extend([vv for vv in (z,tz) if vv is not None])
                pick=None if x is None or y is None or x==y else int(y>x)
                if sec=='anchor':mech+=pick==g[i]['human_or_program_winner']
                else:
                    w,s,n=truth[i];ok=pick==w;good[i]=ok;short+=int(s and ok);long_+=int(not s and ok);near+=int(n and ok);ordered+=pick is not None
            if m=='Qwen':
                st['pool']=[]
                for q in questions:
                    i=q['id'];gen=read(F/'raw/Qwen/unique'/i/'generation/receipt.json')['slots']
                    texts=[j['text'] for j in gen];ps=[point(i,j) for j in range(7)]
                    v={j:s for j,(s,z) in enumerate(ps) if s is not None and texts[j].strip()};st['pool'].extend(ps[j][1] for j in v)
                    group_valid.append(len(v));pair=None
                    if v and max(v.values())!=min(v.values()):
                        pair=next(((k,l) for k,l in itertools.product(v,repeat=2) if v[k]==max(v.values()) and v[l]==min(v.values()) and len(texts[k])<=2500 and texts[k].strip()!=texts[l].strip()),None)
                    legal+=pair is not None;spread+=pair is not None and v[pair[0]]-v[pair[1]]>=.1
            instrument=all(len(z)>={'anchor':8,'public':551,'pool':107}[k] and min(z)>=.5 and sum(z)/len(z)>=.9 for k,z in st.items()) and all(n>=6 for n in group_valid)
            p=mech==4 and short>=65 and long_>=146 and near>=49 and ordered>=232
            gs[m+'-'+a]=dict(instrument=instrument,public=p,pool=(legal>=12 and spread>=8) if m=='Qwen' else None,pass_all=(p and instrument and legal>=12 and spread>=8) if m=='Qwen' else None)
            corrects[m+'-'+a]=good
            met=read(F/'metrics/all-arms.json')[m+'-'+a]
            assert met['gate_inputs']==dict(instrument=instrument,short_ok=short,long_ok=long_,near_ok=near,mechanical_ok=mech,public_nontie_pairs=ordered,legal_groups=legal,spread_groups=spread) and met['gate_flags']==gs[m+'-'+a]
            assert good=={q['id']:q['correct'] for q in read(F/'metrics'/(m+'-'+a+'-pairs.json'))['public']}
            for n,zz in st.items():
                zr=met['readability'][n];assert zr['valid']==len(zz) and (not zz or (abs(zr['min_Z']-min(zz))<=1e-12 and abs(zr['mean_Z']-sum(zz)/len(zz))<=1e-12))
    paired=read(F/'metrics/public-paired.json')
    checks=0
    for first,second in [('Qwen-S','Qwen-D'),('Qwen-D','B0-D'),('Qwen-S','B0-D')]:
        for stratum in ('all','short','long','near'):
            members=[i for i in truth if stratum=='all' or stratum=='short' and truth[i][1] or stratum=='long' and not truth[i][1] or stratum=='near' and truth[i][2]]
            dif=np.array([int(corrects[first][i])-int(corrects[second][i]) for i in members])
            rng=random.Random(20261130);n=len(members);bag=range(n)
            sample=np.asarray([rng.choices(bag,k=n) for _ in range(10000)],dtype=np.int32)
            limits=np.percentile(dif[sample].mean(1),[2.5,97.5],method='linear')
            result=paired[first+'_minus_'+second][stratum]
            assert np.array_equal(limits,result['paired_bootstrap95']) and result['first_only']==(dif==1).sum() and result['second_only']==(dif==-1).sum()
            checks+=1
    d=gs['Qwen-D'];s=gs['Qwen-S'];x=corrects['Qwen-D'];y=corrects['Qwen-S']
    b=sum(y[k] and not x[k] for k in truth);c=sum(x[k] and not y[k] for k in truth)
    pv=binomtest(b,b+c,.5,alternative='greater').pvalue if b+c else 1.
    if s['pass_all'] and (not d['pass_all'] or (b-c>=9 and pv<=.05)):res='REVIEW_S'
    elif d['pass_all']:res='REVIEW_D'
    elif not (s['instrument'] or d['instrument']):res='CLOSE_INSTRUMENT'
    elif any(k['public'] and k['instrument'] for k in (s,d)):res='CLOSE_POOL'
    else:res='CLOSE_PUBLIC'
    rr=read(F/'route.json');assert rr['route']==res and rr['net_S_minus_D']==b-c and abs(rr['mcnemar_one_sided']-pv)<1e-12
    put(F/'verification/independent-route.json',dict(verified=True,independent_native_mark_tensor_and_vote_recomputation=True,paired_bootstrap_intervals_reproduced=checks,models=gs,route=res,retained=len(truth),vs_b=b,vs_c=c,one_sided_p=pv,code=sha(Path(__file__)),time=time.time()))
if __name__=='__main__':main()
