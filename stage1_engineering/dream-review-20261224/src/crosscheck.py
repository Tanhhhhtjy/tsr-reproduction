"""Recover from original slot table, fixed archived draw order and shuffled plain code file."""
import sys
from pathlib import Path
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from source import *
a=json.loads((HERE/'checks/stance.json').read_bytes())
index={x['issue']:x for x in a['rows']}
ref=peer('trace-hashes.json')
tags=''.join(v.split(maxsplit=1)[1].replace(' ','')for v in peer('trace-codes.txt').splitlines() if v.strip())
assert len(tags)==len(ref)==181 and all(r['tag']==tags[n]and r['seq']==n for n,r in enumerate(ref))
relation={r['key']:r['tag'] for r in ref}
series={int(n):codes for n,codes in (line.split() for line in peer('issues.txt').splitlines() if line.strip())}
assert len(series)==13 and set(index)==set(series)
scores={v['key']:v['score'] for v in fresh('scores')}
order=fresh('order')
slots=fresh('slots')
votes=fresh('votes')
results={}
linked=0
for n,codes in series.items():
 uid=ref[n]['root']
 row=index[n]
 assert row['root_sha']==h(uid)
 s=[x for x in slots if x['root']==uid and x['arm']=='h']
 assert len(s)==7
 arr=[r['key']for r in sorted(s,key=lambda x:x['slot']) if r['excluded']==None and scores[r['key']]==5]
 assert len(arr)==len(set(arr))==len(codes)==len(row['items'])
 original=order[uid]['h']
 assert len(codes)==original['max_count'] and arr[0]==original['first']==ref[n]['first']
 mapping=dict(zip(sorted(arr,key=lambda k:h('peer-text/20261218/'+k)),codes))
 seq=[k for k in original['order'] if k in arr]
 assert set(seq)==set(arr)
 grades=['?' if k not in votes else 'N' if votes[k]==['N','N'] else 'Y' if votes[k]==['Y','Y'] else 'U' for k in seq]
 accepted=grades.index('Y')
 assert accepted>0 and accepted==len(grades)-1-grades.count('?') and seq[accepted]==ref[n]['key']
 assert all(g=='?' for g in grades[accepted+1:]) and '?'not in grades[:accepted]
 raw=''.join(mapping[k]for k in seq)
 assert row['clear']==(raw[0]=='-'and raw[accepted]=='+')
 for i,item in enumerate(row['items']):
  assert item['order']==i and item['code']==raw[i] and item['grade']==grades[i]
  assert item['anon']==h('cross-20261224/'+seq[i])
  assert item['role']==('first'if i==0 else 'compared'if i==accepted else 'other')
 for label,exclude in [('affirmative','NB-'),('no_repeat','B-')]:
  stops=['X']+[grades[i]for i in range(accepted,0,-1)if raw[i] not in exclude]
  assert row['stops'][label]==stops[-1]
 pre=[(i,relation[seq[i]]) for i in range(1,accepted) if raw[i]=='+' and grades[i]=='N']
 results[n]={'direction_codes':raw,'whole_vote_codes':''.join(grades),'local_positive_prior_double_no':pre,
             'other':len(arr)-2,'repeated_positive_negative':bool(row['clear'] and pre)}
 linked+=len(arr)
for k,ids in [('all13',list(series)),('clear',[19,36,66,100,135,160]),('excluded',[14,20,22,50,126,147,180]),('clear_without_previews',[19,36,100,135])]:
 g=a['stats'][k]
 assert len(ids)==g['n']and g['peers']==sum(results[i]['other']for i in ids)
 assert g['triples']==[i for i in ids if results[i]['repeated_positive_negative']]
 for c,table in g['codes'].items():
  for vote,total in table.items():
   assert sum(sum(x==c and y==vote and y!='Y' for x,y in zip(r['direction_codes'][1:],r['whole_vote_codes'][1:])) for r in [results[i]for i in ids])==total
 for name,tally in g['stops'].items():
  assert Counter(index[i]['stops'][name]for i in ids)==tally
report=dict(ok=True,issues=len(results),linked_slots=linked,source_data=seen,reconstructed=results,
    analysis=h((HERE/'checks/stance.json').read_bytes()),scope='No new adjudication. Earlier notes T=related only, X=no link. Issue names not used as truth.')
print(store('checks/independent.json',report),linked,[n for n in results if results[n]['repeated_positive_negative']])
