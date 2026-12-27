"""Join the previous notes, first-EOS analysis and archived supply to disjoint error cases.
No answer access. Never use a grade as training data or revise a vote.
"""
from pathlib import Path
from collections import Counter,defaultdict
import sys,json,statistics as st
sys.path.insert(0,str(Path(__file__).resolve().parent))
from notes import selected,notes,sha
from join import R,d,put,get,inputs
def note_ledger():
 item=selected(); c=R/'checks/note-codes.txt'
 assert sha(c.read_bytes())=='32443df4dd140e6bf5f069e17e4a3e79e441e4b728cd2a997e2d6d67143d048e'
 tags=[]
 for line in c.read_text().splitlines():
  start,*batch=line.split();assert int(start)==len(tags)
  assert set(batch)<={'E','M','EM','L','U'}
  tags.extend(batch)
 rows=defaultdict(list)
 for cnt,((key,pair,team,why),code)in enumerate(zip(notes(),tags,strict=True)):
  panel,j,prop=item[pair]
  rows[panel,j,prop].append(dict(ix=cnt,team=team,bind=key,note=sha(why.encode()),category=code))
 by=defaultdict(list);ledger=[]
 for (panel,j,prop),r in rows.items():
  assert {x['team']for x in r}=={0,1} and len(r)==2
  ts=sorted(x['category']for x in r)
  ledger.append(dict(panel=panel,j=j,role=prop,notes=r))
  by[panel+'_'+prop].append(ts)
 report={}
 for k,panel in by.items():
  report[k]=dict(n=len(panel),both_substantive=sum(not(set(t)&{'L','U'})for t in panel),
      both_E=sum(all('E'in x for x in t)for t in panel),both_M=sum(all('M'in x for x in t)for t in panel),both_EM=sum(t==['EM','EM'] for t in panel),
      one_E=sum(any('E'in x for x in t)for t in panel),one_M=sum(any('M'in x for x in t)for t in panel),
      L_either=sum('L'in t for t in panel),U_either=sum('U'in t for t in panel),table=dict(Counter('/'.join(t) for t in panel)))
 put('coded-notes.json',ledger)
 return report
def main():
 used=get(R/'checks/used.json')['primary']
 scores=get(d('supply')/'rows.json');e=get(d('pair-shift')/'checks/token-bounds.json');meta=get(d('pair-shift')/'checks/sensitivity-rows.json')
 subset=[r for r in used if r['stratum']=='R_short']
 rows=[]
 for v in subset:
  j=v['j'];i=v['id'];own=v['hv'];other=v['rv'];ans=scores[i]
  tag='both_fail' if own==other=='NN' else 'both_pass' if own==other=='YY' else 'R_only' if other=='YY' and own=='NN' else 'H_only' if own=='YY'and other=='NN' else 'uncertain'
  w=dict(j=j,group=tag,d=v['d'],R=v['r'],s=v['s'],gap=v['gap'],direct=v['pair'],H_pushed=v['up'],R_log_fell=meta[i]['R']['total']<0,H_log_fell=meta[i]['H']['total']<0,body_only_push=e[i]['body']>0,include_first_stop=e[i]['live']>0,norm_push=meta[i]['H']['norm']>meta[i]['R']['norm'])
  for key in 'HB':
   eligible=[z for z in ans[key]if z['reason']=='eligible']
   top=[z for z in eligible if z['score']==5]
   ok=[z for z in top if z['votes']=='YY']
   w[key]=dict(top_ok=int(bool(ok)),top_close=int(any(abs(z['L']-v['r'])<=100 for z in top)),top_close_ok=int(any(abs(z['L']-v['r'])<=100 for z in ok)),top_not_longer_ok=int(any(z['L']<=v['h'] for z in ok)),top_shorter_ok=int(any(z['L']<v['h'] for z in ok)),any_ok=int(any(z['votes']=='YY' for z in eligible)),all_NN=int(all(z['votes']=='NN' for z in eligible)),n=len(eligible))
  rows.append(w)
 out={}
 for g in ['R_only','H_only','both_fail','both_pass','uncertain','all']:
  z=[v for v in rows if g=='all'or v['group']==g]
  cnt=Counter()
  for w in z:
   for k in ['H_pushed','R_log_fell','H_log_fell','body_only_push','include_first_stop','norm_push']:cnt[k]+=w[k]
   cnt['win_'+w['direct']]+=1
   for m in ['top_ok','top_close','top_close_ok','top_not_longer_ok','top_shorter_ok','any_ok','all_NN']:
    h=w['H'][m];b=w['B'][m]
    cnt['before_'+m]+=h;cnt['after_'+m]+=b;cnt['either_'+m]+=int(bool(h or b))
    cnt['both_'+m]+=h*b
  out[g]=dict(n=len(z),**cnt)
 put('opportunities.json',rows)
 hints=note_ledger()
 result=dict(reason_tags=hints,conditional=out,posthoc=True,training=0,GPU=0,external=0,new_votes=0)
 put('added.json',result)
 put('evidence-inputs.json',inputs)
 print(json.dumps(hints))
 for k in ['R_only','H_only','both_fail','both_pass','uncertain']:
  print(k,[(i,out[k][i])for i in ['n','H_pushed','R_log_fell','body_only_push','include_first_stop','norm_push']])
 print('both_fail',out['both_fail'])
if __name__=='__main__':main()
