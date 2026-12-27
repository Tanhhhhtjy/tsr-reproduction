"""Audit the supplemental read and count both sides of the historical pair. No text export."""
from pathlib import Path
import sys,re,hashlib,json,collections
p=Path(__file__).resolve().parents[1]
def load(f):return json.loads((p/f).read_bytes())
def h(f):return hashlib.sha256((p/f).read_bytes()).hexdigest()
rows=load('rows.json');sel=load('summary.json');wire=load('checks/first-line.json');allrows=collections.Counter();status={}
assert load('checks/independent.json')['primary']==h('summary.json') and sel['rows']==wire['row_hash']==h('rows.json')
for name,stage in [('M1','verify'),('Mf1','verifyF')]:
 raw=load('raw/'+stage+'.json');seen=set();group=collections.Counter();orders=collections.defaultdict(dict)
 for row in raw['rows']:
  i,a=row['id'],row['slot']
  assert i.startswith('c') or i in rows
  assert (i,a) not in seen;seen.add((i,a))
  assert row['finish']=='stop' and row['token_ids'][:4]==[10351,8644,25,35913]
  assert row['text'].startswith('Verdict: FIRST') and len(re.findall(r'(?mi)^\s*verdict\s*:',row['text']))==1
  head=row['text'].splitlines()[0].strip();assert head=='Verdict: FIRST'
  orders[i,a[1:]][a[0]]=row['text'].split('\n',1)[1]
  allrows['FIRST']+=1
 for (i,order),v in orders.items():
  if i.startswith('c'):continue
  if 'P' not in v:group['direct_only']+=1;continue
  group['matched']+=1;group['body_changed']+=int(v['P'].strip()!=v['D'].strip())
  assert 'P' in orders[i,order[::-1]]
 status[name]=group
 assert group['matched']==sum(z['matched_attempts'] for k,z in wire['same_order'].items() if k.startswith(name+'_'))
 assert group['body_changed']==group['matched']
assert allrows['FIRST']==wire['physical']['all_rows']==2514
assert sel['route']=='FORMAT_OR_MECHANICAL_LIMIT'
sides={}
for group in ('old','extension'):
 data=[r for r in rows.values() if r['panel']==group];joint=collections.Counter();paired=collections.Counter()
 for r in data:
  v=r['votes'];base='both' if v['B']==v['H']=='YY' else 'B' if v['B']=='YY' else 'H' if v['H']=='YY' else 'none' if v['B']==v['H']=='NN' else 'unconfirmed'
  joint[base]+=1
  paired[base+'|'+v.get('R','NA')]+=1
  assert r['choice']['P']==r['choice']['D']==r['choice']['FP']==r['choice']['FD']=='B'
 assert joint['B']+joint['both']==sel['panels'][group]['methods']['F']['passed']
 assert joint['H']+joint['both']==sel['panels'][group]['methods']['alwaysH']['passed']
 assert joint['both']+joint['B']+joint['H']==sel['panels'][group]['oracle_reach']['BH']
 sides[group]={'by_pair':joint,'with_negative':paired}
result=dict(ok=True,counts=allrows,arms=status,body_notes=sides,source=h('checks/first-line.json'),program=h('src/aggregate_check.py'))
dst=p/'checks/aggregate-check.json'
if dst.is_file():assert result==load(dst)
else:dst.write_text(json.dumps(result,sort_keys=True,indent=1)+'\n')
print(dict(allrows),status)

