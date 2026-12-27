"""CPU-only: tie D1 to D2 with the original filtered extrema. No text or per-item predictions exported."""
from pathlib import Path
import sys,os,json,hashlib,collections
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name;B=E/'judge-stage1-20261119/rebuild';S=B/'src/frozen/src'
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
pins={}
def h(b):return hashlib.sha256(b.encode() if isinstance(b,str) else b).hexdigest()
def take(f,want=None):
    b=f.read_bytes();v=h(b)
    if want: assert v==want,f
    pins[str(f.relative_to(P))]=v
    return b
def put(name,v):
    f=R/'checks'/name
    b=(json.dumps(v,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if not f.exists():
        with f.open('xb') as g:g.write(b)
    assert f.read_bytes()==b
def setup():
    take(A/'DECISION.md');take(Path(__file__))
    take(S/'score_validation.py','914eaa458b88a09b22b3f074a5eb55b5fc37c04eb6bcfc06643e5ddd2f44fdb9')
    take(S/'length_pairing.py','9af69ded1f0a230f620250e4276acfa9370ac8ea9d04e2c4048e084202d2e3d8')
    take(S/'build_pairs.py','2fcf35d511bf816c13c2049060652cf53a2940f30482b873a6c546a9cbd99b1e')
    take(B/'src/run_chain.py','8ff9eff13c2346292b1428aa7d95d8ac0513f7d5ccc7022de5e8b2b89b484abb')
    manifest=json.loads(take(B/'run-files-sha256.json','ed9897d87870665353022009ee84e545c7b39a437a09f8c8ef934d04ac5448aa'))
    phase=E/'dream-claim-20261221'
    m={x:v for v,x in (s.split(maxsplit=1) for s in take(phase/'SHA256SUMS','482b66a2cc66737f581ef805dbf5ef7449405bb2ef37a2abffc3fb4c8c0889b6').decode().splitlines())}
    old=json.loads(take(phase/'checks/past-rows.json',m['./checks/past-rows.json']))
    pilot=E/'dream-feasibility-20261215'
    pi={x.removeprefix('./'):v for v,x in (s.split(maxsplit=1) for s in take(pilot/'SHA256SUMS','b5db8cd5ac1e841e30ca83678c6ae103f3fc09c7948caf2a058b83e1e258fcd3').decode().splitlines())}
    pre=json.loads(take(pilot/'admission.json',pi['admission.json']))
    def raw(key):return take(B/'run'/key,manifest[key])
    for k,v in pre['inputs'].items():assert manifest[k]==v
    source=[json.loads(raw('data/iter1/1_'+name+'_judgement.json'))for name in ('chosen','rejected','future')]
    assert all(len(x)==5000 for x in source+[old])
    train=[];stats=[]
    for k in ['data/iter1/D1','data/iter1_future_tie_charcap_distinct/D2']:
        data=raw(k+'/train.json'); table=[json.loads(x) for x in data.splitlines()]
        s=json.loads(raw(k+'/stats.json'))
        assert len(table)==s['n_pairs'] and s['n_prompts']==5000 and s['max_chosen_characters']==2500
        assert s['drop_invalid_scores'] and s['strict_score_gap'] and s['rejected_tie_break']=='current'
        assert s['pair_selection']=='future_tie_charcap_distinct' and s['require_different_text' if 'require_different_text' in s else 'require_distinct_text']
        train.append(table);stats.append(s)
    assert [len(x)for x in train]==[3965,3903]
    return old,source,train,stats,pre
def generate():
    old,source,train,stats,pre=setup()
    sys.path.insert(0,str(S))
    from length_pairing import select_first_distinct_pair
    from score_validation import remove_invalid_candidates
    def pack(m):
        if not m['valid']:return dict(reason=m['reason'])
        u,v=m['chosen'],m['rejected']
        a,b=u['text'],v['text']
        return dict(H=h(a),R=h(b),h=len(a),r=len(b),hi=u['score'],lo=v['score'],s=v['source'],pos=u['source'],d=len(a)-len(b))
    rows=[];index=[0,0]
    for i,(o,c,r,f) in enumerate(zip(old,*source,strict=True)):
        question=c['prompt'];assert o['i']==i and question==r['prompt']==f['prompt'] and h(question)==o['q']
        assert all(len(x['responses'])==7 for x in (c,r,f))
        current,past,future=map(remove_invalid_candidates,(c,r,f))
        empty=dict(responses=[],scores=[])
        def solve(R0,F=None):
            return pack(select_first_distinct_pair(current,R0,F,max_chosen_characters=2500))
        m1=solve(empty)
        for raw,base in [(m1,o['M1'])]:
            assert {k:v for k,v in raw.items() if k!='pos'}==base
        x=solve(past);y=solve(past,future);z=solve(empty,future)
        assert {k:v for k,v in x.items() if k!='pos'}==o['D1']
        for j,p in enumerate((x,y)):
            if 'd'in p:
                doc=train[j][index[j]]
                assert doc['prompt']==question
                for field,key in [('chosen','H'),('rejected','R')]:
                    assert doc[field][-2]['content']==question and h(doc[field][-1]['content'])==p[key]
                index[j]+=1
        a=max(current['scores'],default=-1);b=max(future['scores'],default=-1)
        route='NA' if 'd' not in y else 'current' if y['pos']=='Mi' else 'strict' if b>a else 'tie5' if b==5 else 'tie_other'
        rows.append(dict(i=i,g=o['class_id'],single=o['single'],D1=x,D2=y,D2_no_past=z,D1_no_past=m1,route=route,high_M1=a,high_Mf1=b))
    assert index==[3965,3903]
    for tab,k in zip(stats,('D1','D2'),strict=True):
        assert sum(r[k].get('s')=='M0' for r in rows)==tab['rejected_from_M0']
        assert sum(r[k].get('s')=='Mi' for r in rows)==tab['rejected_from_Mi']
        assert sum(r[k].get('reason')=='nonpositive_score_gap'for r in rows)==tab['filtered_equal_score_pairs']
        assert sum(r[k].get('reason')=='no_chosen_within_character_limit'for r in rows)==tab['filtered_no_chosen_within_character_limit']
        assert sum(r[k].get('reason')=='no_distinct_text_pair'for r in rows)==tab['filtered_no_distinct_text_pairs']
    assert stats[1]['chosen_from_Mf_by_tie']==sum(r['route'].startswith('tie')for r in rows)
    sub=pre['rows']
    assert len(sub)==100
    for k in sub:
        r=rows[k['idx']];x,y=r['D1'],r['D2']
        assert ('d'in x)==k['D1'] and ('d'in y)==k['D2'] and k['changed_if_joint']==('d'in x and 'd'in y and x['H']!=y['H'])
    return rows
def cmp(x,y):
    if 'd' not in x:return 'new' if 'd' in y else 'out'
    if 'd' not in y:return 'lost'
    return { (False,False):'same',(False,True):'R',(True,False):'H',(True,True):'both'}[(x['H']!=y['H'],x['R']!=y['R'])]
def stats(q):
    q=[x for x in q if 'd'in x]
    if not q:return {'n':0}
    return dict(n=len(q),past=sum(x['s']=='M0'for x in q),signed=sum(x['d']for x in q),absolute=sum(abs(x['d'])for x in q),
          gt100=sum(x['d']>100 for x in q),near=sum(abs(x['d'])<=100 for x in q),gap1=sum(x['hi']-x['lo']==1 for x in q),
          hi5=sum(x['hi']==5 for x in q),future=sum(x['pos']=='Mf' for x in q),mean_signed=sum(x['d']for x in q)/len(q),
          mean_absolute=sum(abs(x['d'])for x in q)/len(q))
def panel(rows):
    n=len(rows);cnt=collections.Counter
    a=[r['D1']for r in rows];b=[r['D2']for r in rows];c=[r['D2_no_past']for r in rows]
    d=[z if 'd'in r['D1_no_past'] and 'd'in y else y for r,y,z in zip(rows,b,c,strict=True)]
    e=[z if 'd'in z and 'd'in y else y for y,z in zip(b,c,strict=True)]
    def cross(l,r):return cnt(map(cmp,l,r))
    def transition(stage1,stage2):
        return cnt(((x['s'] if 'd'in x else 'out')+'--'+(y['s'] if 'd'in y else 'out'))for x,y in zip(stage1,stage2,strict=True))
    def why(l,r):
        return cnt(j['reason'] for i,j in zip(l,r,strict=True)if 'd'in i and 'd'not in j)
    return dict(n=n,D1=stats(a),D2=stats(b),D2_no_past=stats(c),shared_fallback=stats(d),D2_fallback=stats(e),
          D1_to_D2=cross(a,b),no_past_vs_D2=cross(c,b),D2_to_shared=cross(b,d),D2_to_own=cross(b,e),shared_to_own=cross(d,e),
          routes=cnt(r['route']for r in rows),sources=transition(a,b),eligibility=transition([x['D1_no_past'] for x in rows],c),
          switch_reason=why(a,b),new_reason=why(b,a),disabled_could_revive=why(c,b),
          joint_score_equal=sum(x['hi']==y['hi']for x,y in zip(a,b,strict=True)if 'd'in x and 'd'in y),
          joint_future_changed=sum(x['H']!=y['H'] and r['route'].startswith('tie') for x,y,r in zip(a,b,rows,strict=True)if 'd'in x and 'd'in y),
          same_past_reject=sum(x['R']==y['R'] and x['s']==y['s']=='M0'for x,y in zip(a,b,strict=True)if 'd'in x and 'd'in y))
def main():
    rows=generate()
    parts={k:panel([r for r in rows if (k=='all' or (k=='singleton' and r['single']) or k==r['g'])]) for k in ['all','singleton','replace_R','same','added','neither']}
    put('cross-rows.json',rows)
    put('cross.json',dict(inputs=pins,rows=h((R/'checks/cross-rows.json').read_bytes()),strata=parts))
    for k,t in parts.items():print(k,t['D1_to_D2'],t['no_past_vs_D2'],t['D2_to_shared'],t['shared_to_own'])
    print('retention',parts['all']['routes'],parts['all']['switch_reason'],parts['all']['new_reason'])
if __name__=='__main__':main()
