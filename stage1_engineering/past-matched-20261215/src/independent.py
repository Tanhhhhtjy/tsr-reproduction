"""Independent text-hash lookup of votes. Does not consume the role map or import aggregation code."""
from pathlib import Path
import os,hashlib,json,collections,math,fractions
R=Path(__file__).resolve().parents[1];os.umask(0o077)
get=lambda f:json.loads((R/f).read_bytes())
sha=lambda x:hashlib.sha256(x if type(x)==bytes else x.encode()).hexdigest()
pin=lambda f:sha((R/f).read_bytes())
assert get('freeze.json')['protocol']==pin('protocol.json')
meta=get('checks/ours.json')
byq={r['q']:i for i,r in meta.items() if r['panel']=='secondary'};assert len(byq)==200
votes=collections.defaultdict(dict)
for seat,pair in get('protocol.json')['packets'].items():
 d='review/'+seat+'/'
 assert get(d+'receipt.json')['votes']==pin(d+'votes.json')==get('checks/reviewer-hashes.json')[seat]
 assert pin(d+'packet.json')==pair['sha256']
 v=get(d+'votes.json')
 for rec in get(d+'packet.json'):
  i=byq[sha(rec['question'])];h=meta[i]
  l,r=map(sha,[rec['left'],rec['right']])
  assert (l==h['g'])!=(r==h['g'])
  side='L' if l==h['g'] else 'R'
  k,=[j for j in 'ab' if h[j]['qual'] and h[j]['hash']==(r if side=='L' else l)]
  code=v[rec['id']][0];dest=votes[i,k];assert side not in dest
  dest[side]=({'T':0,'U':'U','X':'X'}[code] if len(code)==1 else int(code[1])*(-1 if code[0]!=side else 1))
assert len(votes)==207 and all(set(v)=={'L','R'} for v in votes.values())
risk={i for (i,k),v in votes.items() if 'X' in v.values()}
results=get('results.json')
assert risk==set(map(str,results['risk']))
flat={str(z['i']):z for z in get('rows.json')};assert set(flat)==set(byq.values())
labels={};bins={};rows={}
for (i,k),v in votes.items():
 a=flat[i]['pairs'][k]
 assert v['L']==a['left'] and v['R']==a['right']
 if i in risk:continue
 if 'U' in v.values():nm='uncertain'
 else:
  l,r=sorted(v.values())
  nm={(1,2):'chosen_mixed',(1,1):'chosen_slight',(2,2):'chosen_clear',(0,0):'tie',(-2,-1):'other_mixed',(-1,-1):'other_slight',(-2,-2):'other_clear'}.get((l,r),'one_tie' if 0 in (l,r) else 'split')
 assert nm==a['label']
 labels[i,k]=nm
 rows.setdefault(i,{})[k]=nm
traces={}
for testcap,ref in [(False,'all'),(True,'cap_sensitivity')]:
 def visible(i,k):
  return (i,k) in labels and (not testcap or max(meta[i]['L'],meta[i][k]['len'])<=2500)
 g=results[ref]
 covered={i for i in rows if visible(i,'a') or visible(i,'b')}
 joint={i for i in rows if visible(i,'a') and visible(i,'b')}
 assert len(covered)==g['support'] and len(joint)==g['both']
 nearest={i:min(t,key=lambda k:(meta[i][k]['gap'],k)) for i,t in rows.items()}
 for i,k in nearest.items():assert flat[i]['fixed']==k
 bins=collections.defaultdict(collections.Counter)
 for (i,k),v in labels.items():
  if not visible(i,k):continue
  bins[k][v]+=1;bins[k+('_paired' if i in joint else '_only')][v]+=1
  if nearest[i]==k:bins['nearest'][v]+=1
 for k,counts in bins.items():
  assert counts==g[k]['labels']
  assert g[k]['n']==sum(counts.values())
  assert g[k]['positive']==sum(v for a,v in counts.items() if a[:6]=='chosen')
  assert g[k]['reversed']==sum(v for a,v in counts.items() if a[:5]=='other')
  assert g[k]['primary']==counts['chosen_slight']
 a,b=[{i for i in covered if visible(i,k) and labels[i,k]=='chosen_slight'} for k in 'ab']
 assert len(a|b)==g['opportunity']
 x=len((a-b)&joint);y=len((b-a)&joint);n=x+y
 j=g['paired_test']['slight']
 assert (x,y)==(j['older_only'],j['current_only'])
 p=sum(fractions.Fraction(math.factorial(n),math.factorial(ii)*math.factorial(n-ii)*2**n) for ii in range(n+1) if abs(2*ii-n)>=abs(x-y))
 assert float(p)==j['p_two_sided']
 traces[ref]=dict(joint=len(joint),support=len(covered),opportunity=len(a|b),nearest=bins['nearest'],discordant=[x,y],p=str(p))
if True:
 byscore=collections.defaultdict(collections.Counter)
 for i,k in nearest.items():byscore[get('checks/labels.json')['by_id'][i]['status']][labels[i,k]]+=1
 assert get('checks/self-score.json')==byscore
out=dict(verified=True,n_votes=414,n_pairs=207,n_withdrawn=len(risk),text_hash_join=True,metrics=traces,outputs={k:pin(k) for k in ['rows.json','protocol.json','results.json','checks/self-score.json','src/independent.py']})
f=R/'checks/recomputed.json'
if f.exists():assert get(f)==out
else:f.write_text(json.dumps(out,indent=1,sort_keys=True)+'\n')
print('pass',traces)

