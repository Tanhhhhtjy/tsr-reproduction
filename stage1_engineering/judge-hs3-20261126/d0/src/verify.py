"""Independent CPU readback, using raw source offsets and actual Unicode sets on the emitted edges."""
import collections, gzip, json, re, struct, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import OUT,sha,sh,enc,key,load,data,norm,ranks,save
def run():
 frame=load(OUT/'withheld/freeze.json');ids=set(frame['balanced']);eligible=load(OUT/'withheld/eligible.json')
 index=load(OUT/'metadata/lock.json');header=re.compile(index['prefix_regex']);excluded=re.compile(index['leak_regex'])
 expected={k:eligible[k] for k in ids};pairs={};comments=collections.defaultdict(list);scores=collections.defaultdict(set)
 for i,p in enumerate(data('preference')):
  k=key(p)
  if k in ids:
   scores[k].add(p['overall_preference'])
   if i==expected[k]['pref_i']:pairs[k]=p
 for i,p in enumerate(data('feedback')):
  k=key(p)
  if k in ids:comments[k].append((i,p))
 assert set(pairs)==set(comments)==ids
 crit={};N=0
 for k,r in pairs.items():
  v=expected[k];ws=0 if r['overall_preference']<0 else 1;assert len(scores[k])==1 and 0 not in scores[k]
  options=[]
  for lineno,feedback in comments[k]:
   assert [r[t] for t in ('context','response1','response2')]==[feedback[t] for t in ('context','response1','response2')]
   sides=[]
   for n in (1,2):
    slot=[]
    for j,s in enumerate(feedback['feedback'+str(n)]):
     m=header.match(s)
     if m:
      body=s[m.end():];tier=('not','slightly','partially','mostly','perfectly').index(m[1])+1
      slot.append((j,tier,body))
    sides.append(slot)
   for a in sides[0]:
    for b in sides[1]:
     if (a[1],b[1])[ws]<(a[1],b[1])[1-ws]:continue
     rank=(len(a[2].split())+len(b[2].split()),len(a[2])+len(b[2]),lineno,a[0],b[0])
     options.append((rank,a[2],b[2]))
  rank,a,b=min(options);assert (rank[2],rank[3],rank[4])==(v['feedback_i'],*v['indices'])
  assert 15<=len(a.split())<=90 and 15<=len(b.split())<=90 and rank[0]<=160
  assert not excluded.search(a) and not excluded.search(b)
  assert [sha(t.encode()) for t in (a,b)]==v['body_sha256']
  crit[k]=(a,b,ws)
  assert v['winner_band']==('short' if (len(r['response1'])<len(r['response2']))==(ws==0) else 'long')
 with gzip.open(OUT/'withheld/mirror-index.jsonl.gz','rt') as f:
  seen=set()
  for x in map(json.loads,f):
   k=x['pair'];a,b,ws=crit[k];flip=x['order']=='BA'
   if flip:a,b=b,a
   win='A' if int(flip)==ws else 'B'
   assert x['terminal']==win and x['target_sha256']==sha(f'Review A: {a}\nReview B: {b}\nAnswer: {win}'.encode())
   seen.add((k,x['order']));N+=1
 assert N==len(seen)==len(ids)*2
 # Recompute every emitted near edge's numerator and denominator directly without using the C++ vocabulary.
 edges=[tuple(map(int,l.split())) for l in (OUT/'withheld/near-edges.txt').read_text().splitlines()]
 used={j for a,b,n,d in edges for j in (a,b)};grams={};docs=0
 with (OUT/'withheld/documents.bin').open('rb') as f:
  while h:=f.read(5):
   active,n=struct.unpack('<BI',h);s=f.read(n).decode()
   if docs in used:grams[docs]={s[i:i+5] for i in range(max(1,len(s)-4))}
   docs+=1
 mini={}
 with gzip.open(OUT/'withheld/documents-map.jsonl.gz','rt') as f:
  for i,line in enumerate(f):
   d=json.loads(line);assert d['id']==i
   retained=ids.intersection(d['owners']);assert len(retained)<=1 and not (retained and d['labels'])
   if i in used:mini[i]=(retained,bool(d['labels']))
 for i,j,n,d in edges:
  assert len(grams[i]&grams[j])==n and len(grams[i]|grams[j])==d and 5*n>=4*d
  left,leftprot=mini[i];right,rightprot=mini[j];assert not(left and rightprot or right and leftprot)
  assert len(left|right)<=1
 hashes={sha(norm(r[t]).encode()) for r in pairs.values() for t in ('response1','response2')}
 assert len(hashes)==2*len(ids)
 with gzip.open(OUT/'withheld/reference-answers.jsonl.gz','rt') as f:
  assert not any(json.loads(s)[0] in hashes for s in f)
 byband=collections.defaultdict(list)
 for k in frame['frame']:byband[eligible[k]['winner_band']].append(k)
 n=min(len(byband[b]) for b in ('long','short'))
 assert ids=={k for b in byband for k in sorted(byband[b],key=lambda x:ranks('balance',x))[:n]}
 assert frame['specificity_sample']==sorted(ids,key=lambda x:ranks('specificity',x))[:50]
 pmap=load(OUT/'withheld/packet-map.json');assert {r['pair_key'] for r in pmap.values()}==set(frame['specificity_sample'])
 orders=[]
 for role in 'ab':
  lines=[json.loads(s) for s in (OUT/'packets'/f'reviewer-{role}.jsonl').open()]
  assert {r['pair_id'] for r in lines}==set(pmap) and len(lines)==50
  orders.append([r['pair_id'] for r in lines])
  for r in lines:
   assert set(r)=={'context','reviews','pair_id'}
   entry=pmap[r['pair_id']];k=entry['pair_key'];src=pairs[k];assert r['context']==src['context']
   for pos,c in enumerate(r['reviews']):
    n=entry['source_sides'][pos];assert set(c)=={'critique','critique_id','response'}
    assert c['response']==src['response'+str(n+1)] and c['critique']==crit[k][n]
 assert orders[0]!=orders[1]
 save('metadata/independent-readback.json',dict(verified=True,balanced_keys=len(ids),exact_join_and_shortest_grade_consistent_pair_verified=len(ids),target_hashes_verified=N,
   edge_jaccard_count_recomputed=len(edges),normalized_docs=docs,protected_matches_in_retained_set=0,
   distinct_retained_normalized_responses=len(hashes),blind_rows_verified_per_packet=50,blind_critiques_verified_per_packet=100,
   specificity_semantic_results=None,code_sha256=sh(Path(__file__)),summary_sha256=sh(OUT/'summary.json')))
if __name__=='__main__':run()
