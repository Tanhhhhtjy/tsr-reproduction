"""Select 24 allowed training pairs by hash, excluding all evaluation text hashes."""
import gzip,sys
from pairprobe import *
from build_inputs import SAFETY,SEAL,save,h

def main():
    sys.path.insert(0,str(SAFETY/'closed-generator-audit/src'))
    from restored_guard import Admission
    from corpus import PREF,V,BLOCKS
    guard=Admission.from_seal(SEAL)
    ix=[json.loads(l) for l in (OUT/'pair-index.jsonl').read_text().splitlines()]
    blocked={v['question_sha256'] for v in ix}|{s for v in ix for s in v['candidate_sha256']}
    prog={v['key']:v for v in json.loads((V/'data/train-directions.json').read_bytes())}
    unit={u['id']:u for u,i in guard.index.values() if i==0 and u['cohort'] in ('human','program')}
    selected=[]; micro=[]
    with gzip.open(PREF,'rt') as f: humans=[json.loads(l) for l in f]
    for typ in ('human','program'):
        n=0
        for k in sorted((k for k in unit if unit[k]['cohort']==typ),key=lambda k:h('20261209/micro/v1',k)):
            u=unit[k]
            if blocked.intersection([u['question'],*u['targets']]):continue
            if typ=='program':
                a,b=(prog[t] for t in u['keys']);q=a['question'];ts=[v['target'] for v in (a,b)]
                assert b['question']==q
            else:
                v=humans[int(k.split('/')[1])];q=v['prompt'];ts=[v['response_1'],v['response_2']]
            for i,t in enumerate(u['keys']):
                assert guard.dispatch('render',t,k,q,ts,lambda _,q,t:t)==ts[i]
            tmp=[]
            for a,b,name in [(0,1,'AB'),(1,0,'BA')]:
                ids,m,pos,spans=layout(q,ts[a],ts[b])
                tmp.append((ids,m,pos,name))
            if max(len(x[0]) for x in tmp)+CAP>4096:continue
            pid=h('micro',k);blocked.update([u['question'],*u['targets']]);selected.append(dict(id=k,pair_id=pid,question_sha=u['question'],candidate_sha=u['targets'],keys=u['keys']))
            for ids,m,pos,name in tmp:
                np.savez(OUT/'formal/inputs'/f'{pid}-{name}.npz',ids=np.array(ids,dtype='<i4'),mask=np.array(m,dtype='u1'))
                micro.append(dict(pair_id=pid,order=name,panel='micro',physical=len(ids),ids_i32le_sha=tid_hash(ids),mask_u8_sha=digest(bytes(m)),rope_i32le_sha=tid_hash(pos)))
            n+=1
            if n==12:break
        assert n==12
    save('checks/micro-selection.json',dict(units=selected,selection='12 admitted human + 12 admitted program; per cohort ascending SHA of compact ["20261209/micro/v1", unit_id]; disjoint question and target bytes; fit in context',seal=SEAL))
    save('micro-layouts.jsonl',micro,True)
if __name__=='__main__':main()
