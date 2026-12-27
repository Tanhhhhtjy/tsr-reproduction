"""Post hoc finite-pool accounting. Enumerate the exact original slots, not new synthetic outputs."""
from pathlib import Path
from collections import Counter,defaultdict
import sys,math,statistics,itertools,functools
from fractions import Fraction as F
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit_inputs import *
def win(s):return all(t in (1,2)for t in s)
def lose(s):return all(t in (-1,-2)for t in s)
def draw(t):
 if t['reason']!='eligible':return 0
 return (3 if t['votes']=='YY' else 2)if t['score']==5 else int(t['votes']=='YY')
def choose(s,k):
 # distribution of (any positive; number at 5; approved at 5; earliest 5 approved)
 tab=Counter()
 for a in itertools.combinations(s,k):
  five=tuple(x for x in a if x>=2)
  tab[(int(1 in a or 3 in a),len(five),five.count(3),int(bool(five) and five[0]==3))]+=1
 return tab
@functools.lru_cache(None)
def distribution(s):return [choose(s,k)for k in range(8)]
def curve(b,h,k):
 xs=[0,0,0,0,0,0];n=0;ds=distribution(b);dt=distribution(h)
 for i in sorted(set([k//2,k-k//2])):
  j=k-i
  for (pb,nb,yb,fb),a in ds[i].items():
   for (ph,nh,yh,fh),r in dt[j].items():
    y=yb+yh;q=nb+nh
    num=a*r;v=(max(pb,ph),int(y>0),fb if nb else fh,F(y,q) if q else 0,int(q>0),int(q>=2))
    n+=num
    for idx,x in enumerate(v):xs[idx]+=x*num
 assert n==math.comb(7,k//2)*math.comb(7,k-k//2)*(1+k%2)
 return tuple(F(x,n)for x in xs)
def encode(z):return {k:float(v) for k,v in z.items()}
def vector_stats(d):
 z={};c=Counter();N=0
 for r in d:
  N+=1;c.update({k:int(r[k])for k in ['slots','full','yes','yes5','all14','all14_5','possible_B','possible_H','shorter','R_read','Bwin','Hwin','AwinB','AwinR','double','R_YY','R_NN','B_NN','Bgood','needed_H','Hgood','had_Rloss','hr_reversed','hr_against_NN_H','valid_wins_R','old_was_a_win','R_never_approves','bad_wins','Hwin_R_but_NN','reversible','slight_BR','Bstrong','improves_H','could_have_won','no_5_H','no_5_B']})
 z.update(n=N,**c);return z
def main():
 s=load('supply','rows');pred=load('supply');r=load('opportunity','rows');j=load('disagreement','rows');m=load('history-read','rows');shift=load('pair-shift','rows')
 assert set(s)==set(r)==set(m)=={i for i,t in j.items()if t['panel']=='extension'}-set(load('supply','checks/withdrawn'))
 assert len(s)==140 and set(shift)=={i for i,t in r.items() if 'BR'in t['directions']}
 trends={};counts=defaultdict(lambda:[F(0)]*6);hist=Counter();plots=defaultdict(list);tally=Counter()
 for i,z in s.items():
  both=sorted(z['B'],key=lambda x:x['slot'])+sorted(z['H'],key=lambda x:x['slot'])
  assert [x['slot']for x in both]==list(range(7))*2
  legal=[t for t in both if t['reason']=='eligible'];tied=[t for t in legal if t['score']==5]
  assert [t['answer']for t in tied]==[t['answer']for t in m[i]['slots']]
  B=tied[0];H=next(t for t in z['H']if t in tied)
  assert H['answer']==m[i]['selectedH'] and B['answer']==m[i]['selectedB']
  V=r[i]['votes'];assert V['B']==B['votes']==j[i]['votes']['B'] and V['H']==H['votes']==j[i]['votes']['H']
  marks=[t['votes']for t in legal]
  yes=marks.count('YY');yes5=sum(t['votes']=='YY'for t in tied)
  b=tuple(map(draw,both[:7]));h=tuple(map(draw,both[7:]))
  approved=V['B']=='YY';ah=V['H']=='YY'
  split='chosen' if approved else 'missed' if yes5 else 'lower' if yes else 'unresolved' if set(marks)!={'NN'} else 'all_no'
  hist[split]+=1;ful=3 in b;fuh=3 in h
  u=r[i]['directions'];br=u.get('BR');hr=u.get('HR');ar=u.get('AR');ab=u.get('AB')
  assert (split=='missed')==(ab is not None)
  if ab is not None:
   c=r[i]['alternate'];a=z[c['source']][c['slot']]
   assert a['votes']=='YY' and a in tied and abs(c['delta'])==min(abs(t['L']-B['L']) for t in tied if t['votes']=='YY')
  a_wb=bool(ab and win(ab));a_wr=bool(ar and win(ar));bb=bool(br and win(br));hh=bool(hr and win(hr))
  if br:
   assert V['R']==shift[i]['rm'] and ('R' if lose(hr) else 'H' if hh else 'other')==shift[i]['pair']
  rec=dict(group=split,slots=len(legal),full=len(tied),yes=yes,yes5=yes5,all14=len(legal)==14,all14_5=len(tied)==14,possible_B=ful,possible_H=fuh,shorter=any(t['votes']=='YY'and t['L']<B['L']for t in tied),Bgood=approved,Hgood=ah,B_NN=V['B']=='NN',R_read=bool(br),Bwin=bb,Hwin=hh,R_YY=V.get('R')=='YY',R_NN=V.get('R')=='NN',AwinB=a_wb,AwinR=a_wr,double=a_wb and a_wr,needed_H=(not ful and fuh),had_Rloss=bool(br and lose(br)),hr_reversed=bool(hr and lose(hr)),hr_against_NN_H=bool(hr and lose(hr)and V['H']=='NN'),valid_wins_R=approved and bb,old_was_a_win=bb and a_wb and a_wr,R_never_approves=bool(br and V['R']=='NN' and not yes),bad_wins=bb and V['B']=='NN',Hwin_R_but_NN=hh and V['H']=='NN',reversible=a_wb and a_wr and not bb,slight_BR=br==[1,1],Bstrong=br==[2,2],improves_H=ah and not approved,could_have_won=bb and approved or hh and ah or a_wr,no_5_H=not fuh,no_5_B=not ful)
  trends[i]=rec
  for k in range(1,15):
   values=curve(b,h,k)
   for a,x in enumerate(values):counts[k][a]+=x
  hist['shorter_alt']+=split=='missed'and rec['shorter']
  tally['answers4']+=len(legal)-len(tied);tally['answers5']+=len(tied)
  tally['yes4']+=yes-yes5;tally['yes5']+=yes5
  if split=='all_no':tally['all_no_lt8']+=len(legal)<8
 names=['any','five','first','uniform','present','ties']
 result=[dict(k=k,**encode(dict(zip(names,val))))for k,val in sorted(counts.items())]
 ledger=pred['rollup']['summary']['primary']
 assert math.isclose(result[6]['any'],ledger['covered']['mix']) and result[13]['five']==83 and result[13]['first']==42 and math.isclose(result[-1]['uniform'],load('history-read')['groups']['all']['uniform'])
 # Exact product distribution under picking a single 5-score slot uniformly on each topic independently.
 pmf=[1.0]
 for row in trends.values():
  new=[0.]*(len(pmf)+1);p=row['yes5']/row['full']
  for j,x in enumerate(pmf):new[j]+=x*(1-p);new[j+1]+=x*p
  pmf=new
 assert math.isclose(sum(pmf),1.) and math.isclose(sum(i*x for i,x in enumerate(pmf)),result[-1]['uniform'])
 arms={a:vector_stats(t for t in trends.values() if t['group']==a)for a in ['chosen','missed','lower','unresolved','all_no']};arms['total']=vector_stats(trends.values())
 assert [r['n']for r in arms.values()]==[42,41,2,10,45,140]
 out=dict(posthoc=True,method='evenly split k of 14, both orientations equiprobable, uniform within generations without replacement. first picks earliest eligible 5 in B then H. no qualifying slot counts zero. any includes eligible score 4. finite inventory, no extrapolation',curve=result,buckets=arms,slots=tally,uniform_at_14=dict(expected=result[-1]['uniform'],sd=math.sqrt(sum(v['yes5']/v['full']*(1-v['yes5']/v['full'])for v in trends.values())),lower_tail_at_actual=sum(pmf[:43]),prob_exact=pmf[42],quant=[next(i for i in range(len(pmf)) if sum(pmf[:i+1])>=q)for q in (.025,.975)]))
 emit('checks/by-topic.json',trends);emit('checks/finite.json',out)
 print('buckets',dict(hist),tally);print('curves',[(z['k'],*(round(z[k],2)for k in names))for z in result]);print(out['uniform_at_14'])
if __name__=='__main__':main()
