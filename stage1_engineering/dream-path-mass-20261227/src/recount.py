"""Check without importing the path or panel code. Collapse prefixes in a weighted trie."""
from pathlib import Path
import sys,json,math,hashlib
from decimal import Decimal as D,getcontext,localcontext
from collections import defaultdict,Counter
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import sha,dct,write,record,R,files,past,pins
import numpy as np
getcontext().prec=52
def md5free(x):return hashlib.sha256(x).hexdigest()
def run():
 U=dct(R/'checks/paths.json');summary=dct(R/'summary.json')
 assert sha(R/'summary.json')=='8fcc32da83b84cb836ed94274fc1d0a1c7295cb5ba0b7de9f87eeb9065760e09'
 assert summary['rows']==sha(R/'checks/paths.json')
 T=past('shift','inputs/layouts');J=past('shift','inputs/mapping')
 source=past('base','raw/scratch');future=past('base','raw/scratchF')
 identity={e['id']:e['prompt_ids']for e in source['rows'] if e['id']in T}
 assert identity=={e['id']:e['prompt_ids']for e in future['rows']if e['id']in T}
 assert set(U)==T.keys()==J.keys()==identity.keys()
 rev=past('roles','checks/recovered')
 total=Counter();hist=Counter();worst=Counter();certs=[]
 roots=past('shift','checks/read-seal')
 for i in sorted(T):
  spec=T[i];klass=U[i];v=J[i];found=[next(h['suffix'] for h in spec['candidates']if h['answer']==v[b]) for b in ['H','R']]
  assert all(w[-3:]==[128001,198,128001]for w in found)
  seq=[w[5:w.index(128001)+1]for w in found];split=next(j for j,(a,b)in enumerate(zip(*seq))if a!=b)
  assert split==klass['shared']
  crop=identity[i]!=spec['prefix']+found[0][:5]
  main=not crop and max(map(len,seq))<=1024
  assert main==(klass['scope']=='primary')
  assert klass['vote']==('H'if 'H>R'in rev[i]['wins']else 'R'if 'R>H'in rev[i]['wins']else 'split')
  # Each node has one number, the absolute probability of the known prefix.
  # The remaining mass after subtracting immediate children is its unique escape bin.
  nodes=[{}];depth=[0];chain=[]
  for w in seq:
   path=[0]
   for j,token in enumerate(w):
    cursor=nodes[path[-1]]
    if token not in cursor:
     cursor[token]=len(nodes);nodes.append({});depth.append(j+1)
    path.append(cursor[token])
   chain.append(path)
  assert sum(len(v)==2 for v in nodes)==1
  laws=[];alt=[];by=[]
  for who in ['M1','Mf1']:
   d,m=files('shift');key='raw/'+who+'/'+i+'.npz';assert roots[who]==m['raw/'+who+'.json']
   with np.load(record(d/key,m[key]),allow_pickle=False)as data:
    values=data['log'].astype(np.float64)
    full=(data['witness'].astype(np.uint32)<<16).view('f').astype(float)
   assert values.shape==(sum(map(len,found)),4)
   total['archive']+=len(values)
   start=0;mass=[D(1)]+[None]*(len(nodes)-1)
   mass_alt=[1.]+[None]*(len(nodes)-1)
   for j,l in enumerate(chain):
    data=values[start:start+len(found[j])]
    center=len(data)//2;logit=full[j][found[j][center]]
    den=full[j].max()+math.log(math.fsum(np.exp(full[j]-full[j].max())))
    assert data[center,0]==logit and data[center,3]==full[j].max()
    worst['witness']=max(worst['witness'],abs(data[center,2]-(logit-den)));total['witness_rows']+=1
    start+=len(data)
    for parent,child,(target,partition,ell,peak)in zip(l,l[1:],data[5:-2]):
     assert ell<=0 and target<=peak
     worst['difference']=max(worst['difference'],abs(ell-(target-partition)))
     val=mass[parent]*D(float(ell)).exp()
     assert not mass[child]or mass[child]==val
     mass[child]=val;mass_alt[child]=mass_alt[parent]*math.exp(target-partition)
     total['effective']+=1
   assert start==len(values)and all(x is not None for x in mass)
   laws.append(mass);alt.append(mass_alt)
   by.append([mass[c[split+1]]for c in chain])
  A,B,C,E=[m[c[-1]]for m in laws for c in chain]
  # Nearest law at fixed ratio keeps total pair mass unchanged.
  # A tiny mass moved off a much likelier observation is lost by subtraction at 52 digits.
  # Preserve both deltas and check them against a direct expression before taking logs.
  with localcontext() as prec:
   prec.prec=1600
   a2=(A+B)*C/(C+E);b2=(A+B)*E/(C+E)
   tv=abs(a2-A)+abs(b2-B)
   movement=abs(C*B-A*E)/(C+E)
   assert abs(tv/2/movement-1)<D('1e-35')
  assert abs((a2+b2)/(A+B)-1)<D('1e-49') and abs((a2/b2)/(C/E)-1)<D('1e-49')
  closest=(tv/2).log10();full=((abs(A-C)+abs(B-E)+abs((A+B)-(C+E)))/2).log10()
  for k,obs in [('log10_odds_min',closest),('log10_full_min',full)]:
   worst[k]=max(worst[k],abs(klass[k]-float(obs)))
  assert abs(klass['change']-float((C*B/(E*A)).ln()))<1e-9
  assert abs(klass['loss']-float((D(1)+(E*A/(B*C))**D('0.1')).ln()))<1e-10
  for label,n in [('one',1),('split',split+1),('eight',8),('thirtytwo',32),('all',max(depth))]:
   def calc(trees):
    result=0
    nm=0
    for j,children in enumerate(nodes):
     if depth[j]>n:continue
     left,right=(x[j]-(sum(x[w]for w in children.values())if depth[j]<n else 0)for x in trees)
     if trees is laws:assert min(left,right)>=-D('1e-49')
     else:worst['alt_negative']=max(worst['alt_negative'],-left,-right)
     result+=abs(left-right);nm+=1
    return float(result/2),nm
   measure,sz=calc(laws);altvalue,_=calc(alt)
   if label=='all':assert sz==klass['classes']
   worst['trie']=max(worst['trie'],abs(klass['observed'][label]-measure))
   worst['recompute_using_logit_minus_lse']=max(worst['recompute_using_logit_minus_lse'],abs(altvalue-measure))
  h,r=by[0];g,w=by[1]
  assert (g>h)==klass['h_up']and (w<r)==klass['r_down']
  assert abs(klass['fork_change']-float((g*r/(h*w)).ln()))<1e-11
  assert max(abs(klass[c+'7'][j]-float(1-(1-x)**7))for c,p in [('h',(h,g)),('r',(r,w))]for j,x in enumerate(p))<1e-12
  if main:
   hist.update(dict(n=1,up=C*B>E*A,first_up=klass['fork_change']>0,H_opening_up=g>h,R_opening_down=w<r,
    full_up_H_opening_down=(C*B>E*A and g<h),first_up_H_opening_down=(klass['fork_change']>0 and g<h),odds_tiny=closest<=-3,both_tiny=full<=-3,
    tv_large=measure>.01,both_tiny_tv_large=measure>.01 and full<=-3))
   certs.append((measure,klass['observed']['one'],klass['observed']['eight'],float(full)))
 main=summary['samples']['primary']['all']
 assert main['n']==len(certs)==hist.pop('n')
 assert all(main['directions'][k]==num for k,num in hist.items())
 for k,j in [('all',0),('one',1),('eight',2)]:
  assert abs(main['observed'][k]['mean']-sum(x[j]for x in certs)/len(certs))<1e-13
 assert abs(main['stat']['log10_full_min']['med']-sorted(c[-1]for c in certs)[61])<1e-10
 assert worst['witness']<.00005 and worst['difference']<.00005 and worst['trie']<1e-12
 assert worst['log10_full_min']<1e-8 and worst['log10_odds_min']<1e-8
 y=dict(verified=True,cases=len(T),counts=total,worst=worst,primary=hist,
  evidence=pins,code=sha(Path(__file__)),summary=sha(R/'summary.json'),precision=getcontext().prec,transfer_precision=1600)
 print(write('checks/independent.json',y));print(total,worst,hist)
if __name__=='__main__':run()
