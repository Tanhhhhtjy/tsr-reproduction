from pathlib import Path
import sys,collections,json,re,math,itertools,hashlib
sys.path.insert(0,str(Path(__file__).parent))
from common import *
from transformers import AutoTokenizer
sys.path.insert(0,str(T/'engineering/judge-causal-mask-20261122/work'))
from corpus import collect
rows=read_rows();reg=collect();docs=collections.defaultdict(list); by_pair={}; hashes={}; counts=collections.defaultdict(collections.Counter)
def doc(s,entity,view):
 s=norm(s)
 if s:docs[s].append((entity,view))
foreign={}
for name,path,hashed,rr in reg:
 for line,t in rr:
  k='ref:'+name+':'+json.dumps(line);foreign[k]=name;doc(t,k,'full')
hd={};invalid={};eligible_source={}; rating_sets={};rating_rows={}
for split,f in (('train','train.jsonl.gz'),('val','validation.jsonl.gz')):
 with gzip.open(E/'sources'/f,'rt') as stream:rs=[json.loads(l) for l in stream]
 rating_sets[split]={(x['prompt'],x['response']) for x in rs};rating_rows[split]=len(rs)
raw_ok=0;multiturn=0;malformed=0; signed_rows=0; same_text=[]; speaker_fields=set()
for i,r in enumerate(rows):
 sp=r['split'];z=r['preference_strength'];assert type(z)==int and -3<=z<=3
 counts[sp][str(z)]+=1;speaker_fields.update(r)
 assert all((r['prompt'],r['response_'+k]) in rating_sets[sp] for k in ('1','2'))
 votes=sorted(j['strength'] for j in r['all_preferences_unprocessed'] if j['strength']!=-100)
 m=min(3,len(votes));assert m>0
 groups=[votes[k:k+m] for k in range(len(votes)-m+1)];spread=min(x[-1]-x[0] for x in groups)
 assert z in {round(sum(x)/m) for x in groups if x[-1]-x[0]==spread};raw_ok+=1
 entity='hs:'+str(i);hd[entity]=i;doc(r['prompt'],entity,'full')
 try:hist=turns(r['prompt'])
 except ValueError:invalid[i]='bad_history';malformed+=1;continue
 if len(hist)>1:
  multiturn+=1
  for j,e in enumerate(hist):
   if e['role']=='user' and len(norm(e['content']))>=36:doc(e['content'],entity,'turn:'+str(j))
 if not all(r[k].strip() for k in ('response_1','response_2')):invalid[i]='empty'
 if norm(r['response_1'])==norm(r['response_2']):
  invalid[i]='identical_responses';same_text.append(i)
 by_pair[i]=key(json.dumps([norm(r['prompt']),sorted(norm(r[k]) for k in ('response_1','response_2'))],ensure_ascii=False))
# Complete Jaccard threshold join using global frequency-ordered prefix filtering.
# Exact matches use the canonical text, regardless of its length. Prefix sharing
# is necessary at threshold 0.8; obtain exact intersections for surviving pairs.
texts=list(docs);gs=[];vocab={};df=collections.Counter()
for s in texts:
 g={vocab.setdefault(s[k:k+5],len(vocab)) for k in range(max(1,len(s)-4))};gs.append(g);df.update(g)
def matches():
 inv=collections.defaultdict(list)
 for k in sorted(range(len(texts)),key=lambda j:len(gs[j])):
  g=gs[k];n=len(g);a=sorted(g,key=lambda t:(df[t],t));prefix=a[:n-((4*n+4)//5)+1]; seen=set()
  # Reference-reference edges are unnecessary, although reference prefixes must be indexed.
  for t in prefix:
   for j in inv[t]:
    if j in seen or 5*len(gs[j])<4*n:continue
    seen.add(j)
    if not (has_hs[k] or has_hs[j]):continue
    inter=len(g&gs[j]);union=n+len(gs[j])-inter
    if inter*5>=union*4:yield k,j,inter/union
  for t in prefix:inv[t].append(k)
has_hs=[any(a in hd for a,b in docs[s]) for s in texts]
parents=list(range(len(rows)))
def root(i):
 while i!=parents[i]:parents[i]=parents[parents[i]];i=parents[i]
 return i
external=collections.defaultdict(set);details=[];edges=collections.Counter();degree=collections.defaultdict(set)
def edge(A,B,score,method):
 (x,v),(y,w)=A,B
 if x==y or (x not in hd and y not in hd):return
 if x not in hd or (y in hd and hd[x]>hd[y]):x,y,v,w=y,x,w,v
 i=hd[x]
 if y in hd:
  j=hd[y];p,q=root(i),root(j);parents[max(p,q)]=min(p,q)
  grp='within_'+rows[i]['split'] if rows[i]['split']==rows[j]['split'] else 'train_val'
 else:external[i].add(foreign[y]);grp=foreign[y]
 kind='exact' if method=='exact' else 'near'
 edges[grp,kind]+=1;degree[grp,kind].add(i)
 if y in hd:degree[grp,kind].add(hd[y])
 details.append([i,v,y,w,kind,round(score,6)])
for s,items in docs.items():
 if len(items)>1 and any(a in hd for a,_ in items):
  for a,b in itertools.combinations(items,2):edge(a,b,1,'exact')
for k,j,sc in matches():
 for a in docs[texts[k]]:
  for b in docs[texts[j]]:edge(a,b,sc,'near')
clusters=collections.defaultdict(list)
for i in range(len(rows)):clusters[root(i)].append(i)
tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True);special=set(tok.all_special_tokens);out=[];lens={};dropped=collections.defaultdict(collections.Counter); states={};conflicts=[]
for group,ids in clusters.items():
 pool=[]
 # Prioritize protected corpus then validation. Do not mix dialog continuations or close rephrasings across arms.
 leaks=sorted(set().union(*(external.get(i,set()) for i in ids)))
 for i in ids:
  r=rows[i];s=r['split'];st=r['preference_strength'];reason=invalid.get(i)
  if any(t in x for t in special for x in [r['prompt'],r['response_1'],r['response_2']]):reason='reserved_tokens'
  if leaks:reason='protected_group'
  if reason:states[i]=reason;continue
  if st:
   aa=messages(tok,r,'judge');bb=messages(tok,r,'judge',True);assert {aa[2],bb[2]}=={'A','B'}
   ll=[len(aa[0])+1,len(bb[0])+1]
   if max(ll)>CAP:states[i]='over_context';continue
   lens[i]=ll
  else:
   ll=[len(messages(tok,r,'replay'))]
   if ll[0]+REPLAY_LIMIT>CAP:states[i]='over_context';continue
   lens[i]=ll
  pool.append(i)
 if not pool:continue
 # Cross-split closure is reserved for validation even if its row was otherwise invalid.
 if any(rows[i]['split']=='val' for i in ids):
  for i in pool:
   if rows[i]['split']=='train':states[i]='validation_group'
  pool=[i for i in pool if rows[i]['split']=='val']
 if not pool:continue
 # Two directions for the identical unordered pair must agree to train on it.
 winners=collections.defaultdict(set)
 for i in pool:
  r=rows[i];z=r['preference_strength']
  if z:winners[by_pair[i]].add(norm(r['response_1' if z<0 else 'response_2']))
 bad={k for k,v in winners.items() if len(v)>1}
 for i in pool:
  if by_pair[i] in bad:states[i]='pair_conflict';conflicts.append(i)
 pool=[i for i in pool if i not in states]
 if not pool:continue
 chosen=min(pool,key=lambda i:(rows[i]['preference_strength']==0,i))
 for i in pool:states[i]='retain' if i==chosen else 'within_group'
 r=rows[chosen];z=r['preference_strength']
 out.append(dict(row=chosen,group=group,split=r['split'],role='judge' if z else 'replay_pool',winner=(1 if z<0 else 2) if z else None,prompt_sha256=key(r['prompt']),lengths=lens[chosen]))
for i,r in enumerate(rows):dropped[r['split']+('/directed' if r['preference_strength'] else '/zero')][states[i]]+=1
assert len(states)==len(rows)
out.sort(key=lambda x:x['row']);dump(E/'index.json',out);dump(E/'overlaps.json',details)
d=dict(source_fields=sorted(speaker_fields),license='CC-BY-4.0; retain NVIDIA and authors, source, license and changes when redistributing',label_provenance='Scale AI human pairwise votes; no reported GPT-4/4o preference labels. No per-annotator identity certificate. ShareGPT may be present as input dialogue. No external preference, 5-attribute differences or rationales enter B1.',preference_file_sha256=sha(E/'sources/preference.jsonl.gz'),card=json.loads((E/'card-source.json').read_text()),five_attribute_response_rows_only_for_membership=rating_rows,all_membership_verified=True,raw_vote_numeric_compatibility=raw_ok,raw_vote_compatibility_rule='Drop -100 then take up to 3 closest scores (any equally minimal range) and rounded mean. This is a consistency witness, not a substitute label.',counts={k:dict(v) for k,v in counts.items()},distinct_exact_full_prompt=len(set(x['prompt'] for x in rows)),multiturn=multiturn,malformed=malformed,same_text_rows=same_text,conflicting_pair_rows=conflicts,corpora=[dict(name=n,path=p,sha256=h,count=len(rr)) for n,p,h,rr in reg],dedup='Full prompts and all substantive user turns (>=36 normalized characters in multi-turn contexts), NFKC casefold whitespace; exact or complete >=0.8 Jaccard join of character 5-gram sets. Connected components; protected > val > train; at most one row/group, direct label before zero then original file order. No semantic paraphrase guarantee.',affected_HelpSteer_row_counts_by_corpus={a+'/'+b:len(ids) for (a,b),ids in degree.items()},external_direct_unique_rows=len(external),splits_x_status=dropped,trained=0,formally_trained=0,supporting_files={k:sha(E/'sources'/k) for k in ('README.md','preference.jsonl.gz','train.jsonl.gz','validation.jsonl.gz')},attribution='Wang et al., HelpSteer2-Preference (NVIDIA), CC BY 4.0, https://creativecommons.org/licenses/by/4.0/; derived index removes duplicates and makes chosen/rejected explicit.')
dump(E/'audit.json',d)
print('final',dict(dropped),d['affected_HelpSteer_row_counts_by_corpus'],flush=True)
