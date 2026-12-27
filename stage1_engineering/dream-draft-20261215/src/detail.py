"""Descriptive diagnostics after the registered primary statistics. No new pass criteria."""
import sys,difflib,re,statistics,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
assert read(R/'checks/recomputed.json')['verified']
f=read(R/'private/frame.json');s=read(R/'rows.json')
o={(r['id'],r['slot']):r['text'] for r in read(receipt('base'))['rows']}
keep=[i for i,r in s.items() if not r['withdrawn']]
def words(x):return re.findall(r'\w+|[^\w\s]',x.casefold())
def group(ids):
 gains={};edit={};review={}
 for a in 'ABC':
  marks=[s[i][a]['votes'] for i in ids];n=len(marks)
  review[a]=dict(n=n,yes_each=[sum(v[j]=='Y' for v in marks) for j in range(2)],both_Y=marks.count('YY'),both_N=marks.count('NN'),same=sum(v[0]==v[1] for v in marks),with_U=sum('U' in v for v in marks),split_Y_N=sum(sorted(v)==['N','Y'] for v in marks))
 for a in 'BC':
  old=lambda i:f[i]['previous']['CB'.index(a)]=='Y'
  new=lambda i:s[i][a]['qualified']
  edit[a]={}
  for prior in (False,True):
   chosen=[i for i in ids if old(i)==prior]
   if not chosen:continue
   matches={i:difflib.SequenceMatcher(None,words(f[i][a]),words(o[i,a]),autojunk=False).ratio() for i in chosen}
   edit[a]['good' if prior else 'bad']=dict(n=len(chosen),qualified=sum(map(new,chosen)),exact=sum(s[i][a]['same_'+a] for i in chosen),median_token_similarity=statistics.median(matches.values()),median_draft_chars=statistics.median(len(f[i][a]) for i in chosen),median_final_chars=statistics.median(s[i][a]['chars'] for i in chosen),eligibility_loss=sum(not s[i][a]['legal'] for i in chosen))
 for a,b in ['CA','CB','BA']:
  eligible=[i for i in ids if s[i][a]['legal'] and s[i][b]['legal']]
  wa=[i for i in ids if s[i][a]['qualified'] and not s[i][b]['qualified']]
  wb=[i for i in ids if not s[i][a]['qualified'] and s[i][b]['qualified']]
  gains[a+b]=dict(gain_ids=wa,loss_ids=wb,both_eligible=len(eligible),on_both_eligible_net=sum(s[i][a]['qualified']-s[i][b]['qualified'] for i in eligible),gain_against_NN=sum(s[i][b]['status']=='fail' for i in wa),loss_to_NN=sum(s[i][a]['status']=='fail' for i in wb))
 return dict(pairs=gains,edit=edit,review=review)
groups={'all':keep,'NN':[i for i in keep if f[i]['previous']=='NN'],'hard':[i for i in keep if f[i]['hard']],'YY':[i for i in keep if f[i]['previous']=='YY']}
d={k:group(ids) for k,ids in groups.items() if ids}
write(R/'checks/detail.json',d)
print('review',d['all']['review']);print('copy',d['all']['edit']);print('pairs',{k:{a:b for a,b in v.items() if 'ids' not in a} for k,v in d['all']['pairs'].items()})
