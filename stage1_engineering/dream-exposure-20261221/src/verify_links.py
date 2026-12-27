"""Independent inverted-index checks of earlier prompt keys, direct outcomes and sign intervals."""
from pathlib import Path
import hashlib,json,os,sys,math,unicodedata,collections
assert __debug__ and sys.flags.isolated and not os.environ['CUDA_VISIBLE_DEVICES']
R=Path(__file__).resolve().parents[1];C=R/'checks';E=R.parent;B=E/'judge-stage1-20261119/rebuild'
h=lambda x:hashlib.sha256(x).hexdigest()
read=lambda p:json.loads(p.read_bytes());f=lambda n:read(C/(n+'.json'))
Z=f('links')
for p,w in Z['pins'].items():assert h((R.parents[1]/p).read_bytes())==w
def get(w):
    t=unicodedata.normalize('NFKC',w).casefold().split()
    return ' '.join(t),set(' '.join(t[i:i+5])for i in range(len(t)-4))
def group(path):return [get(json.loads(x)['prompt'])for x in path.read_bytes().splitlines()]
def indexes(seq):
    exact=collections.defaultdict(set);words=collections.defaultdict(set)
    for i,(p,s) in enumerate(seq):
        exact[p].add(i)
        for z in s:words[z].add(i)
    return exact,words,seq
def count(query,index):
    p,s=query;a,b,rows=index
    ii=set(a.get(p,set()))
    possible=collections.Counter(j for z in s for j in b.get(z,()))
    for j,num in possible.items():
        other=rows[j][1]
        if len(s&other)/len(s|other)>=.8:ii.add(j)
    return len(ii)
ids={r['i']:r['j']for r in f('schedule')}
records=group(B/'run/data/iter1/D1/train.json')
groups={k:indexes(group(B/f'data/sft_data/{k}_train.jsonl'))for k in ['eft','ift']}
for k in ['D1','D2']:groups['iter0_'+k]=indexes(group(B/f'run/data/iter0/{k}/train.json'))
groups['all']=indexes(records)
checked=0
for layer in ['tail','earlier_review']:
    for q,r in Z['detail'][layer].items():
        text=records[ids[int(q)]]
        for name,search in groups.items():
            n=count(text,search)
            assert n==(r['prior'][name]if name!='all'else r['near_in_current']+1)
            checked+=1
u={r['i']:r for r in read(E/'dream-direction-20261221/checks/joined.json')}
s=read(B/'run/models/Mf1/checkpoint-123/trainer_state.json')['log_history']
M=read(E/'dream-pair-shift-20261216/inputs/mapping.json')
early,late=[{a['id']:a['answers']for a in read(E/f'dream-pair-shift-20261216/raw/{t}.json')['rows']}for t in ['M1','Mf1']]
order=f('schedule')
by_id={v['i']:v for v in order[:3936:8]if v['i']in u}
selected=Z['detail']['local'];assert set(by_id)==set(i['i']for i in selected)
clear=[]
for row in selected:
    i=row['i'];k=str(i);q=u[i];step=by_id[i]['step']
    assert q['label']==row['independent_review'] and q['alert']==row['predicted_alert'] and row['step']==step
    assert (q['H'],q['R'],q['B'])==tuple(row['answer']) and M[k]['prompt_cut']==row['cut']
    a=s[step-1]['rewards/accuracies']
    positive=True if a==1 else False if a==0 else None
    assert row['prior_sign']is positive and 4*a==row['k']
    assert row['strict']==(q['label']=='-' and q['H']=='NN' and q['R']=='YY')
    assert row['repeated']==(row['strict'] and q['second']=='-'and q['B']=='NN')
    def gap(s):return s[0]['logp']-s[1]['logp']
    assert abs(gap(late[k])-gap(early[k])-row['dpo_final'])<1e-8
    if row['strict']and positive and not row['cut'] and row['no_selected_history_hit']:
        clear.append(i);assert not row['predicted_alert'] and row['dpo_final']>0
assert len(clear)==Z['sign_summary']['strict_clean']['pre_and_final']==2
idx=Z['sign_summary']['direction_primary'];m=idx['advantaged'];n=idx['n'];bl,bh=idx['interval']
prob=lambda v,p:math.comb(n,v)*p**v*(1-p)**(n-v)
assert abs(sum(prob(v,bl)for v in range(m,n+1))-.025)<1e-10
assert abs(sum(prob(v,bh)for v in range(m+1))-.025)<1e-10
out=dict(passed=True,measured_local=len(selected),checks_inverted=checked,cases=clear,code=h(Path(__file__).read_bytes()),no_model=True)
b=(json.dumps(out,sort_keys=True,indent=1)+'\n').encode();r=C/'independent-links.json'
if not r.exists():r.write_bytes(b)
assert r.read_bytes()==b
print(out)
