"""Countercheck for the claim 'shorter is better'. No new labels."""
from pathlib import Path
import json,statistics as st,collections,itertools
T=Path(__file__).resolve().parents[1]/'checks'
def get(n):return json.loads((T/n).read_bytes())
def store(n,v):(T/n).write_text(json.dumps(v,sort_keys=True,allow_nan=False,indent=1)+'\n')
def tab(a):
 return dict(n=len(a),mean=st.fmean(x['d'] for x in a),median=st.median(x['d']for x in a),longer=sum(x['d']>0 for x in a),ties=sum(x['d']==0 for x in a),per_prompt_win=st.fmean(x['p']for x in a))
def go():
 a=get('others.json'); z=get('endpoint-rows.json')
 out={};paired=[]
 for k in 'HB':
  b=[r for r in a if r['arm']==k]
  groups=collections.defaultdict(list)
  for r in b:groups[r['j']].append(r)
  eligible=[]
  for j,x in groups.items():
   good=[r['chars'] for r in x if r['mark']=='YY'];bad=[r['chars'] for r in x if r['mark']=='NN']
   if good and bad:
    ne=[v-w for v,w in itertools.product(good,bad)]
    eligible.append(dict(j=j,arm=k,good=len(good),bad=len(bad),d=st.fmean(ne),p=st.fmean((x>0)+.5*(x==0) for x in ne)))
  out[k]=tab(eligible)
  paired+=eligible
 totals={}
 for k,cond in [('Hlonger',lambda d:d>0),('Rlonger',lambda d:d<0),('near',lambda d:abs(d)<=100),('long',lambda d:d>100),('short',lambda d:d< -100)]:
  rr=[r for r in z if cond(r['d'])]
  g={}
  for j in ['M0','Mi']:
   x=[r for r in rr if r['source']==j]
   g[j]=dict(n=len(x),H_winner=sum(r['pair']=='H' for r in x),R_winner=sum(r['pair']=='R' for r in x),HH=sum(r['hm']=='YY'for r in x),RR=sum(r['rm']=='YY'for r in x))
  totals[k]=g
 store('quality.json',dict(same_question_unselected=out,by_source=totals))
 store('quality-rows.json',paired)
 print(out);print(totals['long'],totals['short'])
if __name__=='__main__':go()
