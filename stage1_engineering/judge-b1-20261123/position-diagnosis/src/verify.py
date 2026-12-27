"""CPU-only reconstruction from the source corpus, public-validation files, and 340 full-vocabulary vectors."""
from collections import Counter,defaultdict
import sys,math,hashlib,json,re,statistics,time
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).parent))
from local import W,E,F,PROTO,PROTO_SHA,MODEL,read,save,sha,read_rows,SYSTEM_JUDGE
from transformers import AutoTokenizer

def hashed(data):return hashlib.sha256(data).hexdigest()
def token_hash(ids):return hashed(json.dumps(ids,separators=(',',':')).encode())
def position(v):return int(v>0)-int(v<0)

def match(record, fields):
    for key,expected in fields.items():
        actual=record[key]
        if isinstance(expected,float):
            assert math.isclose(actual,expected,abs_tol=1e-14,rel_tol=9e-6),(key,actual,expected)
        else:assert actual==expected,(key,actual,expected)

def main():
    start=time.time()
    assert sha(PROTO)==sha(W/'protocol.json')==PROTO_SHA
    fr=read(W/'freeze-receipt.json')
    assert fr['sample_sha256']==sha(W/'sample.json') and fr['frozen_unix']<read(W/'forward-receipt.json')['started_unix']
    s=read(W/'sample.json');raw=read_rows();original=read(F/'public-verification.json')['readout_sha256']['B1']
    pools=defaultdict(list);fail={};win={};ls={};strength={}
    for i in read(E/'schedule.json')['validation_direct']:
        f=F/'public'/'B1'/f'{i}.json';assert sha(f)==original[str(i)]
        prior=read(f);slots=[];r=raw[i];strength[i]=r['preference_strength'];win[i]=1 if strength[i]<0 else 2
        ls[i]=[len(r['response_1']),len(r['response_2'])]
        for j,d in enumerate(prior['orders']):
            sign=position(d['a']-d['b'])
            slots.append((2-j if sign<0 else j+1) if sign else 0)
        if slots[0]==slots[1]!=0:
            if slots[0]==win[i]:pools[win[i],ls[i][win[i]-1]>ls[i][2-win[i]]].append(i)
        else:fail[i]='one_tie' if 0 in slots else 'A/A' if slots==[1,2] else 'B/B'
    for _,bucket in pools.items():
        for i in sorted(bucket,key=lambda i:(hashed(f'20261123:{i}'.encode()),i))[:5]:
            assert i not in fail;fail[i]='control'
    assert len(fail)==85 and {r['row']:r['case_type'] for r in s['cases']}==fail
    assert sha(W/'prefixes.json')==s['prefixes_sha256'];assert sha(W/'input-pins.json')==s['input_pins_sha256']
    for p,h in read(W/'input-pins.json').items():assert sha(Path(p))==h,p
    tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
    letter=s['token_ids'];assert {k:tok.encode(k,add_special_tokens=False) for k in 'ABXY'}=={k:[v] for k,v in letter.items()} and len(set(letter.values()))==4
    prefs=read(W/'prefixes.json');cfg=read(W/'forward-config.json');nums=0;exact=0;max_diff=0.;max_rel=0.
    by_scheme=defaultdict(lambda:defaultdict(list));report=read(W/'results.json');dec={(r['scheme'],r['row']):r for r in read(W/'decisions.json')};assert len(dec)==170
    files={};width=read(MODEL/'config.json')['vocab_size']
    for case in s['cases']:
        i=case['row'];item=raw[i];hist=read(F/'public'/'B1'/f'{i}.json')
        wl='longer' if ls[i][win[i]-1]>ls[i][2-win[i]] else 'shorter';role='controls' if fail[i]=='control' else 'failures'
        hashes=[hashed(item['response_'+str(j)].encode()) for j in [1,2]]
        match(case,dict(winner=win[i],preference_strength=strength[i],winner_length=wl,lengths=ls[i],response_sha256=hashes,prompt_sha256=hashed(item['prompt'].encode()),historical_sha256=original[str(i)]))
        chunks=re.split(r'<extra_id_1>(Assistant|User)\s*\n',item['prompt'])
        history=[dict(role='user',content=chunks[0].strip())]+[dict(role=role.lower(),content=text.strip()) for role,text in zip(chunks[1::2],chunks[2::2])]
        path=W/'logits'/f'{i}.npy';rf=W/'readouts'/f'{i}.json';data=read(rf);ar=np.load(path,allow_pickle=False)
        assert data['full_logits_file_sha256']==sha(path) and ar.shape==(4,width) and ar.dtype==np.float32
        files[path.relative_to(W).as_posix()]=sha(path);files[rf.relative_to(W).as_posix()]=sha(rf)
        for sc_idx,sc in enumerate(['AB','XY']):
            group=dec[sc,i];dirs=[]
            for j in range(2):
                ix=2*sc_idx+j;v=ar[ix];r=data['directions'][ix];order=[1,2] if not j else [2,1]
                vid=f"{i}-{sc}-"+''.join(map(str,order));system=SYSTEM_JUDGE if sc=='AB' else SYSTEM_JUDGE.replace('Respond with A or B.','Respond with X or Y.')
                payload={'conversation':history,**{ch:item['response_'+str(slot)] for ch,slot in zip(sc,order)}}
                string=json.dumps(payload,ensure_ascii=False).replace('>','\\u003e').replace('<','\\u003c')
                q=tok.apply_chat_template([{'role':'system','content':system},{'role':'user','content':string}],tokenize=False,add_generation_prompt=True)
                ids=tok.encode(q,add_special_tokens=True);assert prefs[vid]==dict(ids=ids,prefix_sha256=token_hash(ids),rendered_text_sha256=hashed(q.encode()))
                for ch in sc:assert tok.encode(q+ch,add_special_tokens=True)==ids+[letter[ch]]
                assert np.isfinite(v).all();big=v.astype(np.float64);peak=float(v.max());z0=peak+math.log(float(np.exp(big-peak).sum()))
                scores={ch:float(v[k]) for ch,k in letter.items()};d=scores[sc[0]]-scores[sc[1]]
                z=math.fsum(math.exp(scores[ch]-z0) for ch in sc);zab=math.fsum(math.exp(scores[ch]-z0) for ch in 'AB')
                arg=int(v.argmax());top=tok.decode([arg]);lit=sc[0] if d>0 else sc[1] if d<0 else '='
                match(r,dict(view=vid,scheme=sc,order=''.join(map(str,order)),first_original=order[0],prefix_tokens=len(ids),prefix_sha256=token_hash(ids),literal=lit,label_token_ids=[letter[ch] for ch in sc],label_logits=[scores[ch] for ch in sc],four_label_logits=scores,physical_margin=d,full_logits_sha256=hashed(v.tobytes()),vocab_argmax=arg,top_token_text=top))
                max_diff=max(max_diff,abs(z0-r['log_normalizer']));max_rel=max(max_rel,abs(z-r['label_mass'])/z)
                assert abs(z0-r['log_normalizer'])<8e-6 and math.isclose(z,r['label_mass'],rel_tol=8e-6)
                if sc=='AB':
                    old=hist['orders'][j];assert (old['a'],old['b'],old['log_normalizer'],old['z_ab'],old['prefix_sha256'])==(scores['A'],scores['B'],r['log_normalizer'],r['label_mass'],token_hash(ids));exact+=1
                choice=order[0] if d>0 else order[1] if d<0 else 0
                longer=1 if ls[i][0]>ls[i][1] else 2;lengthvote=float(choice==longer) if choice else .5
                obs=dict(pick=choice,literal=lit,margin=d,correct=(choice==win[i]),preferred_longer=lengthvote,z=z,argmax=top,z_ab=zab)
                match(group['orders'][j],obs);dirs.append(obs);nums+=1
            d=(dirs[0]['margin']-dirs[1]['margin'])/2;pred=1 if d>0 else 2 if d<0 else 0;stable=bool(dirs[0]['pick'] and dirs[0]['pick']==dirs[1]['pick'])
            pat='/'.join(x['literal'] for x in dirs)
            obs=dict(correct=(pred==win[i]),consistent=stable,pattern=pat,combined_margin=d,combined_pick=pred,preferred_longer=float(pred==longer) if pred else .5)
            match(group,obs)
            tags=['all',role,'case='+fail[i],'winner_length='+wl,'strength='+str(abs(strength[i])),role+'/winner_'+wl,'case='+fail[i]+'/winner_'+wl]
            for tag in tags:by_scheme[sc][tag].append(dict(**obs,orders=dirs))
    for scheme,series in by_scheme.items():
        assert set(report['by_scheme'][scheme])==set(series)
        for name,rr in series.items():
            out=report['by_scheme'][scheme][name];n=len(rr);avg=statistics.mean
            match(out,dict(n=n,combined_correct=sum(x['correct'] for x in rr),combined_accuracy=avg(x['correct'] for x in rr),consistent=sum(x['consistent'] for x in rr),both_order_consistency=avg(x['consistent'] for x in rr),both_order_correct=sum(x['consistent'] and x['correct'] for x in rr),both_order_wrong=sum(x['consistent'] and not x['correct'] for x in rr),both_order_literal_counts=dict(Counter(x['pattern'] for x in rr)),exact_combined_ties=sum(not x['combined_pick'] for x in rr),combined_preferred_longer_fraction=avg(x['preferred_longer'] for x in rr),mean_abs_combined_margin=avg(abs(x['combined_margin']) for x in rr),mean_direction_preferred_longer_fraction=avg(o['preferred_longer'] for x in rr for o in x['orders']),mean_label_mass_across_directions=avg(o['z'] for x in rr for o in x['orders'])))
            for j,k in enumerate(['12','21']):
                ds=[x['orders'][j] for x in rr]
                match(out['orders'][k],dict(n=n,correct=sum(v['correct'] for v in ds),accuracy=avg(v['correct'] for v in ds),prefers_original=dict(Counter(str(v['pick']) for v in ds)),literal_counts=dict(Counter(v['literal'] for v in ds)),exact_ties=sum(not v['pick'] for v in ds),preferred_longer_fraction=avg(v['preferred_longer'] for v in ds),mean_signed_first_minus_second_logit=avg(v['margin'] for v in ds),mean_abs_margin=avg(abs(v['margin']) for v in ds),mean_label_mass=avg(v['z'] for v in ds),median_label_mass=statistics.median(v['z'] for v in ds),min_label_mass=min(v['z'] for v in ds),max_label_mass=max(v['z'] for v in ds),mean_literal_AB_mass=avg(v['z_ab'] for v in ds),vocab_argmax_counts=dict(Counter(v['argmax'] for v in ds))))
    assert nums==340 and exact==170 and len(files)==170 and len(prefs)==340 and read(W/'forward-receipt.json')['forward_count']==340
    assert len(list((W/'logits').glob('*.npy')))==len(list((W/'readouts').glob('*.json')))==85
    for f in ['sample.json','results.json','decisions.json','protocol.json','freeze-receipt.json','forward-receipt.json','input-pins.json','prefixes.json','forward-config.json']:
        files[f]=sha(W/f)
    for f in (W/'src').glob('*.py'):files[f.relative_to(W).as_posix()]=sha(f)
    save('verification.json',dict(verified=True,rows=85,reconstructed_prefixes=nums,full_vocab_vectors_checked=nums,matching_historical_AB=exact,all_order_and_pair_metrics_recomputed=True,training_updates=0,external_calls=0,external_api_usd=0,max_abs_float32_vs_float64_log_normalizer=max_diff,max_relative_label_mass_difference=max_rel,file_sha256=files,wall_s=time.time()-start))
    print('verified',nums,'vectors;',exact,'historical AB exact; max rel Z diff',max_rel)

if __name__=='__main__':main()
