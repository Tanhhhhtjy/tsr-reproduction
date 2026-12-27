"""Trusted CPU-only reconstruction; open no vote files. Requires both blind-complete markers."""
import sys,re,math,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
sys.path.insert(0,str(O/'src'));sys.path.insert(0,str(R/'src'))
from interface import layout,parse
from design import first_score,distribution,reproducible_seed
import numpy as np
from transformers import AutoTokenizer
from safetensors import safe_open
def hv(a):return hashlib.sha256(np.asarray(a,dtype='<i4').tobytes()).hexdigest()
def decode(tok,a):return tok.decode(a,clean_up_tokenization_spaces=False,skip_special_tokens=False)
def stable(x):return {k:v for k,v in x.items() if k not in ('started','seconds','uuid','kind','lease','peak_reserved','peak_allocated')}
def run(m):
    root=(R/P['models'][m]['root']).resolve();tok=AutoTokenizer.from_pretrained(root,local_files_only=True,trust_remote_code=False)
    voc=read(root/'config.json')['vocab_size'];eos=P['decoding']['judges']['eos_ids'][m]
    ids=read(F/'inputs/ids.json');groups=read(E/'self-prompts.json');arms='D' if m=='B0' else 'DS'
    armspec=read(F/'inputs'/(m+'-layouts.json'));pre={(x['id'],x['arm'],x['slot']):x for x in armspec['judges']}
    marker=read(F/'verification'/(m+'-blind-complete.json'));assert marker['binding']==PIN and marker['amendment']==AM
    order=[(kind,i,a,j) for kind,lis in [('repeat',['anchor-1','hs2-8677']),('unique',ids)] for i in lis for a in arms for j in (0,1)]
    pool={};outputs=[];maxerr=0;reps=0;checks={};gen_batches=0
    if m=='Qwen':
        for gi,q in enumerate(groups):
            i=q['id'];seeds=[reproducible_seed(20261130,'sample',i,j) for j in range(7)]
            assert seeds==q['seeds'];gids=tok.apply_chat_template([{'role':'system','content':'You are a helpful assistant.'},{'role':'user','content':q['question']}],add_generation_prompt=True,tokenize=True)
            assert hv(gids)==next(t['ids'] for t in armspec['generators'] if t['id']==i)
            for kind in (['unique','repeat'] if gi==0 else ['unique']):
                path=F/'raw'/m/kind/i/'generation';z=read(path/'receipt.json');fn=path/'logits.safetensors'
                assert z['seeds']==seeds and z['input_sha256']==hv(gids) and z['id']==i and z['kind']==kind and z['binding']==PIN and z['amendment']==AM and sha(fn)==z['logits_sha256']
                assert len(z['slots'])==7 and z['steps']==max(len(v['output_ids']) for v in z['slots'])
                with safe_open(fn,framework='pt',device='cpu') as f:
                    assert set(f.keys())=={f'last_{j}' for j in range(7)}
                    for j,u in enumerate(z['slots']):
                        t=u['output_ids'];done=t[-1] in eos
                        assert u['seed']==seeds[j] and j==u['slot'] and u['cap']==1024 and (done or len(t)==1024) and len(t)<=1024 and done==u['eos'] and not set(t[:-1]).intersection(eos)
                        assert decode(tok,t[:-1] if done else t)==u['text']
                        logits=f.get_tensor('last_'+str(j)).float().numpy();assert logits.shape==(voc,) and np.isfinite(logits).all()
                        if kind=='unique':pool[i,j]=(q['question'],u)
                if kind=='unique':original=z
                else:assert stable(z)==stable(original)
                gen_batches+=1
            for j in range(7):
                for a in arms:
                    if j==0 and gi==0:order.append(('repeat',i,a,j))
                    order.append(('unique',i,a,j))
    for kind,i,a,j in order:
        d=folder(m,kind,i,a,j);r=read(d/'receipt.json');fn=d/'logits.safetensors'
        assert [r[k] for k in ('binding','amendment','model','id','kind','arm','slot')]==[PIN,AM,m,i,kind,a,j]
        key=(i,a,j)
        if i in ids:
            q=read(F/'inputs'/i/f'{j}.json');domain=q['domain'];question=q['question'];target=q['target'];p=j;genmeta={}
        else:
            question,u=pool[i,j];domain='open';target=u['text'];p=j if j in (0,1) else 0
            genmeta={'gen_eos':u['eos'],'gen_tokens':len(u['output_ids']),'empty':not target.strip()}
        cs=['',''];cs[p]=target
        xyz=layout(tok,dict(question=question,candidates=cs,peer_before_target=False,domain=domain),a,p)
        digests=list(map(hv,xyz));assert digests==[r[k] for k in ('input_sha256','mask_sha256','position_sha256')]
        if key in pre:assert digests==pre[key]['ids_mask_position']
        assert r['question_sha256']==h(question) and r['target_sha256']==h(target) and r['input_tokens']==len(xyz[0])
        t=r['output_ids'];end=t[-1] in eos;effective=t[:-1] if end else t
        cap=10 if a=='D' else 44 if domain=='closed' else 64
        assert r['cap']==cap and (end or len(t)==cap) and len(t)<=cap and end==r['eos'] and not set(t[:-1]).intersection(eos)
        txt=decode(tok,effective);assert txt==r['text'];pin=sha(fn);assert pin==r['logits_sha256']
        marks={}
        for n,k in enumerate(effective):
            if k not in range(15,21):continue
            prefix=decode(tok,t[:n])
            if re.search(r'(?:^|\n)Score: \Z',prefix) and tok.encode(prefix+str(k-15),add_special_tokens=False)==tok.encode(prefix,add_special_tokens=False)+[k]:marks[n]=k
        assert list(marks)==[v['position'] for v in r['score_positions']]
        first=first_score(tok,effective)
        matches=list(re.finditer(r'(?:\A|\n)Score: ([0-5])(?=$|\s|[.,;:!?)](?!\d))',txt))
        if matches:
            lex=matches[0];pfx=txt[:lex.start(1)];located=[(n,k-15) for n,k in marks.items() if decode(tok,t[:n])==pfx];assert located==[first]
        else:assert first is None
        sel=None
        with safe_open(fn,framework='pt',device='cpu') as f:
            assert set(f.keys())=={'last',*(f'score_{n}' for n in marks)}
            last=f.get_tensor('last').float().numpy();assert last.shape==(voc,) and np.isfinite(last).all() and last.argmax()==t[-1]==r['last_argmax']
            for g in r['score_positions']:
                n=g['position'];v=f.get_tensor('score_'+str(n)).double().numpy()
                assert v.shape==(voc,) and v.argmax()==t[n]==g['token']==g['full_vocab_argmax']==marks[n]
                sc,z,ps=distribution(v);err=max(abs(sc-g['score']),abs(z-g['Z']),max(abs(ps-np.array(g['probabilities']))))
                maxerr=max(maxerr,float(err));assert err<=1e-12
                if first==(n,t[n]-15):sel=dict(s=sc,Z=z,p=ps.tolist(),digit=t[n]-15,at=n)
        assert (first is None)==(sel is None)
        if kind=='repeat':checks[key]=stable(r)
        else:
            if key in checks:assert stable(r)==checks[key];reps+=1
            fields=parse(txt,a)
            outputs.append(dict(id=i,arm=a,slot=j,dataset='pool' if i not in ids else 'anchor' if i.startswith('anchor') else 'public',model=m,score=sel if not genmeta.get('empty') else None,raw_mark=sel,extra_marks=max(0,len(matches)-1),fields={k:fields[k] for k in ('expected','observed','match','check_format')},eos=end,tokens=len(t),length=len(target),target_hash=h(target),receipt_hash=sha(d/'receipt.json'),tensor_hash=pin,**genmeta))
    assert marker['judges']==len(order) and marker['generation_slots']==gen_batches*7 and reps==len(checks)==(4 if m=='B0' else 10)
    assert sum(1 for _ in (F/'raw'/m).glob('*/*/*/receipt.json'))==len(order)+gen_batches
    put(F/'verification'/(m+'-reconstructed.json'),outputs)
    return dict(unique_judges=len(outputs),repeat_judges=reps,all_judges=len(order),generation_batches=gen_batches,max_abs_float64_error=maxerr,full_tensors_and_layouts_checked=True,sha256=sha(F/'verification'/(m+'-reconstructed.json')))
if __name__=='__main__':
    assert not os.environ.get('CUDA_VISIBLE_DEVICES','') and all((F/'verification'/(m+'-blind-complete.json')).exists() for m in ('B0','Qwen'))
    scores={m:run(m) for m in ('B0','Qwen')}
    assert sum(x['all_judges']+7*x['generation_batches'] for x in scores.values())==read(F/'verification/amended-static.json')['expected_sequences']
    put(F/'verification/raw-verification.json',dict(verified=True,checked_before_gold=True,models=scores,code_sha256=sha(Path(__file__)),utc_epoch=time.time()))
