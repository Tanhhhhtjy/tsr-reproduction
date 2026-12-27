"""Merge AFTER both blind panels are returned. No model dependencies."""
from pathlib import Path
import sys,collections,math,itertools,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def paired(n,g,l):
 assert 0<=g+l<=n and min(g,l)>=0
 hist=[1]
 for _ in range(n):
  temp=[0]*(len(hist)+2)
  for j,m in enumerate(hist):
   temp[j]+=l*m;temp[j+1]+=(n-g-l)*m;temp[j+2]+=g*m
  hist=temp
 assert sum(hist)==n**n
 def pct(u):return (next(i for i,v in enumerate(itertools.accumulate(hist)) if 40*v>=n**n*u)-n)/n
 p=min(1,2*sum(math.comb(g+l,t) for t in range(min(g,l)+1))/2**(g+l))
 return dict(n=n,gain=g,loss=l,net=g-l,pp=100*(g-l)/n if n else None,bootstrap95_pp=[100*pct(x) for x in [1,39]] if n else None,exact_p=p if n else None)
