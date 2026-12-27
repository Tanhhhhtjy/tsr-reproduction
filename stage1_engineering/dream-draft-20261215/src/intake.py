import os,sys,collections,concurrent.futures
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
os.umask(0o077)
T=E/'future-tie-audit-20261215';O=T/'options';L=E/'future-below-max-20261215';H=E/'past-matched-20261215';G=E/'dream-signed-20261215'
LEX=E/'judge-self-loop-20261214/run/bin/lex.py'
sys.path.insert(0,str(LEX.parent));sys.path.insert(0,str(F/'src'))
from lex import lexical
from score_validation import annotate_record
def assets():
 m=M/'Mf1'; prior=read(G/'checks/assets.json')['files']; want=read(m/'.done.json')['files']
 files={k:v for k,v in prior.items() if (P/k).parent==m}
 assert len(files)==10
 def check(k):
  p=P/k;sha=hfile(p);assert sha==files[k][0]==want[p.name]
  return (k,[sha,p.stat().st_size,p.stat().st_mtime_ns])
 with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:verified=dict(ex.map(check,files))
 write(R/'checks/assets.json',dict(files=verified,model='Mf1'))
 print('Mf1 files OK',len(verified))
def select():
 for w,fp in [(T,'5ae00426a84e6e9f394f40f67cdc5401e00c40e5c24c844fed368cfb0deb0f89'),(L,'f159bfe3d198b173a3d5da143a0821f798025c221da840fe3e093be43e1c584e')]:
  assert hfile(w/'SHA256SUMS')==fp
  for s in (w/'SHA256SUMS').read_text().splitlines():
   sig,name=s.split('  ',1);assert hfile(w/name)==sig
 a=read(T/'protocol.json');meta=read(T/'checks/rows.json')
 assert all(hfile(f)==a['bindings'][str(f.relative_to(P))] for f in (LEX,F/'src/score_validation.py'))
 prior=read(T/'rows.json');others=read(O/'rows.json');low=read(L/'rows.json')
 forbidden=set(read(H/'checks/screen.json')['prior_risk_hashes'])
 earlier=read(H/'private/texts.json')
 for i in read(H/'results.json')['risk']:forbidden.update(map(digest,earlier[str(i)].values()))
 for v in read(H/'standalone/checks/restricted-hashes.json').values():forbidden.update([v['original'],v['question'],*v['candidate_hashes']])
 forbidden.update(read(G/'checks/restricted.json')['case_ids'])
 for r in read(O/'checks/restricted.json').values():forbidden.update(r['options'])
 assert not read(L/'checks/restricted.json')
 block=set(a['precluded'])|set(read(T/'checks/restricted.json'))|set(read(O/'checks/restricted.json'))
 for i in block:forbidden.update(meta[i][k] for k in ('D1','D2','negative','q'))
 keep=sorted((i for i,x in prior.items() if not x['risk'] and x['pair'] in ['YY','NY','YN','NN'] and i not in block),key=int)
 assert len(keep)==59 and len(block)==6
 hard={i for i,z in low.items() if z['status'] in ('no_other','all_failed')}
 data={i:dict(previous=prior[i]['pair'],hard=i in hard,all14=i in hard and sum(2+len(others[i]['marks'])+low[i]['n'] for _ in (1,))==14) for i in keep}
 for role,sub,code in [('B','future','D2'),('C','chosen','D1')]:
  f=B/f'run/data/iter1/1_{sub}_judgement.json';assert hfile(f)==a['bindings'][str(f.relative_to(P))]
  contents=read(f)
  for i in keep:
   r=annotate_record(contents[int(i)]);q=r['prompt'];z=meta[i]
   assert digest(q)==z['q'] and data[i].setdefault('q',q)==q
   slot=next(j for j,(s,t) in enumerate(zip(r['scores'],r['responses'])) if s==5 and digest(t)==z[code])
   body=r['responses'][slot];assert len(body)<=2500 and body.strip()
   data[i][role]=body;data[i][role+'_slot']=slot
  del contents
 assert sum(x['all14'] for x in data.values())==9
 screens={}
 for i,r in data.items():
  assert r['B'].strip()!=r['C'].strip()
  assert all(r[k] not in ('',None) and digest(r[k]) not in forbidden and '<|' not in r[k] and '<<<' not in r[k] and '>>>' not in r[k] for k in 'qBC'),i
  screens[i]={k:lexical(r['q'],r[k] if k!='q' else None) for k in 'qBC'}
  assert not any(z['denied'] or z['historical'] for z in screens[i].values())
 write(R/'private/frame.json',data);write(R/'checks/screen.json',screens)
 write(R/'private/veto-hashes.json',sorted(forbidden))
 print('intake',len(keep),'hard',len(hard),'prior-veto',len(block),'flagged',sum(any(any(v.values()) for v in z.values()) for z in screens.values()))
if __name__=='__main__':
 if sys.argv[1]=='assets':assets()
 else:select()
