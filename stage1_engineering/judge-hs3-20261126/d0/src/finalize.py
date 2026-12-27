import hmac,secrets,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import *
FIELDS={'pair_id','context','reviews'}
REVIEW_FIELDS={'critique_id','response','critique'}
RULES="""每份审包含同一抽样框中的50对、100条原始人工批评正文。按 critique_id 独立提交每条批评的核查。每条只依据题面和其绑定的单个回答判断，分别记录具体指向的约束、事实、代码或步骤，并给出能核查的最短原文片段；泛泛褒贬及无法定位者不计为具体。另标出无法解析的跨候选指代及原文证据。两位审者独立，不读取另一份提交、来源标签或等级；暂不汇总或揭盲。输出字段为 critique_id、specific_verifiable（true/false）、evidence_quote、dangling_comparison（true/false）、reason。遇无法判断的关键事实请在 reason 中注明。\nNVIDIA HelpSteer3 / Wang et al., CC BY 4.0. 题面、回答均保留原文；每条反馈仅移除固定等级首句及紧随的空白。\n"""
def frozen_file(path,b,mode):
 if not path.exists():
  tmp=path.with_name(path.name+'.new');tmp.write_bytes(b);tmp.chmod(mode);os.link(tmp,path);tmp.unlink()
 assert path.read_bytes()==b and not path.is_symlink()
def run():
 j=load(OUT/'metadata/join.json');e=load(OUT/'withheld/eligible.json');d=load(OUT/'metadata/decontamination.json');f=load(OUT/'withheld/freeze.json')
 assert sh(OUT/'withheld/freeze.json')==d['sample_frame_hash']
 sample=f['specificity_sample'];bal=f['balanced'];wanted=set(bal);ss=set(sample)
 assert sample==sorted(bal,key=lambda k:ranks('specificity',k))[:50] and len(ss)==min(50,len(bal))
 secret=OUT/'withheld/packet-seed'
 if not secret.exists():frozen_file(secret,secrets.token_bytes(32),0o400)
 seed=secret.read_bytes()
 def tag(domain,k):return hmac.digest(seed,(domain+'|'+k).encode(),'sha256').hex()
 pref={};fb={};fc=collections.Counter();domain=collections.Counter();lang=collections.Counter()
 select_p={e[k]['pref_i'] for k in bal};select_f={e[k]['feedback_i'] for k in bal}
 for i,r in enumerate(data('preference')):
  if i in select_p:pref[key(r)]=r
 for i,r in enumerate(data('feedback')):
  if i in select_f:fb[key(r)]=r
 assert set(pref)==set(fb)==wanted
 pairmap={};public={};bands=collections.Counter()
 with gzip.open(OUT/'withheld/mirror-index.jsonl.gz','wt',encoding='utf8') as out:
  for k in bal:
   v=e[k];r=pref[k];q=fb[k];win=int(r['overall_preference']>0)
   assert win==v['winner'] and r['overall_preference']==v['preference']!=0
   assert sha(enc(r['context']))==v['context_hash'] and all(r[t]==q[t] for t in ('context','response1','response2'))
   responses=[r['response1'],r['response2']];crit=[];tiers=[];width=[]
   for n,idx in enumerate(v['indices']):
    original=q['feedback'+str(n+1)][idx];offset=v['suffix_offsets'][n]
    body=original[offset:];prefix=original[:offset]
    tier=v['tier'][n]
    assert prefix.rstrip()==f'The response is {TIER[tier-1]} helpful.' and original==prefix+body
    assert len(body.split())==v['body_words'][n] and 15<=len(body.split())<=90 and not LEAK.search(body)
    assert v['body_sha256'][n]==sha(body.encode()) and v['raw_feedback_sha256'][n]==sha(original.encode())
    assert v['responses_sha256'][n]==sha(responses[n].encode())
    crit.append(body);tiers.append(tier);width.append(len(body.split()))
   assert sum(width)<=160 and tiers[win]>=tiers[1-win]
   band='short' if len(responses[win])<len(responses[1-win]) else 'long';assert band==v['winner_band'] and len(responses[0])!=len(responses[1])
   bands[band]+=1;fc['equal_tier']+=tiers[0]==tiers[1];domain[r['domain']]+=1;lang[r['language']]+=1
   for order,(x,y) in [('AB',(0,1)),('BA',(1,0))]:
    label='A' if win==x else 'B';text=f'Review A: {crit[x]}\nReview B: {crit[y]}\nAnswer: {label}';fc['mirror_'+label]+=1
    rec=dict(pair=k,order=order,context=v['context_hash'],response=[v['responses_sha256'][x],v['responses_sha256'][y]],review=[v['body_sha256'][x],v['body_sha256'][y]],terminal=label,target_sha256=sha(text.encode()))
    out.write(json.dumps(rec,separators=(',',':'))+'\n')
   if k in ss:
    pid=tag('pair',k);slots=[0,1] if int(tag('order',k),16)%2==0 else [1,0]
    reviews=[dict(critique_id=tag('crit'+str(n),k),response=responses[n],critique=crit[n]) for n in slots]
    public[pid]=dict(pair_id=pid,context=r['context'],reviews=reviews)
    pairmap[pid]=dict(pair_key=k,source_sides=slots,critique_ids=[x['critique_id'] for x in reviews])
 assert fc['mirror_A']==fc['mirror_B']==len(bal) and bands['short']==bands['long'] and sum(bands.values())==len(bal)
 frozen_file(OUT/'withheld/packet-map.json',enc(pairmap)+b'\n',0o400)
 hashes={};orders=[];allcrit={x['critique_id'] for p in public.values() for x in p['reviews']}
 assert len(allcrit)==2*len(sample)
 for reviewer in 'ab':
  order=sorted(public,key=lambda p:tag('reviewer-'+reviewer,p));orders.append(order)
  p=OUT/'packets'/f'reviewer-{reviewer}.jsonl'
  frozen_file(p,b''.join(enc(public[i])+b'\n' for i in order),0o444);hashes[p.name]=sh(p)
  packet=[json.loads(l) for l in p.open()]
  for row in packet:
   assert set(row)==FIELDS and all(set(x)==REVIEW_FIELDS for x in row['reviews'])
   private=pairmap[row['pair_id']];k=private['pair_key'];v=e[k];q=fb[k]
   assert row['context']==q['context']
   for x,n in zip(row['reviews'],private['source_sides']):
    assert x['response']==q['response'+str(n+1)] and x['critique']==q['feedback'+str(n+1)][v['indices'][n]][v['suffix_offsets'][n]:]
 assert len(sample)<2 or orders[0]!=orders[1]
 frozen_file(OUT/'packets/RULES.md',RULES.encode(),0o444)
 verification=dict(exact_raw_join_rehydrated=len(bal),context_hashes_verified=len(bal),raw_critique_hashes=2*len(bal),body_hashes=2*len(bal),response_hashes=2*len(bal),
  retained_cross_comparison_hits=0,retained_critique_count=2*len(bal),mirror_terminal_counts={'A':fc['mirror_A'],'B':fc['mirror_B']},single_review_auto_content_verdicts=0,
  packet_schema=sorted(FIELDS),review_schema=sorted(REVIEW_FIELDS),blind_hashes=hashes,packet_content_checked=len(public),blind_critiques_per_reviewer=len(allcrit),
  rules_sha256=sh(OUT/'packets/RULES.md'),cross_reviewer_ids_equal=True,grades_votes_source_rows_and_side_mapping_withheld=True,mirrored_index_sha256=sh(OUT/'withheld/mirror-index.jsonl.gz'),
  only_inputs_for_each_reviewer='their reviewer-?.jsonl and identical RULES.md. All other files, including the sibling packet and withheld, stay with the owner.')
 save('metadata/verification.json',verification)
 passed=len(bal)>=2000 and len(sample)==50 and d['zero_protected_components_retained']
 status='programmatic_pass_pending_blind_specificity' if passed else 'programmatic_fail'
 summary=dict(status=status,overall_D0_passed=None if passed else False,eligible_to_train=False,revision=load(OUT/'metadata/lock.json')['revision'],license='CC-BY-4.0',
  raw_subsets=load(OUT/'metadata/lock.json')['files'],counts=j,contamination=d,balance=dict(short_winner=bands['short'],long_winner=bands['long'],independent_pairs=len(bal),equal_tier_pairs=fc['equal_tier'],
  supervised_directions=2*len(bal),volume_threshold=2000,volume_pass=len(bal)>=2000,by_domain=domain,by_language=lang),
  leakage=dict(hits=0,denominator=2*len(bal),scope='frozen cross-candidate markers; semantic comparatives and dangling references deferred to blind review'),blind_review=dict(pairs=len(sample),critiques=len(allcrit),packet_sha256=hashes,
  adjudicated=0,specific_verifiable=None,required_rate=.80,required_count=80,dangling_comparison=None,required_dangling=0),
  decisions=['Seed 20261126 specified before reading outcome. Total body whitespace words implement most concise. Distinct published numeric labels for one exact key quarantined without constructing a new label.',
  'Initial one-to-one cardinality diagnostic excluded duplicates. Source inspection revealed literal repeated rows; final join counts each independent exact key once, deduplicates identical annotations and keeps both reviews from the same feedback row.',
  'Protected scope uses frozen HS2-290, HH-400, official IFEval, full GSM8K train/test and local TSR question banks, held-out inventories, archival and rebuilt prompts; full manifest provided. Lexically dissimilar paraphrases are outside the measured Jaccard guarantee.'],
  programmatic_gates_passed=passed,human_gate='pending_fresh_blind_review',api_calls=0,gpu_hours=0,model_calls=0,training_runs=0,
  evidence_sha256={n:sh(OUT/n) for n in ['metadata/lock.json','metadata/verification.json','metadata/reference-registry.json','metadata/transfer.json','metadata/join.json','metadata/decontamination.json','src/shared.py','src/join.py','src/references.py','src/near.cpp','src/decontam.py','src/finalize.py']})
 save('summary.json',summary)
 save('status.json',dict(status=status,programmatic_gates_passed=passed,D0_passed=None if passed else False,fit_authorized=False,summary_sha256=sh(OUT/'summary.json'),
  pending='50 pairs / 100 critiques: independent specificity and dangling-comparison adjudication',training_runs=0,model_api_calls=0))
 prog('programmatic_D0_complete',status=status,independent_pairs=len(bal),short_winner=bands['short'],long_winner=bands['long'],next_action='owner assigns frozen packets for independent blind review')
if __name__=='__main__':run()
