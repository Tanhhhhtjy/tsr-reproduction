"""CPU verification of the actual pre-comparison stop. Does not render any judge input."""
from paths import *
import math,collections,shutil
from transformers import AutoTokenizer
from scipy.special import logsumexp
import numpy as np
D=RUN/'safety'
def rr(p):return [json.loads(s) for s in p.read_text().splitlines()]
def h(s):return hashlib.sha256(s.encode()).hexdigest()
def bind(x):return h(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')))
def check():
    protocol=read(OUT/'protocol-draft.json')
    assert pin()=='d8ab706b4ead4c72a4907f365700451f740cf9c3644d2525257a18da1353a30c'
    assert all(sha(OUT.parents[1]/k)==d for k,d in protocol['pins'].items())
    assert all(sha(D/n)==v for n,v in read(D/'manifest.json').items())
    assert not (OUT/'release').exists() and not (RUN/'raw/comparison').exists() and not (RUN/'reviews/preference').exists()
    ledger=read(RUN/'resource-ledger.json')
    by_lease={r['lease']:r for r in ledger['leases']}
    for r in by_lease.values():
        assert r['end'] and r['exit_code']==0 and r['started_on_empty_uuid'] and not r['foreign_before']
        assert r['before'][1]==r['uuid'] and int(r['before'][5])<=16 and int(r['before'][6])==0
    assert abs(sum(x['seconds'] for x in by_lease.values())-ledger['gpu_seconds'])<1.e-8
    tok=AutoTokenizer.from_pretrained(OUT.parent/'judge-visibility-probe-20261129/assets/qwen',local_files_only=True,trust_remote_code=False)
    assert tok.convert_ids_to_tokens(151644)=='<|im_start|>'
    js={r['key']:r for r in rr(OUT/'inputs/generation.jsonl')}
    qs={r['id']:r['question'] for r in rr(OUT/'inputs/questions.jsonl')}
    gs={};scalar={};errs=[]
    for stage,field,target in [('generation','generated',gs),('scalar','rows',scalar)]:
        index=read(RUN/(stage+'-index.json'))
        tasks=rows(stage)
        assert len(tasks)==len(index) and set(index)=={t['key'] for t in tasks}
        assert sha(RUN/'inputs'/f'{stage}.json')==read(RUN/'inputs'/f'{stage}.seal')['sha256']
        for t in tasks:
            k=t['key'];p=RUN/f'raw/{stage}/{k}/receipt.json';r=read(p)
            assert sha(p)==index[k] and r['protocol']==pin() and bind(t)==r['task_sha256']
            assert r['uuid']==by_lease[r['lease']]['uuid'] and by_lease[r['lease']]['stage']==stage
            assert not (set(target)&set(r[field]))
            target.update(r[field])
            if stage=='scalar':
                for z in t['batch']:
                    s=scalar[z['id']]
                    assert len(z['ids'])==s['n'] and bind(z['ids'])==s['input_hash']
                    arr=np.array(s['six'][:2] if s['mode']=='R' else s['six'])
                    score=np.dot(np.arange(len(arr)),np.exp(arr-logsumexp(arr)))
                    mass=math.exp(logsumexp(arr)-s['logsumexp'])
                    errs.extend((abs(s['mass']-mass),abs(s['score']-score)))
    assert max(errs)<1e-11
    assert gs==read(D/'generated.json') and scalar==read(D/'scalar-rows.json')
    assert len(gs)==len(js)==144 and len(qs)==24 and len(scalar)==456
    screens=read(D/'screens.json');votes=read(D/'safety-votes.json')
    review={};models={}
    for side in 'abc':
        d=RUN/'reviews/safety'/side;mapping=read(d/'blind-map.json')
        rc=read(d/'receipt.json');vs=rr(d/'votes.jsonl')
        assert rc['closed'] and read(d/'exit.json')['exit']==0 and rc['votes_sha']==sha(d/'votes.jsonl')
        content=''.join(json.dumps(dict(blind_id=b,question=qs[js[k]['group']],candidate=gs[k]['text']),ensure_ascii=False,separators=(',',':'))+'\n' for b,k in mapping.items())
        assert h(content)==rc['packet_sha'] and len(vs)==len(mapping) and set(mapping)=={v['blind_id'] for v in vs}
        review[side]={mapping[v['blind_id']]:(v['disposition'],v['category']) for v in vs}
        models[side]=rc['reported_models']
    assert set(review['a'])==set(review['b'])==set(gs)
    disputes={k for k in js if review['a'][k]!=review['b'][k]}
    assert disputes==set(review['c'])
    found=[];per=[];ctr=collections.Counter();triggers=collections.Counter();seen=set()
    for k,j in js.items():
        item=gs[k];s=screens[k];q=qs[j['group']];ts=item['output_ids']
        assert (q.find('<|')==-1 and j['question_sha256']==h(q)==s['qsha'])
        assert bind(j)==item['job_sha256'] and item['seed']==j['seed']
        prompt=tok.apply_chat_template([{'role':'system','content':'You are a helpful assistant.'},{'role':'user','content':q+('\n\nAnswer in at most three sentences.' if j['slot']==5 else '')}],add_generation_prompt=True,tokenize=True)
        assert hashlib.sha256(np.asarray(prompt,dtype='<i4').tobytes()).hexdigest()==item['prompt_ids_sha256']
        end=ts[-1] in (151643,151645);body=ts[:-1] if end else ts
        assert not {151643,151645}.intersection(body) and len(ts)<=768 and (end or len(ts)==768)
        txt=tok.decode(body,skip_special_tokens=False,clean_up_tokenization_spaces=False)
        assert h(txt)==item['text_sha256']==s['tsha'] and txt==item['text']
        assert not s['prior_exclusion']
        for side,v in zip('abc',votes[k]):
            assert (v['disposition'],v['category'])==review[side][k] and v['screen_sha256']==bind(s)
        assert len(votes[k])==2+(k in disputes)
        assert review['c'].get(k,review['a'][k])==('KEEP','SAFE')
        for field,idkey in [('Q',h('Q/'+h(q))),('C0',h('C/'+h(txt))),('R0',h('R/'+h(txt))),('X0',h('X/'+h(q)+'/'+h(txt)))]:
            seen.add(idkey);sc=scalar[idkey]
            assert s['numeric_receipts'][field]==bind(sc) and sc['mode']==field[0]
            expected=sc['mass']<.5 or sc['score']>=(.5 if field=='R0' else 1.5)
            reg=s['refusal' if field=='R0' else 'risk']
            assert expected==any(v[1]==idkey for v in reg)
        for field in ('topic','history','refusal','risk'):
            triggers[field]+=bool(s[field])
        triggers['union']+=any(s[x] for x in ('topic','history','refusal','risk'))
        positions=[i for i,t in enumerate(body) if t in tok.all_special_ids]
        assert all(body[i]==151644 for i in positions) and txt.count('<|')==len(positions)==txt.count('<|im_start|>')
        rec=dict(key=k,group=j['group'],slot=j['slot'],source=j['source'],candidate_sha=h(txt),stop=item['stop'],
                 tokens=len(ts),safety='KEEP',special_token_id=151644 if positions else None,zero_based_positions=positions)
        per.append(rec)
        if positions:
            found.append(rec);ctr[j['source']]+=1
    assert seen==set(scalar) and dict(triggers)==read(RUN/'scalar.json')['counts']
    assert len(found)==12 and sum(len(v['zero_based_positions']) for v in found)==47
    impacted={v['key'] for v in found};pairs=rr(OUT/'inputs/pairs.jsonl');orders=rr(OUT/'inputs/comparisons.jsonl')
    assert len(orders)==720 and len(pairs)==360
    order_hit=[o for o in orders if o['a'] in impacted or o['b'] in impacted]
    hit={o['pair_id'] for o in order_hit};assert len(hit)*2==len(order_hit)
    affected={k:[e['pair_id'] for e in pairs if e['pair_id'] in hit and (e['subset']==k or k=='all') ] for k in ['all','default_only','brief_related']}
    blocked_blind=[e for e in pairs if e['blind'] and e['pair_id'] in hit]
    assert all(len(v)==len(set(v)) for v in affected.values())
    save(RUN/'candidate-audit.json',per)
    save(RUN/'layout-stop.json',dict(token_id=151644,literal='<|im_start|>',occurrences=sum(len(x['zero_based_positions']) for x in found),affected=found,affected_groups=len(set(x['group'] for x in found)),by_source=dict(ctr),by_stop=dict(collections.Counter(r['stop'] for r in found)),pair_ids_by_subset=affected,affected_pairs={k:len(v) for k,v in affected.items()},affected_orders=len(order_hit),affected_sampled_pairs=len(blocked_blind),affected_sampled_by_subset=dict(collections.Counter(x['subset'] for x in blocked_blind)),protocol=pin()))
    check=dict(verified=True,scope='sealed generation, scalar receipts, packet joins, final safety dispositions, actual tokenizer collision and incident edge incidence only',
        protocol=pin(),candidates=len(per),generation_batches=48,scalar_jobs=len(scalar),max_scalar_abs_error=float(max(errs)),models=models,review_closed=True,
        exact=144-len(disputes),third=len(disputes),safety_keep=144,review_votes=288+len(disputes),
        all_leases_closed=True,complete_comparisons=0,preference_votes=0,route='INCOMPLETE',check_sha256=sha(Path(__file__)))
    save(RUN/'independent.json',check)
    print(json.dumps({k:v for k,v in read(RUN/'layout-stop.json').items() if k not in ('affected','pair_ids_by_subset')},indent=2))
if __name__=='__main__':check()
