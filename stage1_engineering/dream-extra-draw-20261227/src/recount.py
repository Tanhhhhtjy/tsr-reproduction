"""Rebuild from archived slot descriptors, raw vote characters and isolated generations."""
import sys, json, hashlib, itertools
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
from math import comb
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import past,record,files,pins,sha,write,dct,R
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def verify():
 rec=dct(R/'summary.json');Q=dct(R/'checks/units.json')
 assert rec['rows']==sha(R/'checks/units.json') and rec['program']==sha(R/'src/compare.py')
 for p,h in rec['bindings'].items():record(R.parents[1]/p,h)
 a=past('base','checks/intake');b=past('slots','checks/slots');c=past('op','private/links')
 veto=set(past('op','checks/withdrawn'))|set(past('slots','checks/withdrawn'))|set(past('past','standalone/checks/restricted-hashes'))|set(past('base','checks/final-veto')['topics'])
 ids={i for i in b.keys()&c.keys() if 'R' in c[i]['tags']} - veto
 assert len(ids)==139 and ids==set(Q)
 counts=Counter();voices={'solo':defaultdict(str),'old':defaultdict(str)};seats=0
 for lab,pool in [('base','candidate'),('base','scratch'),('slots','supply')]:
  meta=past(lab,'checks/'+pool+'-pack'); H=files(lab)[1]
  refs=past(lab,'private/'+pool+'-map')
  assert meta['map_sha']==H['private/'+pool+'-map.json']
  reviews='logs/'+pool+'-returns.txt'
  signed=dict(ln.split() for ln in record(files(lab)[0]/reviews,H[reviews]).read_text().splitlines() if ln.strip())
  assert set(signed)==set(refs)==set(sum(meta['teams'],[]))
  n=0;keys=[]
  for stream in meta['teams']:
   batch=set()
   for h in stream:
    path='review/'+h+'/'
    r=past(lab,path+'receipt');votes=past(lab,path+'votes')
    assert r['complete'] and H[path+'votes.json']==r['votes']==signed[h]==H[path+'progress.json']
    assert r['n']==len(votes)==len(refs[h]) and r['packet']==H[path+'packet.json']==meta['seats'][h]['sha256']
    assert set(votes)==set(refs[h])
    assert len({v[0] for v in refs[h].values()})==len(votes)
    n+=len(votes);seats+=1
    for key,(i,label) in refs[h].items():
     if i not in ids:continue
     mark=votes[key][0]
     assert mark in ('Y','N','U')
     text=a[i]['hashes'][label] if pool=='candidate' else label
     assert (i,text) not in batch;batch.add((i,text))
     voices['solo' if pool=='scratch' else 'old'][i,text]+=mark
     counts[pool]+=1
   keys.append(batch)
  assert len(keys)==2 and keys[0]==keys[1] and n==meta['total']
 assert all(len(t)==2 for q in voices.values()for t in q.values())
 raw={k:{v['id']:v for v in past('base','raw/'+k)['rows'] if v['id']in ids}for k in ('scratch','scratchF')}
 extras={};slots={};grades={};sc=Counter()
 for i in sorted(ids,key=int):
  assert a[i]['q']==Q[i]['Q']==c[i]['q']
  rid=c[i]['tags']['R'];assert voices['old'][i,rid]==Q[i]['R']
  assert all(raw['scratch'][i][k]==raw['scratchF'][i][k]for k in ('prompt_ids','formatted_hash','seed'))
  assert raw['scratch'][i]['seed']==int(digest('dream-disagreement-20261216|'+i+'|0')[:8],16)%2147483647
  slots[i]={}
  for grp in 'HB':
   records=[]
   for slot in b[i][grp]:
    v=Q[i][grp][slot['slot']]
    if slot['reason']=='eligible':
     norm=slot['normalized'];code=voices['old'][i,slot['answer']]
     assert code==v['code'] and norm==v['hash'] and v['ok']==(code=='YY')
     records.append((norm,code=='YY'))
    else:
     assert not v['ok'] and not v['eligible'];records.append((None,False))
   assert len(records)==7;slots[i][grp]=records
  old={k for side in slots[i].values()for k,ok in side if k}
  extras[i]=[]
  for k,name in zip(('scratch','scratchF'),('M1','Mf1')):
   line=raw[k][i];s=line['text'];v=Q[i][name]
   grade=voices['solo'][i,digest(s)]
   assert grade==v['votes'] and len(grade)==2 and digest(s.strip())==v['hash']
   ok=bool(line['finish']=='stop' and 0<len(s)<=2500 and s.strip() and not any(p in s for p in ['<|','|>','>>>','<<<',chr(0)]) and not 'R' in past_meta[i]['proposal'][name]['same'])
   assert ok==v['eligible']
   extras[i].append((digest(s.strip()),ok and grade=='YY'))
   sc[(name,'read')]+=1
  success={z for z,t in extras[i] if t}
  if not any(ok for key,ok in slots[i]['H']) and success:
   desc=('R_'+('yes' if Q[i]['R']=='YY' else 'no' if Q[i]['R']=='NN' else 'split'),
         'identical' if extras[i][0][0]==extras[i][1][0] else 'different',
         'B-already' if any(ok for key,ok in slots[i]['B']) else 'B-empty',
         'exact-in-B' if success&old else 'not-in-B',
         'both' if all(t for z,t in extras[i]) else 'one')
   grades['/'.join(desc)]=grades.get('/'.join(desc),0)+1
 # Construct full sets of answer identifiers first, then compare the counts.
 tests=0;cross=0
 for label,arms in rec['panel'].items():
  for key,z in arms.items():
   hit=a8=b8=same=neither=0;events=Counter()
   for i in ids:
    if not {'all':True,'bad_R':Q[i]['R']=='NN','good_R':Q[i]['R']=='YY','split_R':Q[i]['R']not in ('NN','YY'),'no_prior_matches':Q[i]['keep']}[label]:continue
    h=slots[i]['H'];b0=slots[i]['B']
    bags=[h[:j]+h[j+1:]for j in range(7)] if '6'in key else [b0 if key=='B' else h+b0 if key=='HB' else h]
    for stock in bags:
     seen={k for k,_ in (h+b0 if 'strict'in key else stock)}
     held={k for k,t in stock if t};good=bool(held)
     nx=[{k} if t and k not in seen else set() for k,t in extras[i]]
     hit+=good;a8+=bool(held|nx[0]);b8+=bool(held|nx[1])
     same+=bool(not good and all(nx));neither+=not (held|nx[0]|nx[1])
     events[''.join('1'if v else '0'for v in [held,*nx])]+=1
     cross+=1
   assert events==z['table']and (hit,a8,b8,same,neither)==tuple(z[m]for m in ['hit','plus_M1','plus_Mf1','both','neither'])
   for nm in ('marginal','conditional'):
    est=z[nm]
    if not est:continue
    n=est['n'];pos=events['001'];neg=events['010'];same=n-pos-neg
    dist={0:1}
    for _ in range(n):
     ys=defaultdict(int)
     for j,ww in dist.items():
      for w,x in [(pos,1),(neg,-1),(same,0)]:
       if w:ys[j+x]+=ww*w
     dist=ys
    assert sum(dist.values())==n**n
    ranks=[];cc=0
    for x in sorted(dist):
     cc+=dist[x]
     while len(ranks)<2 and cc*40>=[1,39][len(ranks)]*n**n:ranks.append(x)
    m=pos+neg
    p=Fraction(sum(comb(m,j)for j in range(m+1)if abs(2*j-m)>=abs(pos-neg)),2**m)
    assert str(p)==est['p_exact'] and ranks==est['signed95'] and pos-neg==est['delta']
    tests+=1
 for nm,i0 in zip(['M1','Mf1'],[0,1]):
  z=rec['details'][nm]['strict_novelty'];N=len(ids)
  g=sum(ok and key not in {t for arm in slots[i].values()for t,_ in arm}for i in ids for key,ok in [extras[i][i0]])
  vacancies=sum(not any(v for k,v in rr['H'])for rr in slots.values())
  bins=sum(comb(g,k)*comb(N-g,vacancies-k)for k in range(z['rescue']+1))
  assert str(Fraction(bins,comb(N,vacancies)))==z['fraction'] and g==z['eligible']
 return dict(verified=True,script=sha(Path(__file__)),reader_sessions=seats,scope_raw_votes=counts,scratch_coverage={a:sc[a,'read']for a in ('M1','Mf1')},question_n=len(ids),reconstructed_cells=cross,cross_checked_intervals_and_p=tests,breakdown_H7_gaps_rescued=grades,bindings=pins,summary=sha(R/'summary.json'))
if __name__=='__main__':
 past_meta=past('base','rows')
 t=verify();print(write('checks/independent.json',t));print({k:v for k,v in t.items() if k!='bindings'})
