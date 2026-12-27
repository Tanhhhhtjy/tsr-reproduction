"""Independent audit: join blind receipts to raw output by exact contents, not by role map."""
import sys,collections,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_raw import *
from multinomial import audit
C=R/'cap';S=rd('summary.json');rows=rd('rows.json');f=orig()
def rawmap(folder,name):
 r=rd(folder/'raw'/(name+'.json'))
 return {(v['id'],v['slot']):v for v in r['rows']}
notes=rawmap(R,'notes');original=rawmap(R,'answers');extra=rawmap(C,'answers')
def ballots(folder,kind):
 p=rd(folder/'protocol.json')
 receipts=rd(folder/'checks'/(kind+'-seals.json'))
 returned=dict(l.split() for l in (folder/'logs'/(kind+'-returns.txt')).read_text().splitlines() if l.strip())
 assert set(receipts)==set(returned) and len(receipts)==4
 allm=collections.defaultdict(str)
 byq={r['q'] if kind=='review' else 'REQUEST:\n'+r['q']+'\n\nEXAMPLE CANDIDATE:\n'+r['draft']:i for i,r in f.items()}
 for panel in p['review'][kind]:
  seen=set()
  for n in panel:
   d=folder/kind/n;tally=rd(d/'votes.json');rec=rd(d/'receipt.json')
   assert pin(d/'votes.json')==rec['votes']==returned[n] and pin(d/'packet.json')==rec['packet'] and rec==receipts[n]
   assert len(tally)==rec['n']
   packets=rd(d/'packet.json')
   assert all(set(t)=={'prompt','answer','id'} for t in packets) and len(set(x['prompt'] for x in packets))==len(tally)
   for z in packets:
    key=byq[z['prompt']],z['answer'].removeprefix('PROPOSED TEST:\n').strip() if kind=='audit' else z['answer'].strip()
    assert key not in seen;seen.add(key)
    allm[key]+=tally[z['id']][0]
  assert seen==set(allm)
 assert all(len(v)==2 for v in allm.values())
 return allm
def signatures(rr):return {(i,v['text'].strip()) for (i,k),v in rr.items()}
tests=ballots(R,'audit');orate=ballots(R,'review');erate=ballots(C,'review')
assert set(tests)==signatures(notes) and set(orate)==signatures(original) and set(erate)==signatures(extra)-set(orate)
total_ballots=2*(len(tests)+len(orate)+len(erate));assert total_ballots==S['cost']['ballots']
assert pin('rows.json')==S['rows'] and pin('protocol.json')==S['protocol'] and pin(C/'protocol.json')==S['protocol_cap']
assert len(notes)==114 and len(notes)+len(original)+len(extra)==S['cost']['generations']
first={i for (i,_),v in tests.items() if 'X' in v}
second={i for (i,_),v in orate.items() if 'X' in v}
last={i for (i,_),v in erate.items() if 'X' in v}
assert len(original)==2*(len(f)-len(first))
assert sum(l['seconds'] for l in S['cost']['leases'])==S['cost']['gpu_seconds']
def control():
 same={};deltas={}
 for i,k in original:
  a,b=original[i,'Q'],original[i,'H'];assert a['seed']==b['seed']
  m=a['prompt_ids']==b['prompt_ids'];o=a['text'].strip()==b['text'].strip()
  same[i]=(m,o)
  if m and not o:
   n=next((j for j,(u,v) in enumerate(zip(a['token_ids'],b['token_ids'])) if u!=v),min(len(a['token_ids']),len(b['token_ids'])))
   deltas[i]=dict(prefix_tokens=n,different_labels=rows[i]['Q']['original']['approved']!=rows[i]['H']['original']['approved'])
 assert sum(x[0] for x in same.values())==S['original_instrument']['matched_inputs']
 assert sum(x[1] for x in same.values())==S['original_instrument']['matched_answers']
 assert sum(all(x) for x in same.values())==S['original_instrument']['joint_identical']
 return deltas
sub=rd(D/'private/frame.json');before=rd(D/'rows.json');coverage=rd(D/'checks/coverage.json')['per_id']
count=0
for label in ['original','supplement']:
 data=original if label=='original' else {**original,**extra}
 seen=first|second|(last if label!='original' else set());ids=set(f)-seen
 assert sorted(seen)==S[label]['withdrawn']
 y={};hit={};visible={};valid={}
 for (i,a),r in data.items():
  if i not in ids:continue
  rec=rows[i][a];b={**orate,**erate}[i,r['text'].strip()]
  assert rec[label]['votes']==b and rec[label]['text_hash']==r['output_hash']
  u=notes[i,a];m=tests[i,u['text'].strip()];assert rec['check']==m
  y[i,a]=int(r['finish']=='stop' and len(r['text'])<=2500 and r['text'].strip()!='' and b=='YY')
  visible[i,a]=int(m=='TT');hit[i,a]=visible[i,a] if label=='supplement' or not malformed(u) else 0
  valid[i,a]=int(set(m)<=set('TV'))
  assert rec[label]['approved']==y[i,a]
 sets=dict(all=ids,bad={i for i in ids if sub[i]['previous'][0]=='N'},good={i for i in ids if sub[i]['previous'][0]=='Y'},both_bad={i for i in ids if sub[i]['previous']=='NN'},hard={i for i in ids if sub[i]['hard']},all14={i for i in ids if sub[i]['all14']},unconfirmed={i for i in ids if not coverage[i]['known'] and not sub[i]['hard']},no_long_overlap={i for i in ids if max(rows[i][a]['draft_overlap_words'] for a in 'QH')<8})
 for name,used in sets.items():
  g=S[label]['groups'][name];assert len(used)==g['n']
  for arm in 'QH':
   z=g[arm]
   for key,field in [('hits',hit),('all_visible_hits',visible),('qualified',y),('useful_visible',valid)]:assert z[key]==sum(field[i,arm] for i in used)
   assert z['hit_pass']==sum(y[i,arm]*hit[i,arm] for i in used)
   assert z['hit_failed']==sum((1-y[i,arm])*hit[i,arm] for i in used)
  assert g['new_to_archive']==sum(not coverage[i]['known'] and y[i,'H']+y[i,'Q']>0 for i in used)
  for key,field in [('diff',y),('hit_diff',hit),('visible_diff',visible)]:
   sr=g[key];d=[field[i,'H']-field[i,'Q'] for i in used]
   prob,ci=audit(d)
   assert sr['gain']==d.count(1) and sr['loss']==d.count(-1) and sr['net']==sum(d)
   assert sr['bootstrap95_pp']==ci and sr['exact_p']==prob
   count+=1
  assert g['A']==sum(before[i]['A']['qualified'] for i in used) and g['C']==sum(before[i]['C']['qualified'] for i in used)
out=dict(verified=True,ballots=total_ballots,unique_notes=len(tests),unique_final_primary=len(orate),unique_final_additional=len(erate),estimates_checked=count,withdrawn=[len(first),len(second),len(last)],same_prompt_divergences=control(),summary=pin('summary.json'),review_independence='same-family',script=pin('src/verify.py'),source='text join without secret key or mapping, paired exact multinomial enumeration')
save('checks/recomputed.json',out);print(out)
