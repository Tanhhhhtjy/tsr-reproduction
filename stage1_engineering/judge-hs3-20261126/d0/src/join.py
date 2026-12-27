import itertools,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
def run():
 rev=load(OUT/'metadata/mirror.json')['sha']
 assert rev=='f6d145777bcbde96137596340fab89793acd1031' and sh(W)=='42814cbf8a18e4acb6fcb4f03f93d5338ad3a27a5f1a6f3f6c0ede76219729ce'
 files={}
 for side in ('feedback','preference'):
  p=OUT/'sources'/side/'train.jsonl.gz'
  e=next(i for i in load(OUT/'metadata'/f'{side}-tree.json') if i['path']==side+'/train.jsonl.gz')
  assert e['lfs']['oid']==sh(p) and e['size']==p.stat().st_size
  files[side]={'sha256':e['lfs']['oid'],'bytes':e['size'],'url':f'https://hf-mirror.com/datasets/nvidia/HelpSteer3/resolve/{rev}/{side}/train.jsonl.gz'}
 lock=dict(writer_sha256=sh(W),revision=rev,files=files,license='CC-BY-4.0',seed=SEED,prefix_regex=HEADER.pattern,leak_regex=LEAK.pattern,
   join='Full case-, whitespace- and order-sensitive structured context and both candidate strings, canonical JSON SHA-256 index plus equality check. Identical copies count once. A key with inconsistent published numeric votes is excluded; remaining multiple feedback versions compete under the same shortest-combination rule within each intact feedback row.',
   selection='Shortest total post-prefix Unicode whitespace words among exact-template grade-consistent combinations; tie by total stripped-prefix body characters then original feedback row and annotation indices. Apply length and comparison gates to chosen combination once; no alternate salvage.',
   lengths='15..90 inclusive on each review and total <=160 words; winner/loser lengths in Python Unicode code points, equal response lengths excluded.',
   independence='NFKC, casefold and collapsed whitespace, exact and exhaustive >=0.8 character 5-gram Jaccard on whole prompt and substantive user turns (>=36 normalized chars) across candidate and protected prompts. Remove protected connected components. At most one row per remaining component; remove repeated normalized answer hashes. Ignore labels to choose representatives.',
   balance='Independently sort each length band by SHA-256 of seed|balance|pair hash, take same number in each. Fixed-seed simple random 50 pairs from balanced frame by SHA-256 of seed|specificity|pair hash; no replacements. Programmatic eligibility distinct from blinded specificity outcome.')
 save('metadata/lock.json',lock);prog('exact_join_and_filter')
 # Keep only necessary fields of feedback from the approved source.
 lookup={};counts=collections.Counter();fail=collections.Counter();quality=collections.Counter();votes=collections.Counter()
 for j,r in enumerate(data('feedback')):
  k=key(r);counts['feedback_input']+=1
  h=sha(enc([r['feedback1'],r['feedback2']]))
  if k in lookup:counts['feedback_extra_duplicate_rows']+=1
  bucket=lookup.setdefault(k,{})
  if h not in bucket:bucket[h]=(j,r)
  else:counts['repeated_feedback_annotation_sets']+=1
 pre={};conflicting=set()
 for i,r in enumerate(data('preference')):
  counts['preference_input']+=1;k=key(r)
  if k in pre:
   counts['extra_preference_rows']+=1
   if pre[k][1]['overall_preference']!=r['overall_preference']:conflicting.add(k)
   continue
  pre[k]=(i,{v:r[v] for v in ('context','response1','response2','domain','language','overall_preference')})
 seen=set(pre);candidates={}
 for k,(i,r) in pre.items():
  if k not in lookup:fail['no_exact_feedback_key']+=1;continue
  for j,f in lookup[k].values():
   assert all(f[v]==r[v] for v in ('context','response1','response2','domain','language'))
  counts['exact_join']+=1
  if k in conflicting:fail['disagreeing_published_scores_for_identical_pair']+=1;continue
  g=r['overall_preference'];assert type(g) is int and -3<=g<=3
  if not g:fail['tie']+=1;continue
  counts['direct_join']+=1;winner=int(g>0);votes[g]+=1
  choices=[];both=False
  for j,f in lookup[k].values():
   lists=[]
   for name in ('feedback1','feedback2'):
    values=f[name];assert isinstance(values,list) and all(isinstance(s,str) for s in values)
    feedback=[]
    for ix,s in enumerate(values):
     v=parse(s);quality['annotations_seen']+=1
     if v is not None:
      quality['exact_prefix']+=1
      if LEAK.search(v[2]):quality['all_header_matched_comparison_hits']+=1
      feedback.append((ix,v))
    lists.append(feedback)
   if not all(lists):continue
   both=True
   for pair in itertools.product(*lists):
    if pair[winner][1][0]<pair[1-winner][1][0]:continue
    choices.append((j,f,pair))
  if not both:fail['missing_exact_template_side']+=1;continue
  counts['both_template']+=1
  if not choices:fail['every_tier_combination_opposes_direct_vote']+=1;continue
  counts['tier_consistent']+=1
  j,f,((ai,a),(bi,b))=min(choices,key=lambda z:(sum(x[1][1] for x in z[2]),sum(len(x[1][2]) for x in z[2]),z[0],z[2][0][0],z[2][1][0]))
  if a[0]==b[0]:quality['selected_equal_tier_before_text_filters']+=1
  leaks=[bool(LEAK.search(v[2])) for v in (a,b)]
  quality['selected_comparison_critique_hits_before_length']+=sum(leaks)
  quality['selected_comparison_pair_hits_before_length']+=any(leaks)
  if not(15<=a[1]<=90 and 15<=b[1]<=90 and a[1]+b[1]<=160):fail['selected_body_length']+=1;continue
  counts['length_compliant']+=1
  if any(leaks):fail['comparison_marker_after_length']+=1;continue
  counts['no_comparison_marker']+=1
  ra,rb=r['response1'],r['response2']
  if not norm(ra) or not norm(rb) or norm(ra)==norm(rb):fail['empty_or_identical_responses']+=1;continue
  if len(ra)==len(rb):fail['equal_candidate_length']+=1;continue
  assert all(set(v)>= {'role','content'} and isinstance(v['content'],str) for v in r['context'])
  marks=dict(key=k,pref_i=i,feedback_i=j,indices=[ai,bi],tier=[a[0],b[0]],body_words=[a[1],b[1]],suffix_offsets=[a[3],b[3]],
    context_hash=sha(enc(r['context'])),responses_sha256=[sha(x.encode()) for x in (ra,rb)],
    responses_norm_sha256=[sha(norm(x).encode()) for x in (ra,rb)],raw_feedback_sha256=[sha(s.encode()) for s in (f['feedback1'][ai],f['feedback2'][bi])],
    body_sha256=[sha(x[2].encode()) for x in (a,b)],source_lengths=[len(ra),len(rb)],winner=winner,preference=g,
    winner_band='short' if ((len(ra)<len(rb))==(winner==0)) else 'long',domain=r['domain'],language=r['language'])
  candidates[k]=marks
 counts['unique_feedback_keys']=len(lookup);counts['unique_preference_keys']=len(pre);counts['feedback_keys_without_preference']=len(set(lookup)-seen)
 counts['eligible_before_independence']=len(candidates);counts['published_score_conflict_keys']=len(conflicting)
 assert sum(fail.values())+len(candidates)==len(pre)
 save('withheld/eligible.json',candidates)
 save('metadata/join.json',dict(counts=counts,exclusive_rejections=fail,feedback_diagnostics=quality,direct_preference_distribution=votes,eligible_sha256=sh(OUT/'withheld/eligible.json')))
 prog('join_complete',eligible=len(candidates))
if __name__=='__main__':run()
