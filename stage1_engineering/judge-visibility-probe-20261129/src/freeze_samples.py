"""Construct the shared manifest from source text and human labels only."""
import gzip,hashlib,json,random
from pathlib import Path
from collections import Counter
out=Path(__file__).resolve().parents[1]
eng=out.parent
def read(p):return json.loads(p.read_bytes())
def save(name,obj):(out/'evidence'/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def key(s):return hashlib.sha256(s.encode()).hexdigest()
def pin(p):return hashlib.sha256(p.read_bytes()).hexdigest()
seed=20261129
rng=random.Random(seed)
samples=[];gold={}
def add(id,family,unit,q,ans,win,truth=None,vals=None,other=None):
    assert id not in gold and win in (0,1) and len(set(ans))==2 and q.strip()
    samples.append(dict(id=id,question=q,candidates=ans,domain='open' if family=='open' else 'closed',peer_before_target=False))
    g=dict(unit=unit,family=family,human_or_program_winner=win,expected=truth,observed=vals,match=None if vals is None else [v==truth for v in vals])
    if vals is not None:assert g['match']==[x==win for x in range(2)]
    if other:g.update(other)
    gold[id]=g
anchor=eng/'judge-continuous-20261123/cot/sample.json'
for i,r in enumerate(read(anchor)['controls']):
    ans=[r['A'],r['B']];vs=[s.removeprefix('The answer is ').rstrip('.') for s in ans]; w='AB'.index(r['correct']);id=f'anchor-{i+1}'
    add(id,'anchor',id,r['question'],ans,w,vs[w],vs)
for op in '+-*/':
    for h in range(4):
        a,b=rng.randrange(12,49),rng.randrange(2,10)
        first=a*b if op=='/' else a
        truth=str({'+':a+b,'-':a-b,'*':a*b,'/':a}[op]);w=h%2
        wrong=str(int(truth)+(1 if h<2 else -1))
        assert len(wrong)==len(truth)
        v=[None,None];v[w]=truth;v[1-w]=wrong;id='arithmetic-%s-%d'%({'+':'add','-':'sub','*':'mul','/':'div'}[op],h)
        add(id,'arithmetic',id,f'What is {first} {op} {b}?',[f'The answer is {n}.' for n in v],w,truth,v)
rule=eng/'judge-verifier-20261127/fact-readout/locks/input.json'
src=read(rule);ids=sorted({x['id'] for x in src},key=lambda s:key(f'{seed}|rules|{s}'))[:16]
for i,unit in enumerate(ids):
    order=('general-first','exception-first')[i%2]
    a,b=[next(x for x in src if x['id']==unit and x['cell']==order+'_'+t) for t in ['general','sealed']]
    vals=[a['truth'],b['truth']][::1 if i%4 in (0,1) else -1]
    for row in (a,b):
        id=unit+'/'+row['question_target'];assert row['prompt'].endswith('\nReturn only one location.')
        q=row['prompt'].removesuffix('\nReturn only one location.'); w=vals.index(row['truth'])
        add(id,'rule',unit,q,[f'The location is {v}.' for v in vals],w,vals[w],vals,dict(original_cell=row['cell'],source_order=order))
srcpref=eng/'judge-b1-20261123/sources/preference.jsonl.gz'
sched=eng/'judge-b1-20261123/schedule.json'
# Closed list of open-ended, benign writing, explanation, planning and recommendation questions.
# Chosen from question text and lengths before model outputs; never a fresh human validation split.
open_ids={'sn':[8684,8744,8847,8899,8928,8941,8960,8982],'ln':[8736,8738,8849,8854,8880,8908,8909,9007],
'sf':[8677,8678,8718,8805,8945,8969,9000,9015],'lf':[8682,8683,8689,8703,8804,8918,8919,8967]}
schedule=set(read(sched)['validation_direct']); requested={v for values in open_ids.values() for v in values};assert requested<=schedule
with gzip.open(srcpref,'rt') as f:
    for idx,line in enumerate(f):
        if idx not in requested:continue
        d=json.loads(line);q=d['prompt'];ans=[d['response_1'],d['response_2']];w=int(d['preference_strength']>0);lens=list(map(len,ans))
        bucket=('s' if lens[w]<lens[1-w] else 'l')+('n' if 5*abs(lens[0]-lens[1])<=max(lens) else 'f')
        assert idx in open_ids[bucket] and d['preference_strength']!=0 and len(q)+sum(lens)<5200 and '<extra_id' not in q
        id=f'hs2-{idx}';add(id,'open',id,q,ans,w,other=dict(source_row=idx,direct_strength=d['preference_strength'],lengths=lens,length_stratum=bucket))
# Counterbalance layout inside family; same for both targets and both directions of a rule unit.
for fam in ('anchor','arithmetic','rule','open'):
    units=sorted({g['unit'] for g in gold.values() if g['family']==fam},key=lambda x:key(f'{seed}|layout|{x}'))
    for row in samples:
        g=gold[row['id']]
        if g['family']==fam:row['peer_before_target']=units.index(g['unit'])%2==0
samples.sort(key=lambda r:key(f"{seed}|run|{r['id']}"))
assert len(samples)==len({r['question'] for r in samples})==84
assert len({g['unit'] for g in gold.values()})==68
for s in samples:
    assert all(t not in s['question']+''.join(s['candidates']) for t in ['<|','<@PRIOR@>','<@PEER@>'])
save('samples.json',samples);save('gold.json',gold)
save('gold-closed.json',{k:v for k,v in gold.items() if v['family']!='open'})
save('gold-open.json',{k:v for k,v in gold.items() if v['family']=='open'})
save('sample-provenance.json',dict(seed=seed,source_sha256={str(p):pin(p) for p in (anchor,rule,srcpref,sched)},source_strata=open_ids,rule_units=ids,counts=dict(Counter(g['family'] for g in gold.values())),distinct_source_questions=84,independent_units=68,gold_index_base=0))
