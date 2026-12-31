"""Post-lock offline audit. Read-only on training inputs. Independently derive coordinates."""
from pathlib import Path
import sys,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
def audit():
 cpu();guard(allow_meta=True)
 lock=read(K/'training-lock.json')
 def validate():
  assert all(file(D/k)==h for k,h in lock['training'].items())
  assert lock['source']=={k.name:file(k)for k in (SELECTION,POOL,Q,META)}
 validate()
 texts={z['pool_id']:tuple(c['text']for c in z['candidates'])for z in rows(pin(POOL))}
 picks={z['pool_id']:z for z in rows(pin(SELECTION))}
 index={(r['uid'],r['arm']):r for r in rows(META)}
 qs={x['uid']:x['question'] for x in rows(pin(Q))}
 info={}
 for u,q in qs.items():
  m=index[u,'M1'];b=index[u,'B'];mi=m['pool_id'];bi=b['pool_id']
  m1=picks[mi];b42=picks[bi]
  orig=b['selected']
  reject=next((i for _,i in sorted(zip(m['scores'],range(7)))if texts[mi][i].strip()),None)
  if orig is not None and reject is not None and len(texts[bi][orig])<=2500 and b['scores'][orig]>m['scores'][reject] and texts[bi][orig]!=texts[mi][reject]:
   info[1,u]=(bi,orig,mi,reject)
  if m1['direct_delta'] is None or not (m1['direct_delta']>=.3):continue
  r=m1['rejected_slot'];j=m1['chosen_slot']
  if abs(len(texts[mi][j])-len(texts[mi][r]))<=300:info[2,u]=(mi,j,mi,r)
  if b42['direct_delta']is not None and b42['direct_delta']>=.3:
   l=b42['chosen_slot'];z=texts[bi][l];w=texts[mi][r]
   if z==w:continue
   info[4,u]=(bi,l,mi,r)
   if abs(len(z)-len(w))<=300:info[3,u]=(bi,l,mi,r)
 seen={}
 for a in range(1,5):
  for r,t in zip(rows(F/f'arm-{a}.jsonl'),rows(F/f'slots-{a}.jsonl'),strict=True):
   u=r['uid'];pid,i=t['left'];rid,j=t['right'];assert (a,u)not in seen
   assert r==dict(uid=u,user=qs[u],positive=texts[pid][i],negative=texts[rid][j])
   assert r['positive'].strip() and r['negative'].strip() and r['positive']!=r['negative']
   assert t['uid']==u and t['hashes']==[th(r[k]) for k in ('user','positive','negative')]
   seen[a,u]=(pid,i,rid,j)
 assert seen==info
 # Derive quality only after all four files and all independent slot identities matched.
 lab={v['pool_id']:v for v in rows(pin(RAW_META))}
 data={}
 for a in range(1,5):
  table=collections.Counter();changes=[];hard=0;pos=[];neg=[];mm=0
  for (ar,u),(p,i,n,j) in seen.items():
   if a!=ar:continue
   l,r=texts[p][i],texts[n][j];pos.append(len(l));neg.append(len(r));changes.append(len(l)-len(r))
   def outcome(k,y):
    row=lab[k]['results'][y]
    assert row['slot']==y and lab[k]['uid']==u
    hit=row['stop']and row['G']in ['3','4']and row['Q']in ['3','4']and bool(texts[k][y].strip())and len(texts[k][y])<=2500
    assert hit==row['passed']
    return hit
   positive,negative=outcome(p,i),outcome(n,j)
   table[positive,negative]+=1
   miss=not any(outcome(n,k)for k in range(7));mm+=int(miss)
   hard+=int(miss and positive and not negative)
  n=len(pos)
  data[a]=dict(n=n,clean=table[True,False],inverted=table[False,True],both=table[True,True],neither=table[False,False],
     mean_positive=statistics.fmean(pos),mean_negative=statistics.fmean(neg),mean_difference=statistics.fmean(changes),
     mean_absolute_difference=statistics.fmean(map(abs,changes)),hard_in_arm=mm,clean_hard=hard)
  print(a,js(data[a]))
 validate()
 dump(K/'composition.json',dict(provenance=file(K/'training-lock.json'),independent_match=len(seen),ordered_slots_match=True,
       descriptive_only=True,external_label_use='after membership locked, no selection or weight effects',arms=data))
if __name__=='__main__':audit()
