"""Allocation and stopping positions. No quality input."""
from itertools import product
def grid():
 p={'h%dt%d'%(h,t):list(range(t))+list(range(7,7+h))for h in range(8)for t in range(8)}
 p.update({'s%03d'%i:[k for k in range(14)if bool(i&(1<<(k%7)))==(k<7)] for i in range(128)})
 assert len(p)==192 and len(set(map(tuple,p.values())))==190
 return p
def choose(deck,pos):
 return max((k for k in pos if deck[k]['s'] is not None),key=lambda k:deck[k]['s'],default=-1)
def stop(deck,checkpoints):
 for a in (0,7):
  for k in checkpoints:
   w=choose(deck,range(a+k))
   if w!=-1 and deck[w]['s']==5:return a+k
 return 14
def row(deck,p):
 one=stop(deck,range(1,8));block=stop(deck,[1,2,4,7])
 picks=[choose(deck,g)for g in p.values()]
 top=choose(deck,range(14))
 assert 1<=one<=block<=14 and choose(deck,range(one))==choose(deck,range(block))==top
 return dict(one=one,block=block,index=picks,top=top)
def tally(deck,pos):
 stats=[0]*8
 for j in pos:
  z=deck[j];b=4*int(j<7)
  for k,n in enumerate([1,z['w'],int(z['s']is not None),z['v']]):stats[b+k]+=n
 return stats
