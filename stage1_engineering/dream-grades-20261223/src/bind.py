"""No quality or truth table. Reuse checked, archived last rows only."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan();q=ties('raw/read');g=ties('private/ties');jobs=ties('inputs/jobs')
verify=ties('checks/independent');proto=ties('protocol')
assert verify['agrees']and verify['rows_equivalent']and verify['raw_rows']==851 and verify['control_pass']
assert q['valid']['passed']and q['n']==850 and q['protocol']==sha(groups['ties'][0]/'protocol.json')
assert proto['digits']==list(range(16,21))
job={e['id']:e for e in jobs};read={r['id']:r for r in q['rows']}
assert len(job)==len(read)==q['n']
meta=manifest('ties')
table={};summary=Counter();err=0
for x in g:
 h=x['id'];p=job[h];r=read[h]
 assert not r['repeat']and all(p[k]==x[k]==r[k]for k in ('id','bind','n','part'))
 assert r['n']==r['position']+1 and r['sha256']==meta['raw/'+h+'.npy']
 vals=r['digit_logits'];assert all(math.isfinite(j) for j in vals)
 st=[round(t*16)for t in vals];assert len(st)==5 and all(t/16==y for t,y in zip(st,vals))
 probs=[math.exp(y-max(vals))for y in vals]
 u=math.fsum(k*a for k,a in enumerate(probs,1))/math.fsum(probs)
 err=max(abs(u-r['expected']),err)
 root=x['root'];out=table.setdefault(root,dict(tag=x['part'],rows={}))
 assert x['key'] not in out['rows']and x['part']==out['tag']
 out['rows'][x['key']]=st
 summary[x['part']]+=1
assert err<1e-12 and summary==dict(old=451,fresh=367)
stats={};dim=Counter()
for key in ('old','fresh'):
 sizes=[len(z['rows'])for z in table.values()if z['tag']==key]
 stats[key]=dict(topics=len(sizes),candidates=sum(sizes),comparisons=sum(math.comb(x,2)for x in sizes),min=min(sizes),max=max(sizes))
 assert len(sizes)==dict(old=71,fresh=115)[key] and min(sizes)>=2
print(stats,'max_t1_error',err)
h=save('checks/strengths.json',table)
record('checks/binding.json',dict(sha=h,inputs=used,assay=stats,max_t1_error=err,scaled_by=16,verified=True))
print(h)

