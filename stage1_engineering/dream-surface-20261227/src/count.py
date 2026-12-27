from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from ledger import *
import numpy as np
from scipy.special import logsumexp
from tokenizers import Tokenizer
def prop(v):
 if '\ufffd' in v:return 'broken'
 if not v.strip():return 'space'
 if not any(c.isalpha()or c.isdigit()for c in v):return 'symbol'
 if any(c.isdigit()for c in v):return 'number'
 if any(c.isupper()for c in v):return 'cap'
 return 'letter'
REG=['header','broken','space','symbol','number','cap','letter','stop','nl','end']
def account(z):
 return dict(n=len(z),delta=math.fsum(z),mag=math.fsum(map(abs,z)))
def main():
 raw=past('shift','inputs/layouts');qp=past('paths','checks/paths');dl=past('labels','checks/rows')
 orig=past('shift','checks/token-bounds');win=past('choice','checks/rows')
 assert set(raw)==set(qp)==set(dl)==set(orig)==set(win)and len(win)==139
 tok=Tokenizer.from_file(str(record(E/'judge-stage1-20261119/rebuild/run/models/M1/tokenizer.json',token_hash)))
 words=tok.decode_batch([[i]for i in range(128256)],skip_special_tokens=False)
 assert len(words)==128256
 groups=defaultdict(list)
 for i,w in enumerate(words):
  if '\ufffd' not in w:groups[w.lower()].append(i)
 styles=list(map(prop,words))
 rows={}
 frames={m:{r['id']:r for r in past('shift','raw/'+m)['rows']}for m in ['M1','Mf1']}
 for k,r in raw.items():
  packed=[v['suffix'] for v in r['candidates']]
  n,q=map(len,packed)
  assert all(s[:5]==[27,91,78191,91,397] and s[-3:]==[128001,198,128001]for s in packed)
  log=[];center=[[],[]]
  for m,F0 in frames.items():
   fd='raw/'+m+'/'+k+'.npz';d,hashes=files('shift')
   assert hashes[fd]==F0[k]['archive'] and len(packed)==len(F0[k]['answers'])
   with np.load(record(d/fd,hashes[fd]),allow_pickle=False)as a:
    at=a['log'].astype(float)
    witness=(a['witness'].astype('u4')<<16).view('f4').astype(float)
   assert at.shape==(n+q,4)and witness.shape==(2,128256)
   log.append(at[:,2])
   for j,(s,mat)in enumerate(zip(packed,np.split(at,[n]))):
    assert F0[k]['answers'][j]['answer']==r['candidates'][j]['answer']
    pos=len(s)//2; idx=s[pos]; w=words[idx]
    ids=groups[w.lower()] if '\ufffd'not in w else [idx]
    assert idx in ids
    x=witness[j];y=logsumexp(x);o=logsumexp(x[ids])
    assert abs((x[idx]-y)-mat[pos,2])<.00005 and x[idx]==mat[pos,0]
    center[j].append([float(x[idx]-y),float(o-y),float(x[idx]-o)])
  parts={};mid={};seq=[];shared={}
  for j,(name,s,vals) in enumerate(zip(('H','R'),packed,np.split(log[1]-log[0],[n]))):
   other=set(packed[1-j][5:-3])
   types=['header']*5+[styles[i]for i in s[5:-3]]+['stop','nl','end']
   assert len(vals)==len(types)
   parts[name]={t:account([float(y)for lab,y in zip(types,vals)if lab==t])for t in REG}
   a=1-2*j
   for i in range(5,len(s)-3):seq.append((float(vals[i])*a,types[i],s[i] in other))
   pos=len(s)//2;arr=center[j]
   z=words[s[pos]]
   dz=[arr[1][p]-arr[0][p]for p in range(3)]
   assert abs(dz[0]-dz[1]-dz[2])<1e-11
   mid[name]=dict(region=types[pos],alternatives=len(groups[z.lower()])-1 if '\ufffd'not in z else 0,
        pos=pos,term=dz[0],lower=dz[1],within=dz[2],change=a*dz[0])
  def diff(l):return sum(parts['H'][t]['delta']-parts['R'][t]['delta']for t in l)
  assert diff(['header'])==0
  vals=sorted([d for d,lab,match in seq],key=abs,reverse=True)
  assert abs(math.fsum(vals)-orig[k]['body'])<1e-8
  assert abs(diff(REG)-orig[k]['total'])<1e-8
  t=dl[k]['v'];y=t['sign']
  assert y==dict(H=1,R=-1)[win[k]['win']['HR']] if y!=0 else win[k]['win']['HR']=='?'
  assert abs(diff(REG)*.1-t['full'])<1e-8
  cost=dict(full=diff(REG),live=diff(REG[:-2]),body=diff(REG[1:-3]),retain=diff(['letter','number']),letters=diff(['letter']),
   minus1=math.fsum(vals[1:]),minus5=math.fsum(vals[5:]),both=math.fsum(z for z,lab,x in seq if x),unique=math.fsum(z for z,lab,x in seq if not x))
  mag=dict(total=math.fsum(map(abs,vals)),max1=abs(vals[0]),max5=math.fsum(map(abs,vals[:5])))
  assert abs(cost['both']+cost['unique']-cost['body'])<1e-8
  rows[k]=dict(origin=win[k]['origin'],scope=qp[k]['scope'],sign=y,detail=parts,mid=mid,compare=cost,mag=mag)
 def stats(aa):
  n=len(aa)
  mean=lambda seq:math.fsum(seq)/n
  groups={}
  for tag in REG:
   dig={nm:{v:math.fsum(u['detail'][nm][tag][v]for u in aa) for v in ('n','mag','delta')}for nm in 'HR'}
   groups[tag]=dict(H=dig['H'],R=dig['R'],contributes=(dig['H']['delta']-dig['R']['delta'])/n)
  cases={}
  for j in aa[0]['compare']:
   v=[q['compare'][j]for q in aa]
   cases[j]=dict(mean=mean(v),median=float(np.median(v)),positive=sum(x>0 for x in v),zero=sum(x==0 for x in v),
    agree=sum(t['sign']*x>0 for t,x in zip(aa,v)),disagree=sum(t['sign']*x<0 for t,x in zip(aa,v)))
  mag={k:math.fsum(y['mag'][k]for y in aa)for k in aa[0]['mag']}
  mid={}
  for k in ('H','R','all'):
   vv=[(a,x['mid'][a])for x in aa for a in ('H','R')if k=='all'or k==a]
   for fil in ('all','has_alt','body'):
    b=[(a,w)for a,w in vv if fil=='all'or fil=='has_alt'and w['alternatives']or fil=='body'and w['region']in REG[1:-3]]
    mid[k+'_'+fil]=dict(n=len(b),count=Counter(r['region']for a,r in b),
      opposite=sum(r['term']*r['lower']<0 for a,r in b), zero=sum(r['term']==0 or r['lower']==0 for a,r in b),
      by={l:dict(net=math.fsum(r[l]*(1 if a=='H'else -1)for a,r in b),abs=math.fsum(abs(r[l])for a,r in b))for l in ('term','lower','within')})
  return dict(n=n,signs=Counter(v['sign']for v in aa),breakdown=groups,accounting=cases,middle=mid,mag=mag)
 selectors={'all':lambda r:True,'matched':lambda r:r['scope']=='primary','orig_h':lambda r:r['sign']==1,'orig_r':lambda r:r['sign']==-1,
   'unknown':lambda r:not r['sign'],'past':lambda r:r['origin']=='M0','current':lambda r:r['origin']=='M1'}
 result={name:stats([x for x in rows.values()if chk(x)])for name,chk in selectors.items()}
 assert result['matched']['n']==123 and result['orig_r']['n']==34
 key=write('checks/rows.json',dict(keys=rows,program=sha(Path(__file__)),inputs=pins))
 print(write('summary.json',dict(script=sha(Path(__file__)),rows=key,plan=plan,by=result)),key)
if __name__=='__main__':main()
