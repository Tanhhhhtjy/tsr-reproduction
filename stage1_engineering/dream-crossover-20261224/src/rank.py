from base import *
def judge(a,b,c,d):
 # columns are single responses, rows are worlds (only A correct; only B correct).
 valid=a['valid'] and b['valid'],c['valid'] and d['valid']
 g=a['s']-b['s'];h=c['s']-d['s']
 out='unreadable' if not all(valid)else 'tie' if g*h==0 else 'correct'if g>0 and h<0 else 'reversed'if g<0 and h>0 else 'A'if g>0 else 'B'
 return dict(first=g,second=h,bias=(g+h)/2,signal=(g-h)/2,common=((a['s']-c['s'])+(b['s']-d['s']))/2,role=out,
  good_a=int(valid[0]and g>0),good_b=int(valid[1]and h<0),readable=sum(valid),up=int(all(valid)and g>h),joint=int(out=='correct'),
  down=int(all(valid)and g<h),zero=int(all(valid)and g==h),both_move=int(all(valid)and a['s']>c['s']and b['s']<d['s']),
  a_move=int(a['valid']and c['valid']and a['s']>c['s']),b_move=int(b['valid']and d['valid']and b['s']<d['s']))
def gates(math,rule):
 inst=math['readable']>=61 and rule['readable']>=61 and math['readable']+rule['readable']>=122
 return dict(readable=inst,math=math['joint']>=22,rule=rule['joint']>=22,
   route='STOP_RELATIVE_FORMAT'if not inst else 'STOP_RELATIVE_CONTENT'if min(math['joint'],rule['joint'])<22 else 'REVIEW_ONLY')
def test():
 import itertools
 n=0
 for a,b,c,d in itertools.product(range(-2,3),repeat=4):
  o=judge(*[{'s':x,'valid':True}for x in (a,b,c,d)])
  assert o['joint']==(a>b and d>c)==(o['signal']>abs(o['bias']))
  assert o['up']==(a+d>b+c)
  assert o['good_a']+o['good_b']==(a>b)+(d>c)
  n+=1
 for m,r in itertools.product(range(60,65),repeat=2):
  for g,h in itertools.product(range(21,24),repeat=2):
   z=gates(dict(readable=m,joint=g),dict(readable=r,joint=h))
   assert (z['route']=='REVIEW_ONLY')==(min(m,r)>60 and min(g,h)>21)
   n+=1
 return n
