import math,statistics,collections
def exact(k,n):
 if not n:return [None,None]
 def lower(x):
  if x==0:return 0.
  a,b=0.,1.
  for _ in range(60):
   p=(a+b)/2;f=sum(math.comb(n,i)*p**i*(1-p)**(n-i) for i in range(x,n+1))
   if f<.025:a=p
   else:b=p
  return (a+b)/2
 return [lower(k),1-lower(n-k)]
def classify(h,r):
 margin=h-r
 return 'none' if margin<=0 else 'R' if -r>h else 'H' if h>-r else 'equal'
def ballot(cd):
 n=len(cd);c=collections.Counter(cd);k=n-c['none']
 sub=dict(n=n,improved=k,not_improved=c['none'],equal=c['equal'])
 for role in ['R','H']:
  num=c[role];ci=exact(num,k)
  sub[role]=dict(count=num,frac=num/k if k else None,ci=ci,dominant=(bool(k)and num*2>n and ci[0]>.5))
 return sub
def branch(d):
 if not d['n']:return 'NO_SUPPORT'
 return 'REJECTED_SIDE_DOMINANT' if d['R']['dominant'] else 'CHOSEN_SIDE_DOMINANT' if d['H']['dominant'] else 'NO_MAJORITY'
def describe(groups,detail=False):
 n=len(groups)
 if not n:return dict(n=0)
 card={i:classify(v['H'],v['R']) for i,v in groups.items()};a=ballot(list(card.values()))
 vec=list(groups.values())
 gain=[v for v in vec if v['H']>v['R']]
 out=dict(n=n,base=a,outcome=branch(a),
  higher_H=sum(v['H']>0 for v in vec),lower_R=sum(v['R']<0 for v in vec),non_growing_H_with_gain=sum(v['H']<=0 for v in gain),positive_H_with_gain=sum(v['H']>0 for v in gain),
  lower_both_with_gain=sum(v['H']<0 for v in gain),higher_both_with_gain=sum(v['R']>0 for v in gain),
  opposite=sum(v['H']<v['R']for v in vec),exact=sum(v['H']==v['R']for v in vec),
  quadrant={k:sum((('+' if v['H']>0 else '-' if v['H']<0 else '=')+('+' if v['R']>0 else '-' if v['R']<0 else '='))==k for v in vec) for k in ['++','+-','-+','--','==','+=','-=','=+','=-']},
  avg_tokens={k:statistics.mean(v[k+'n'] for v in vec)for k in ['H','R']},avg_chars={k:statistics.mean(v[k+'_length']for v in vec)for k in ['H','R']})
 numbers=dict(H=[v['H']for v in vec],R=[v['R']for v in vec],D=[v['H']-v['R']for v in vec],H_avg=[v['H']/v['Hn']for v in vec],R_avg=[v['R']/v['Rn']for v in vec],loss=[math.log1p(math.exp(-.1*(v['H']-v['R']))) for v in vec])
 out['values']={k:dict(median=statistics.median(z),mean=statistics.mean(z),min=min(z),max=max(z))for k,z in numbers.items()}
 if detail:
  out['normalized']=ballot([classify(v['H']/v['Hn'],v['R']/v['Rn'])for v in vec])
  out['shape']=ballot([classify(v['old_H'],v['R'])for v in vec])
  out['shape'].update(changed=sum(classify(v['H'],v['R'])!=classify(v['old_H'],v['R'])for v in vec),max_H_difference=max(abs(v['H']-v['old_H'])for v in vec),median_H_difference=statistics.median(abs(v['H']-v['old_H'])for v in vec))
  out['drop_tail']={}
  for k in ['H','R']:
   y=a[k]['count'];maxdrop=min(29,y)
   out['drop_tail'][k]=ballot(sorted(card.values(),key=lambda x:x!=k)[maxdrop:])[k]|{'remove':maxdrop,'n':n-maxdrop}
 return out
def summaries(rows):
 clauses={'all':lambda v:True,'source_M0':lambda v:v['source']=='M0','source_M1':lambda v:v['source']=='Mi','no_overlap':lambda v:not v['early'],'clean':lambda v:not(v['early']or v['answer_cut']or v['prompt_cut']),'within100':lambda v:abs(v['H_length']-v['R_length'])<=100,'cap2500':lambda v:max(v['H_length'],v['R_length'])<=2500,'H_wins':lambda v:v['pair']=='H','R_wins':lambda v:v['pair']=='R','other':lambda v:v['pair']=='other','H_yes':lambda v:v['hm']=='YY','H_no':lambda v:v['hm']=='NN','R_yes':lambda v:v['rm']=='YY','R_no':lambda v:v['rm']=='NN','reverse_clear':lambda v:v['against_clear'],'reverse_valid_negative':lambda v:v['pair']=='R'and v['rm']=='YY','reverse_rejected_chosen':lambda v:v['pair']=='R'and v['hm']=='NN'}
 return {k:describe({i:v for i,v in rows.items()if f(v)},k=='all')for k,f in clauses.items()}
