"""Build deterministic signed-input manifests and private review packets; never load model weights."""
import json
import os
import sys
import numpy as np
from collections import Counter, defaultdict
from pathlib import Path
from itertools import combinations
from statistics import median
from pairprobe import (ROOT, ENG, OUT, BASE, CAP, PROMPT, EDGES, compact, digest,
                       filehash, tid_hash, encode, layout, group_stats)

H=ENG/'judge-score-cal-20261208'
SAFETY=H/'safety-revision-2'
VIS=ENG/'judge-qwen-self-20261130'
VERIFY=ENG/'judge-verify-then-score-20261206'
CLOSED=ENG/'judge-verify-cal-20261207/data'
SEAL='9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01'
PINS={}
def load(p):
    p=Path(p)
    b=p.read_bytes()
    PINS[str(p.relative_to(ROOT))]=digest(b)
    return json.loads(b)

def save(name,obj,lines=False):
    dst=OUT/name
    dst.write_text(''.join(compact(r)+'\n' for r in obj) if lines else json.dumps(obj,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    if name.startswith(('packets/','private/')):
        dst.chmod(0o600)

def h(*v):
    return digest(compact(list(v)).encode())

def packets(pool):
    # A reproducible fixed hash determines sample membership; separate private keys blind each reviewer.
    keyfile=OUT/'private/reviewer-blinding-keys.json'
    if not keyfile.exists():
        import secrets
        save('private/reviewer-blinding-keys.json',{r:secrets.token_hex(32) for r in ('a','b')})
    salts=json.loads(keyfile.read_bytes())
    selected=[]
    for gid,(q,ts,keys) in sorted(pool.items()):
        picked=sorted(EDGES,key=lambda ij:h('pairwise-20261209/select/1',gid,*ij))[:5]
        selected.extend((gid,i,j,q,ts[i],ts[j]) for i,j in picked)
    for reader in ('a','b'):
        rows=[]; withheld=[]; salt=salts[reader]
        for gid,i,j,q,a,b in sorted(selected,key=lambda t:h(salt,'order',*t[:3])):
            pid=h('pool',gid,i,j)
            bid=h(salt,'blind-id',pid)[:24]
            flip=int(h(salt,'side',pid),16)%2
            rows.append(dict(blind_id=bid,question=q,response_a=(a,b)[flip],response_b=(b,a)[flip]))
            withheld.append(dict(blind_id=bid,pair_id=pid,group=gid,canonical_slots=[i,j],visible_A_is_canonical_B=bool(flip)))
        assert len(set(x['blind_id'] for x in rows))==75
        save('packets/reviewer-'+reader+'.jsonl',rows,True)
        save('private/map-'+reader+'.json',withheld)
    maps=[json.loads((OUT/f'private/map-{r}.json').read_bytes()) for r in 'ab']
    assert {v['pair_id'] for v in maps[0]}=={v['pair_id'] for v in maps[1]}
    assert not ({v['blind_id'] for v in maps[0]} & {v['blind_id'] for v in maps[1]})
    assert [v['pair_id'] for v in maps[0]]!=[v['pair_id'] for v in maps[1]]
    assert set(Counter(v['group'] for v in maps[0]).values())=={5}

def main():
    (OUT/'private').chmod(0o700)
    os.umask(0o077)
    sys.path.insert(0,str(SAFETY/'closed-generator-audit/src'))
    from restored_guard import Admission
    guard=Admission.from_seal(SEAL)
    co=load(SAFETY/'supplement/cohorts.json')
    pt=load(VERIFY/'public/truth.json')
    ptby={v['id']:v for v in pt['public']}
    at={v['id']:v for v in load(VERIFY/'truth.json') if v['group']=='anchor'}
    source_rows=load(CLOSED/'blind-directions.json')
    closed_by_key={r['key']:r for r in source_rows}
    refs=load(CLOSED/'held-mapping.json')
    cp={frozenset(v['keys']):v for v in refs}
    index=[];bindings=[];labels={};pool={}
    def admit(keys,q,ts,panel):
        u=guard.index[keys[0]][0]
        assert u['keys']==list(keys) and u['cohort']==('sealed' if panel=='closed' else panel)
        for k,t in zip(keys,ts):
            assert guard.dispatch('evaluate',k,u['id'],q,ts,lambda k,q,t:t)==t
    def pair(panel,gid,i,j,q,ts,keys,truth):
        pair_id=h(panel,gid,i,j)
        labels[pair_id]=truth
        index.append(dict(pair_id=pair_id,panel=panel,group=gid,slots=[i,j],keys=[keys[i],keys[j]],
                          question_sha256=digest(q.encode()),candidate_sha256=[digest(ts[x].encode()) for x in (i,j)]))
        sh=[]
        for name,s,t in [('AB',i,j),('BA',j,i)]:
            ids,mask,pos,spans=layout(q,ts[s],ts[t],panel=='anchor')
            np.savez(OUT/'formal/inputs'/f'{pair_id}-{name}.npz',ids=np.array(ids,dtype='<i4'),mask=np.array(mask,dtype='u1'))
            offsets=[(k,w) for k,n,w in spans]
            assert mask[-1]==1 and len(ids)==len(mask)==len(pos) and ids[spans[1][0]:spans[1][0]+spans[1][1]]==encode(compact(ts[s]))
            assert ids[spans[2][0]:spans[2][0]+spans[2][1]]==encode(compact(ts[t]))
            assert len(ids)+CAP<=4096
            bindings.append(dict(pair_id=pair_id,panel=panel,order=name,keys=[keys[s],keys[t]],physical=len(ids),attended=sum(mask),
                                 spans=spans,ids_i32le_sha=tid_hash(ids),mask_u8_sha=digest(bytes(mask)),rope_i32le_sha=tid_hash(pos)))
            sh.append((len(ids),sum(mask),offsets,pos))
        assert sh[0]==sh[1]
    for panel,ref in [('public',ptby),('anchor',at)]:
        for gid in co[panel+'_ids']:
            v=ref[gid];rows=[load(VIS/f'amended/inputs/{gid}/{x}.json') for x in (0,1)]
            q=rows[0]['question'];ts=[row['target'] for row in rows];keys=v['keys']
            assert rows[1]['question']==q
            admit(keys,q,ts,panel)
            truth={'winner':v['winner'] if panel=='public' else v['winner_slot'],'source':gid}
            if panel=='public':
                lens=[len(t) for t in ts];delta=lens[truth['winner']]-lens[1-truth['winner']]
                assert lens==v['lengths'] and delta!=0 and v['short']==(delta<0) and v['near']==(5*abs(delta)<=max(lens))
                truth.update(short=v['short'],near=v['near'],long=not v['short'])
            pair(panel,gid,0,1,q,ts,keys,truth)
    units={guard.index[k][0]['id']:guard.index[k][0] for k in closed_by_key}
    for gid,u in sorted(units.items()):
        keys=u['keys'];rows=[closed_by_key[k] for k in keys];q=rows[0]['question'];ts=[r['target'] for r in rows]
        assert rows[1]['question']==q
        admit(keys,q,ts,'closed')
        v=cp[frozenset(keys)]
        pair('closed',gid,0,1,q,ts,keys,dict(view=v['id'],source=v['source'],variant=v['variant'],family=v['family'],style=v['style'],winner=keys.index(v['keys'][v['winner_slot']])))
    qs={r['id']:r['question'] for r in load(VIS/'evidence/self-prompts.json')}
    pooltruth={r['id']:r['slots'] for r in pt['pool']}
    uc={r['key']:r for r in load(H/'postmortem/pool-candidates.json')}
    edges=Counter();gr=Counter()
    for gid in co['pool_ids']:
        slots=pooltruth[gid];keys=[s['key'] for s in slots];q=qs[gid]
        gen=load(VIS/f'amended/raw/Qwen/unique/{gid}/generation/receipt.json')['slots']
        assert [v['slot'] for v in gen]==[s['slot'] for s in slots]==list(range(7))
        ts=[r['text'] for r in gen];admit(keys,q,ts,'pool')
        assert all(s['chars']==len(t) and s['strip_sha']==digest(t.strip().encode()) and s['nonblank']==bool(t.strip()) for s,t in zip(slots,ts))
        pool[gid]=(q,ts,keys)
        us=[uc[k]['readout']['raw_verify'][1] for k in keys]
        for i,j in EDGES:
            pair('pool',gid,i,j,q,ts,keys,{'slots':[i,j]})
            for th in (.10,.30):
                edges[str(th)]+=abs(us[i]-us[j])>=th
        hi=max(us);lo=min(us)
        legal=any(us[i]==hi and len(ts[i])<=2500 and us[j]==lo and hi>lo and ts[i].strip()!=ts[j].strip() for i in range(7) for j in range(7))
        gr['legal']+=legal;gr['wide']+=bool(legal and hi-lo>=.30)
    feasible=sorted(gid for gid,(_,ts,_) in pool.items() if any(len(t)<=2500 for t in ts))
    assert feasible==sorted(co['feasible_pool_ids']) and gr=={'legal':7,'wide':0}
    assert len(labels)==975 and len(bindings)==1950
    assert len({v['source'] for v in labels.values() if 'variant' in v})==192
    packets(pool)
    save('private/labels.json',labels)
    save('pair-index.jsonl',index,True)
    save('layout-bindings.jsonl',bindings,True)
    bypanel={}
    for panel in ('closed','anchor','public','pool'):
        lens=[r['physical'] for r in bindings if r['panel']==panel]
        bypanel[panel]=dict(requests=len(lens),max_input=max(lens),with_generation=max(lens)+CAP,median_input=median(lens),over_4096=sum(n+CAP>4096 for n in lens))
    save('checks/layout.json',dict(panels=bypanel,prompt_tokens=len(encode(PROMPT)),prompt_sha256=digest(PROMPT.encode()),old_edge_counts=dict(edges),old_native_pool=dict(gr),feasible_groups=feasible,public_slices={s:sum(v.get(s,False) for v in labels.values()) for s in ('short','near','long')},safety_seal=SEAL,
        hash_encoding='ids/rope signed int32 little endian, attention mask uint8; candidate/question SHA256 unnormalized UTF-8'))
    for name in ('tokenizer.json','tokenizer_config.json','config.json','generation_config.json','model.safetensors.index.json'):
        p=BASE/name;PINS[str(p.relative_to(ROOT))]=filehash(p)
    for p in [ROOT/'analysis/judge-pairwise-probe-20261209/DECISION.md',ROOT/'analysis/judge-pairwise-probe-20261209/PROBE.md',
              H/'safety-revision-2/supplement/control-rows.json',*[H/f'numerical-run/panels/{s}.json' for s in ('closed','public','pool')],
              SAFETY/'closed-generator-audit/protocol-supplement.json',END_ASSET]:
        PINS[str(p.relative_to(ROOT))]=filehash(p)
    save('checks/source-hashes.json',PINS)
    print(json.dumps(bypanel));print('archive edge counts',edges)
END_ASSET=ENG/'judge-oracle-reference-20261204/checks/assets.json'
if __name__=='__main__':main()
