import math,collections
def audit(xs):
 n=len(xs);cnt=collections.Counter(xs);p=cnt[1];m=cnt[-1];k=p+m
 if n==0:return None,None
 exact=sum(math.comb(k,r) for r in range(k+1) if abs(2*r-k)>=abs(sum(xs)))/2**k
 mass=collections.Counter()
 for a in range(n+1):
  for b in range(n+1-a):
   mass[a-b]+=math.comb(n,a)*math.comb(n-a,b)*(p**a)*(m**b)*((n-k)**(n-a-b))
 assert sum(mass.values())==n**n
 bounds=[next(z/n*100 for z in sorted(mass) if sum(v for q,v in mass.items() if q<=z)*1000>=n**n*j) for j in (25,975)]
 return exact,bounds
