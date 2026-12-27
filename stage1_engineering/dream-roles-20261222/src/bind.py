"""Read scalars, checksums, IDs and judgments, never feature text or reasons."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
pin(A/'DECISION.md','2db6395411abd153bf768d76ccf30b6f0024ed4c48fdc42f613d8f94a34909e1')
src=E/'judge-stage1-20261119/rebuild/src/frozen/src'
pin(src/'length_pairing.py','9af69ded1f0a230f620250e4276acfa9370ac8ea9d04e2c4048e084202d2e3d8')
pin(src/'build_pairs.py','2fcf35d511bf816c13c2049060652cf53a2940f30482b873a6c546a9cbd99b1e')
draft=old('supply','rows.json');direct=old('opportunity','rows.json')
links=old('opportunity','private/links.json');slots=old('disagreement','checks/intake.json')
base={str(t['i']):t for t in old('bridge','checks/cross-rows.json')}
earlier=old('query','checks/anchor-rows.json')
elig={r['i']for r in old('query','private/rows.json')if r['case']=='same'and r['R']!=None}
assert old('query','checks/anchor-audit.json')['verified']and old('opportunity','checks/independent.json')['verified']
assert len(base)==5000 and set(draft)==set(direct)==set(links)==set(earlier) and len(links)==140 and len(elig)==137
rows={};missing=0;group=Counter();has=Counter();unique=0;dup=0;pairs=0;nseen=0
for k,m in links.items():
 tags=m['tags'];dd=direct[k];v=slots[k];b=base[k]
 if 'R'not in tags:
  assert 'HR'not in dd['directions'] and k not in elig
  missing+=1;continue
 assert m['q']==v['q'] and m['vv']==dd['votes']
 assert [tags[t]for t in 'HBR']==[v['hashes'][t]for t in 'HBR']
 assert len({tags[t]for t in 'HBR'})==3
 assert b['D1']['R']==b['D2']['R']==tags['R']==v['R_locked']
 assert b['D1']['H']==tags['H'] and b['D2']['H']==tags['B']
 assert b['D1']['s']==b['D2']['s']==v['R_source']in ('Mi','M0')
 assert b['D1']['lo']==b['D2']['lo']==v['scores']['R']<5
 assert b['D1']['hi']==b['D2']['hi']==5 and b['D1']['pos']=='Mi' and b['D2']['pos']=='Mf'
 assert m['L']['R']==v['length']['R']==b['D1']['r']==b['D2']['r']
 z={}
 for t in 'HB':
  assert len(draft[k][t])==7
  for f in draft[k][t]:
   group[f['reason']]+=1
   if f['reason']!='eligible':
    assert (f['reason']=='over_cap'and f['L']>2500) or (f['reason']=='fixed_rejected' and f['normalized']==tags['R'])
    continue
   h=f['answer']; assert h==f['normalized'] and h!=tags['R'] and 0<f['L']<=2500 and f['score']!=None
   obj=dict(s=f['score'],L=f['L'],vote=f['votes'],single=grade(f['votes']))
   if h not in z:z[h]=dict(obj,where=[])
   assert all(z[h][j]==y for j,y in obj.items())
   z[h]['where'].append(t);unique+=1
  assert t in z[tags[t]]['where'] and z[tags[t]]['vote']==dd['votes'][t] and z[tags[t]]['s']==5
 dup+=sum(len(obj['where'])-1 for obj in z.values())
 for obj in z.values():obj['where']=''.join(sorted(set(obj['where'])))
 z[tags['R']]=dict(s=v['scores']['R'],L=m['L']['R'],vote=dd['votes']['R'],single=grade(dd['votes']['R']),where='R')
 if 'A'in tags:assert z[tags['A']]['single']=='Y'and z[tags['A']]['s']==5
 for t,h in tags.items():assert z[h]['L']==m['L'][t]
 name={h:next((c for c in 'HBRA'if tags.get(c)==h),f'x{j:02d}')for j,h in enumerate(sorted(z))}
 assert len(set(name.values()))==len(name)
 info={}
 for t,votes in dd['directions'].items():
  if t in ('BH','BR','HR'):assert votes==earlier[k]['edges'][t]
  l,r=[name[tags[c]]for c in t];assert l!=r and len(votes)==2
  assert all(a in (-2,-1,0,1,2,None)for a in votes)
  for key,scale in [(l+'>'+r,1),(r+'>'+l,-1)]:
   val=[x*scale if x!=None else None for x in votes]
   assert key not in info or info[key]==val
   info[key]=val
  nseen+=1
 pairs+=len(info)//2
 rows[k]=dict(keep=k in elig,origin=v['R_source'],d={name[h]:obj for h,obj in z.items()},votes=info,ids={name[h]:h for h in name})
 has[rows[k]['origin']]+=1
assert len(rows)==139 and set(elig)<set(rows) and missing==1 and unique==1743 and dup==12 and sum(group.values())==1946
removed=sum(len({d['pair']for d in v['labels'].values()})for v in links.values()if 'R'not in v['tags'])
assert pairs+removed==487 and pairs==485 and removed==2
key=save('checks/linked.json',rows)
rec=dict(pins=records,frame=len(links),complete=len(rows),missing_R=missing,tight_n=len(elig),source=has,supply=group,duplicate_slots=dup,unique_texts=unique-dup,full_with_R=unique-dup+139,
 edges=pairs,excluded_absent_R=removed,role_edges=nseen,paired_votes=2*pairs,joined_sha=key,root_cap=2500,ht_ok=True,zero_new_scores=True)
save('checks/binding.json',rec)
print({k:v for k,v in rec.items()if k!='pins'})
