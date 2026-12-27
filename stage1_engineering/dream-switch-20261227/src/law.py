"""Analytic two-slot and complete finite-pool probabilities. All inputs are conditional values."""
import math,itertools
import numpy as np
def soft(values):
 z=np.array(values,dtype=np.float64)
 v=np.exp(z-np.max(z));return v/v.sum()
def at_least(p,r=7):
 assert 0<=p<=1+1e-12 and r>=1
 return 1. if p>=1 else -math.expm1(r*math.log1p(-p))
def components(a,b,c,d):
 return (b-a)*(c+d)*.5,(d-c)*(a+b)*.5
def kernel(probs,order,r):
 # If the leading j−1 options were absent, pick j when sampled at least once.
 assert set(order)==set(range(len(probs))) and abs(sum(probs)-1)<1e-10
 w=[0.]*len(probs)
 for i,k in enumerate(order):
  tail=math.fsum(probs[j]for j in order[i+1:])
  # Compute (p_k+tail)^r-tail^r, without subtracting tiny differences.
  w[k]=probs[k]*sum((probs[k]+tail)**p * tail**(r-1-p) for p in range(r))
 assert min(w)>=0 and abs(sum(w)-1)<1e-10
 return w
def policy(x,y,logscore,labels,r):
 # order of four answers: correct, only 2nd swapped, only 1st swapped, both swapped
 assert len(x)==len(y)==len(logscore)==len(labels)==4
 hi=sorted(range(4),key=lambda i:(-logscore[i],labels[i]))
 lo=sorted(range(4),key=lambda i:(logscore[i],labels[i]))
 c=kernel(x,hi,r);d=kernel(y,lo,r)
 d1=d[1]+d[2]
 gap=sum(c[i]*d[j] for i,j in itertools.product(range(4),repeat=2)if logscore[i]>logscore[j])
 reverse=d[0]*sum(c[i] for i in range(1,4) if logscore[i]>logscore[0])
 return dict(correct_available=at_least(x[0],r),wrong1_available=at_least(y[1]+y[2],r),
        both_available=at_least(x[0],r)*at_least(y[1]+y[2],r),
        correct_chosen=c[0],wrong1_chosen=d1,correct_rejected=d[0],wrong2_chosen=d[3],
        any_strict=gap,opposite=reverse,
        correct_wrong1=c[0]*sum(d[j]for j in (1,2)if logscore[0]>logscore[j]),
        correct_wrong2=c[0]*d[3]*int(logscore[0]>logscore[3]),tie_any=int(len(set(logscore))<4))
