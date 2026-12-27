"""Post-lock scoring helpers. No model, external API or benchmark answers loaded here."""
import math,random
from collections import defaultdict
def margin(a_ab,b_ab,a_ba,b_ba):
 values=[a_ab,b_ab,a_ba,b_ba]
 if not all(math.isfinite(v) for v in values):raise ValueError('nonfinite verdict')
 return ((a_ab-b_ab)-(a_ba-b_ba))/2
def metrics(records):
 if not records:raise ValueError('no prompts')
 correct=[];consistent=0;groups=defaultdict(list)
 for r in records:
  d=margin(*r['logits']);pred=(1 if d>0 else 2 if d<0 else 0);ok=int(pred==r['winner']);correct.append(ok);groups[r['winner']].append(ok)
  a,b,c,e=r['logits']; consistent+=int((a>b and c<e) or (a<b and c>e))
 return dict(n=len(records),accuracy=sum(correct)/len(correct),both_orders_agree=consistent/len(correct),balanced_accuracy=(sum(sum(s)/len(s) for s in groups.values())/2 if len(groups)==2 else None))
def boot_paired(left,right,seed=20261123):
 if not left or len(left)!=len(right):raise ValueError('aligned prompt-level results required')
 rng=random.Random(seed);diff=[b-a for a,b in zip(left,right)];n=len(diff)
 means=sorted(sum(rng.choices(diff,k=n))/n for _ in range(1000))
 return dict(point=sum(diff)/n,lo=means[24],hi=means[974])
