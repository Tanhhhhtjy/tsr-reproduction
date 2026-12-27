import struct,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
def near_binary(path,out):
 subprocess.run([str(OUT/'src/near'),str(path),str(out)],check=True)
def test_join():
 # Brute-force independent oracle, exercises exact 0.8 boundary, English, Chinese and astral Unicode.
 strings=['ABCDEFGHI','ABCDEFGHIJ','ABCDEFGHX','ABCD','短句','短句A','αβγδεζηθι','αβγδεζηθικ','🐶abcdefghi','🐶abcdefghij','ababababab','ababababa']
 strings+=[('common text '+str(i)+' ').ljust(30,'x') for i in range(24)]
 p=OUT/'logs/near-fixture.bin';out=OUT/'logs/near-fixture.edges'
 with p.open('wb') as f:
  for i,s in enumerate(strings):
   b=s.encode();f.write(struct.pack('<BI',int(i%4!=0),len(b))+b)
 near_binary(p,out)
 matches={(min(a,b),max(a,b),n,d) for a,b,n,d in (map(int,s.split()) for s in out.read_text().splitlines())}
 allg=[{s[k:k+5] for k in range(max(1,len(s)-4))} for s in strings];truth=set()
 for i,g in enumerate(allg):
  for j in range(i):
   h=allg[j];n=len(g&h);d=len(g|h)
   if (i%4 or j%4) and 5*n>=4*d:truth.add((j,i,n,d))
 assert matches==truth and matches
 return len(truth)
def run():
 prog('decontaminate_exact_and_near')
 fixture=test_join()
 eligible=load(OUT/'withheld/eligible.json');join=load(OUT/'metadata/join.json')
 assert join['counts']['eligible_before_independence']==len(eligible) and sh(OUT/'withheld/eligible.json')==join['eligible_sha256']
 ids=sorted(eligible);idx={k:i for i,k in enumerate(ids)}
 docs={};refs=[];owners=[]
 def view(s):
  if s not in docs:docs[s]=len(refs);refs.append(set());owners.append(set())
  return docs[s]
 with gzip.open(OUT/'withheld/reference-prompts.jsonl.gz','rt') as f:
  for s,labels in map(json.loads,f):refs[view(s)].update(labels)
 hashes={h for v in eligible.values() for h in v['responses_norm_sha256']}
 protected_answers={}
 with gzip.open(OUT/'withheld/reference-answers.jsonl.gz','rt') as f:
  for h,names in map(json.loads,f):
   if h in hashes:protected_answers[h]=names
 for i,r in enumerate(data('preference')):
  k=key(r)
  if k in eligible and eligible[k]['pref_i']==i:
   for s in views(r['context']):
    if s:owners[view(s)].add(idx[k])
 src=OUT/'withheld/documents.bin'
 with src.open('wb') as f:
  for s,d in docs.items():
   b=s.encode();f.write(struct.pack('<BI',int(bool(owners[d])),len(b))+b)
 prog('complete_jaccard_join',documents=len(docs),candidate_pairs=len(ids))
 edges=OUT/'withheld/near-edges.txt';near_binary(src,edges)
 parent=list(range(len(ids)))
 def root(i):
  while i!=parent[i]:
   parent[i]=parent[parent[i]];i=parent[i]
  return i
 def unite(oo):
  if not oo:return
  it=iter(oo);a=root(next(it))
  for b in it:
   b=root(b)
   if a!=b:
    parent[max(a,b)]=min(a,b);a=min(a,b)
 direct=collections.defaultdict(set);kinds=collections.defaultdict(set)
 for i,(ref,oo) in enumerate(zip(refs,owners)):
  unite(oo)
  for j in oo:
   if ref:direct[j].update(ref);kinds[j].add('exact_prompt_or_turn')
 for s in edges.read_text().splitlines():
  a,b,n,d=map(int,s.split());assert n*5>=4*d
  oo=owners[a]|owners[b];unite(oo)
  for side,other in ((a,b),(b,a)):
   if refs[other]:
    for j in owners[side]:
     direct[j].update(refs[other]);kinds[j].add('near_prompt_or_turn')
 for i,k in enumerate(ids):
  for h in eligible[k]['responses_norm_sha256']:
   if h in protected_answers:direct[i].update(protected_answers[h]);kinds[i].add('exact_answer')
 ext={root(i) for i in direct};used=set();used_ans=set();frame=[];reason={};buckets=collections.defaultdict(list)
 for k in sorted(ids,key=lambda k:ranks('representative',k)):
  i=idx[k];group=root(i);v=eligible[k];aa=set(v['responses_norm_sha256'])
  if group in ext:reason[k]='protected_component';continue
  if group in used:reason[k]='same_question_component';continue
  if aa&used_ans:reason[k]='repeated_candidate_text';continue
  frame.append(k);used.add(group);used_ans.update(aa);buckets[v['winner_band']].append(k)
 n=min(map(len,[buckets['short'],buckets['long']]))
 balance=sorted([k for s in ('short','long') for k in sorted(buckets[s],key=lambda k:ranks('balance',k))[:n]])
 assert len({root(idx[k]) for k in balance})==len(balance) and len(balance)==2*n
 sample=sorted(balance,key=lambda k:ranks('specificity',k))[:50]
 with gzip.open(OUT/'withheld/documents-map.jsonl.gz','wt') as f:
  for s,d in docs.items():
   f.write(json.dumps(dict(id=d,view_sha256=sha(s.encode()),labels=sorted(refs[d]),owners=[ids[j] for j in sorted(owners[d])]))+'\n')
 save('withheld/exclusions.json',dict(exclusive=reason,direct_protected={ids[i]:dict(corpora=sorted(names),methods=sorted(kinds[i])) for i,names in direct.items()}))
 save('withheld/freeze.json',dict(frame=frame,balanced=balance,specificity_sample=sample,seed=SEED))
 stats=dict(test_fixture_edges=fixture,normalized_docs=len(docs),verified_near_edges=len(edges.read_text().splitlines()),eligible=len(ids),directly_protected_pairs=len(direct),
   protected_pair_counts_by_source=collections.Counter(n for ns in direct.values() for n in ns),
   direct_pair_counts_by_method=collections.Counter(n for ns in kinds.values() for n in ns),exclusive_rejections=collections.Counter(reason.values()),independent_frame=len(frame),
   pre_balance={k:len(v) for k,v in buckets.items()},balanced_per_band=n,independent_balanced_pairs=len(balance),mirrored_sequences=2*len(balance),
   sample_n=len(sample),sample_frame_hash=sh(OUT/'withheld/freeze.json'),near_edges_sha256=sh(edges),zero_protected_components_retained=not any(root(idx[k]) in ext for k in balance))
 assert sum(stats['exclusive_rejections'].values())+len(frame)==len(ids)
 save('metadata/decontamination.json',stats);prog('balanced_frame_frozen',independent_pairs=len(balance),blind_sample=len(sample))
if __name__=='__main__':run()
