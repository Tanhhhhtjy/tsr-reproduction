"""Read both source archives by frozen offsets, reconstruct both native inputs, never truncate."""
import gzip, json, re, sys, hashlib, collections, time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from workspace import OUT, REBUILD, ENG, DEC, dump, load, pin, sha, progress
from render import render,SYSTEM
from transformers import AutoTokenizer
D=OUT.parent/'d0'
OLD=ENG/'judge-srkl-20261126/preflight'
def canonical(v):
    return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()
def h(b): return hashlib.sha256(b).hexdigest()
def hs(s): return h(s.encode())
def fetch(subset, indices):
    with gzip.open(D/'sources'/subset/'train.jsonl.gz','rt') as reader:
        return {i:json.loads(line) for i,line in enumerate(reader) if i in indices}
def texts(src,fb,meta,header):
    assert all(src[k]==fb[k] for k in ('context','response1','response2'))
    candidates=[src['response1'],src['response2']]
    assert h(canonical([src['context'],*candidates]))==meta['key']
    assert h(canonical(src['context']))==meta['context_hash'] and list(map(hs,candidates))==meta['responses_sha256']
    g=src['overall_preference']; winner=int(g>0)
    assert g and g==meta['preference'] and winner==meta['winner']
    bodies=[]
    for j in range(2):
        raw=fb['feedback'+str(j+1)][meta['indices'][j]]
        found=header.match(raw)
        assert found and found.end()==meta['suffix_offsets'][j]
        assert hs(raw)==meta['raw_feedback_sha256'][j]
        body=raw[found.end():];assert hs(body)==meta['body_sha256'][j]
        tiers=('not','slightly','partially','mostly','perfectly')
        assert tiers.index(found[1])+1==meta['tier'][j]
        bodies.append(body)
    assert meta['tier'][winner]>=meta['tier'][1-winner]
    return candidates,bodies,winner
def run():
    start=time.time()
    state=load(D/'status.json');assert state['overall_D0_passed'];pin(D/'summary.json',state['summary_sha256'])
    for f,digest in load(D/'summary.json')['evidence_sha256'].items():pin(D/f,digest)
    lock=load(D/'metadata/lock.json');header=re.compile(lock['prefix_regex'])
    for sub,meta in lock['files'].items():pin(D/'sources'/sub/'train.jsonl.gz',meta['sha256'])
    decon=load(D/'metadata/decontamination.json')
    pin(D/'withheld/freeze.json',decon['sample_frame_hash']);pin(D/'withheld/near-edges.txt',decon['near_edges_sha256'])
    pin(D/'withheld/eligible.json',load(D/'metadata/join.json')['eligible_sha256'])
    pin(D/'withheld/mirror-index.jsonl.gz',load(D/'metadata/verification.json')['mirrored_index_sha256'])
    ids=load(D/'withheld/freeze.json')['balanced'];assert len(set(ids))==len(ids)==14938
    allmeta=load(D/'withheld/eligible.json');records={k:allmeta[k] for k in ids}
    pref=fetch('preference',{v['pref_i'] for v in records.values()})
    feed=fetch('feedback',{v['feedback_i'] for v in records.values()})
    with gzip.open(D/'withheld/mirror-index.jsonl.gz','rt') as reader:
        mirrors={(r['pair'],r['order']):r for r in map(json.loads,reader)}
    assert len(mirrors)==2*len(ids)
    tok=AutoTokenizer.from_pretrained(str(REBUILD/'run/models/M1'),local_files_only=True)
    native=tok.backend_tokenizer
    assert native.truncation is None and native.padding is None
    labels={l:tok.encode(' '+l,add_special_tokens=False) for l in 'AB'}
    assert labels['A']!=labels['B'] and all(len(x)==1 for x in labels.values()) and tok.eos_token_id==128001
    safe=('5aa79808','a106913c','be1ca663','5f0b3219','84623fef','2d00418b','bbe7b0b5','4b8ce410','67d5f36e','30933d6c','a06da699','7d05d43e')
    small=[];lengths=[];bad=[];slots=collections.Counter();lowest_over=10**9;biggest=0;both=0;hists=collections.Counter()
    warn_special=[]; special=set(tok.all_special_ids)
    progress('independent_source_token_audit',pairs=len(ids))
    with gzip.open(OUT/'raw/views.jsonl.gz','wt',compresslevel=2) as file:
        for n,k in enumerate(ids):
            m=records[k];row=pref[m['pref_i']];c,body,winner=texts(row,feed[m['feedback_i']],m,header)
            views=[];n_over=0;this=[]
            for a,order in enumerate(('AB','BA')):
                b=1-a; label='AB'[int(winner!=a)]
                target=f'Review A: {body[a]}\nReview B: {body[b]}\nAnswer: {label}'
                mirror=mirrors[(k,order)]
                assert mirror==dict(pair=k,order=order,context=m['context_hash'],response=[hs(c[i]) for i in (a,b)],review=[hs(body[i]) for i in (a,b)],terminal=label,target_sha256=hs(target))
                rendered=render(tok,row['context'],c[a],c[b])
                p,y=[x.ids for x in native.encode_batch([rendered,rendered+target],add_special_tokens=True)]
                assert y[:len(p)]==p
                t=y[len(p):];assert tok.decode(t,clean_up_tokenization_spaces=False)==target and t[-1:]==labels[label]
                if special.intersection(t):warn_special.append([k,order,sorted(special.intersection(t))])
                t.append(tok.eos_token_id);L=len(p)+len(t);lengths.append(L);this.append(L)
                n_over+=int(L>4096);slots[label]+=1
                detail=dict(pair=k,order=order,source_row=m['pref_i'],feedback_row=m['feedback_i'],prefix_tokens=len(p),target_tokens=len(t),tokens=L,target_sha256=hs(target),
                  prefix_ids_sha256=h(canonical(p)),target_ids_sha256=h(canonical(t)),answer_id=t[-2],eos_id=t[-1],fits=L<=4096)
                file.write(json.dumps(detail,separators=(',',':'))+'\n')
                if L>4096:lowest_over=min(lowest_over,L)
                else:biggest=max(biggest,L)
                if k[:8] in safe:
                    views.append(dict(flip=bool(a),rendered=rendered,target=target,target_ids=t,tokens=L,answer_id=t[-2],prefix_ids_sha256=detail['prefix_ids_sha256']))
            if n_over:
                bad.append(dict(pair=k,AB=this[0],BA=this[1],band=m['winner_band'],row=m['pref_i']));both+=int(n_over==2);hists[m['winner_band']]+=1
            elif views:small.append(dict(pair=k,row=m['pref_i'],views=views))
            if n and n%3000==0:print(n,'pairs checked',flush=True)
    small=sorted(small,key=lambda x:safe.index(x['pair'][:8]))[:8];assert len(small)==8
    dump(OUT/'inputs/pairs.json',small);dump(OUT/'checks/over-cap.json',bad)
    lengths.sort()
    r=load(OLD/'inputs/replay.json');assert len(r['natural'])==1191 and len(r['block_positions'])==1277 and r['excluded']==dict(cap_hit=83,safety_excluded=3)
    r['block_positions']=[r['block_positions'][i%1277] for i in range((len(ids)+3)//4)]
    dump(OUT/'inputs/replay.json',r)
    result=dict(pairs=len(ids),views=len(lengths),mirror_readback_verified=True,targets_and_eos_verified=len(lengths),interior_special_tokens=warn_special,
       terminal_counts=slots,token_ids=labels,EOS=tok.eos_token_id,cap=4096,truncation=False,over_cap_pairs=len(bad),over_cap_directions=sum(x>4096 for x in lengths),both_directions_over=both,over_cap_by_band=hists,
       within_cap_pairs=len(ids)-len(bad),all_pairs_within_cap=not bad,min_over=lowest_over if bad else None,max_within_cap=biggest,max_sequence=max(lengths),
       token_lengths=dict(min=lengths[0],median=lengths[len(lengths)//2],p95=lengths[int(len(lengths)*.95)],max=lengths[-1]),
       max_smoke_sequence=max(v['tokens'] for item in small for v in item['views']),max_replay_tokens=max(v['answer_tokens'] for v in r['natural']),
       max_replay_total=max(v['prefix_tokens']+v['answer_tokens'] for v in r['natural']),smoke_selection='eight prespecified benign source keys, both views within cap; one disposable data block, one restore cursor',
       formal_schedule_blocks=len(r['block_positions']),last_block_independent_pairs=len(ids)%4,original_replay_positions=1277,replay_policy='cycle frozen 1277-position schedule unchanged',system_prompt=SYSTEM,
       decision_sha256=sha(DEC),frame_sha256=decon['sample_frame_hash'],mirror_sha256=sha(D/'withheld/mirror-index.jsonl.gz'),views_sha256=sha(OUT/'raw/views.jsonl.gz'),wall_s=time.time()-start)
    assert slots=={'A':14938,'B':14938}
    dump(OUT/'checks/data.json',result)
    print('data result',len(bad),result['over_cap_directions'],max(lengths),flush=True)
if __name__=='__main__':run()
