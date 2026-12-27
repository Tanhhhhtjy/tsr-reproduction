"""Second, CPU-only calculation. No import of the scoring, primary metrics or generation code."""
from pathlib import Path
import sys, math, itertools, hashlib, statistics, struct,collections, os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from structure import reconstruct_A,reconstruct_B
import numpy as np
from tokenizers import Tokenizer
def eq(x,y,eps=1e-11):
 if isinstance(x,(int,float)):assert abs(x-y)<eps,(x,y)
 else:assert x==y,(x,y)
def read_seals():
 prot=protocol()
 ep=read('checks/controls-end.json')
 u=ep['runtime']
 assert u['protocol']==read('freeze.json')['sha256'] and u['train_steps']==u['completions']==u['api']==u['card_seconds']==0
 assert u['threads']==len(set(u['cores']))<=12
 assert u['nice']>=15 and not u['cuda_initialized']
 first=read('checks/format-only.json')
 assert ep['finished']==('AB'if first['allow_B']else 'A')
 result={};winner={};tested={};worst=0
 defn=read('inputs/definition.json')
 t=Tokenizer.from_file(str(M/'tokenizer.json'))
 # Work from literal token text, not from the order of ID lists in a result record.
 yes={k for k in sum(defn['codes'].values(),[]) if t.decode([k],skip_special_tokens=False).strip().casefold()=='yes'}
 no={k for k in sum(defn['codes'].values(),[]) if t.decode([k],skip_special_tokens=False).strip().casefold()=='no'}
 assert len(yes)==len(no)==6 and not(yes&no)
 def ratio(r):
  v=np.asarray(r,dtype='d');m=float(max(v.max(),-math.inf));arg=np.flatnonzero(v==m).tolist()
  z=math.fsum(np.exp(v-m))
  def mass(c):return math.fsum([math.exp(float(v[k])-m)for k in c])/z
  a,b=mass(yes),mass(no);label='Y' if arg[0]in yes else ('N' if arg[0]in no else None)
  return dict(Z=a+b,first=label,top=arg[0],top_tie=len(arg)!=1,L=math.log(a/b),valid=bool(a+b>=0.5 and len(arg)==1 and label)),a/b
 panel=read('checks/pairs.json')
 for s,h in ep['seals'].items():
  assert h==sha(R/f'checks/{s}-seal.json')
  pack=read(f'checks/{s}-seal.json');assert pack['protocol']==u['protocol']
  inp=read(f'inputs/{s}.json')
  assert pack['layout']==sha(R/f'inputs/{s}.json') and set(panel[s])==set(inp)
  assert pack['witness']==sha(R/f'checks/{s}-witness.json')
  ref=read(f'checks/{s}-witness.json')
  full=R/f'checks/{s}-direct.npy'
  assert sha(full)==ref['full']
  z=np.load(full,allow_pickle=False)
  compared=np.load(R/f'raw/{s}'/(ref['uid']+'.npy'),allow_pickle=False)
  assert np.array_equal(z.argmax(axis=1),compared.argmax(axis=1))
  eq(float(np.max(abs(z-compared))),ref['delta'])
  y=max(abs(ratio(a)[0]['L']-ratio(b)[0]['L'])for a,b in zip(z,compared))
  assert ref['ok'] and ref['delta']<=prot['witness_max_logit_diff'] and y<=prot['witness_max_L_diff'];eq(y,ref['delta_L'])
  rs={};mode={};vs={}
  processed=0;order=[]
  for k,v in pack['files'].items():
   assert sha(R/k)==v
   rb=read(k)
   assert rb['stage']==s and rb['layout']==pack['layout']
   assert read(rb['hostfile'])['protocol']==u['protocol']
   assert set(rb['rows'])==set(rb['uids'])
   order.extend(rb['uids'])
   processed+=rb['tokens']
   for uid,ch in rb['rows'].items():
    p=R/'raw'/s/(uid+'.npy')
    assert uid not in rs and sha(p)==ch
    row=np.load(p,allow_pickle=False)
    assert row.shape==(2,128256) and row.dtype==np.float32 and np.isfinite(row).all()
    (q,a),(r,b)=map(ratio,row);s0=math.log(a/b)/2;bias0=math.log(a*b)/2
    valid=q['valid'] and r['valid']
    pred='U' if not valid or a==b else ('P' if a>b else 'F')
    y0=panel[s][uid]
    for label,value in zip(['pass_q','fail_q'],(q,r)):
     for key,val in value.items():
      orig=y0[label][key]
      eq(val,orig)
      if key in ('Z','L'):worst=max(worst,abs(val-orig))
    eq(pred,y0['call']);eq(valid,y0['valid']);eq(bias0,y0['bias']);eq(s0,y0['s'])
    rs[uid]=(s0,pred,valid,q['L'],r['L'])
    mode[uid]=(q['first'],r['first'])
    vs[uid]=valid
  assert set(rs)==set(inp) and len(rs)==pack['uid_count']and pack['directions']==len(rs)*2
  assert sorted(inp,key=lambda i:(len(inp[i]['pre']),i))==order
  assert len(list((R/'raw'/s).glob('*.npy')))==len(inp)
  assert sum(len(a['pre'])+sum(map(len,a['tail']))for a in inp.values())==processed
  assert ref['uid']==order[0]
  result[s]=rs;winner[s]=mode
  tested[s]=dict(integrity=True,full_rows=2*len(rs),fp32_numbers=2*len(rs)*128256,physical=sum(2*len(a['pre'])+sum(map(len,a['tail']))for a in inp.values()),computed=processed,direct_positions=2,witness_tokens=2*sum([len(inp[order[0]]['pre']),16]),batches=len(pack['files']))
 assert first['A']==sum(d[2]for d in result['A'].values())
 return result,winner,tested,worst
def verify_a(rs):
 truth,fams=reconstruct_A()
 hist=old(C,'checks/instrument.json')
 oldscore={x['id']:x['q_yes']for x in hist['rows']};mapa=read('private/A.json')
 detail=read('checks/detail.json')['A']
 rows={(x['good'],x['bad']):x for x in detail['rows']}
 assert len(rows)==16
 cnt=collections.defaultdict(collections.Counter)
 for (group,_),u in fams.items():
  i,j=u[True],u[False];row=rows[i,j]
  g,b=rs[i],rs[j];v=g[2]and b[2]
  assert row['group']==group
  pair={'good_ok':g[1]=='P','bad_ok':b[1]=='F','ranked':v and g[0]>b[0],'reverse':v and g[0]<b[0],
       'both':(g[1],b[1])==('P','F'),'both_wrong':(g[1],b[1])==('F','P'),'pass_only':v and g[3]>b[3],'fail_only':v and g[4]<b[4]}
  eq(oldscore[mapa[i]]<oldscore[mapa[j]],row['oldrank'])
  eq(g[0]-b[0],row['gap'])
  for k,x in pair.items():
   eq(x,row[k]);cnt['all'][k]+=int(x);cnt[group][k]+=int(x)
 p=read('checks/gate.json')['panels']['A']
 assert p['totals']==cnt.pop('all') and p['by']==cnt
 total=sum(v[2]for v in rs.values())
 return dict(rows=total>=30,ranked=p['totals']['ranked']>=12,both=p['totals']['both']>=8,each=min(w['both']for w in cnt.values())>0)
def verify_b(rs):
 m=reconstruct_B()
 assert m==read('checks/structure.json')['B']
 g=read('checks/gate.json')['panels']['B']
 d=read('checks/detail.json')['B']
 br=read('checks/bridge.json')
 z=collections.defaultdict(list)
 for name,it in m.items():
  out=[rs[it['uids'][k]]for k in ['A','both','none','B']]
  x,y,u,v=out
  vals=[x[0],y[0],u[0],v[0]]
  rel=[x[0]-u[0],y[0]-v[0]];nui=[x[0]-y[0],u[0]-v[0]]
  code=''.join(o[1]for o in out);valid=all(o[2]for o in out)
  record,=[a for a in d['rows']if a['id']==name]
  pat=[code[0]+code[2],code[1]+code[3]]
  dtrue=int(code=='PPFF');up=sum(a[0]>b[0]and a[2]and b[2]for a,b in [(x,u),(y,v)])
  signature={'pattern':code,'good':code[:2].count('P'),'bad':code[2:].count('F'),'all_correct':dtrue,'nuisance':sum(q in ('PF','FP')for q in (code[:2],code[2:])),
    'relevant_flip':pat.count('PF'),'wrong_flip':pat.count('FP'),'both_up':up==2,'relevant_up':up,'separable':valid and all(a>b for a in vals[:2] for b in vals[2:]),
    'effect':sum(rel)/2,'unrelated':sum(map(abs,nui))/2,'interaction':sum([x[0],v[0],-y[0],-u[0]]),'positive_effect':sum(rel)>0,
    'stronger':valid and sum(rel)>sum(map(abs,nui)), 'first':it['relevant_first'],'contrast_both':code[0]=='P'and code[3]=='F','same':valid and len(set(code))==1,
    'menu_both':all(r['menu_right']for r in br['rows'][name].values()),'valid':valid}
  for k,v0 in signature.items():eq(v0,record[k])
  for v0,v1 in zip(vals,record['s']):eq(v0,v1)
  fam=name.split('-')[0]
  for lab in [fam,'rule'if fam in ('update','qualify')else'arithmetic','all']:
   z[lab].append(record)
   z[(''if lab=='all'else lab+'-')+('first'if it['relevant_first']else'second')].append(record)
 assert set(z)==set(d['by'])
 for lab,rows in z.items():
  p=d['by'][lab]
  for k in ['all_correct','separable','both_up','relevant_up','relevant_flip','stronger','positive_effect','contrast_both','menu_both','wrong_flip','nuisance','same','good','bad']:
   eq(sum(x[k]for x in rows),p[k])
  # A different exhaustive bound: any separating threshold can be moved to the highest bad score among its covered rows.
  starts=[x['max_bad']for x in rows]
  eq(max(sum(x['valid']and x['max_bad']<=h<x['min_good']for x in rows)for h in starts),p['offset_upper'])
  for k,v0 in p['effect_means'].items():eq(sum(x[k]for x in rows)/len(rows),v0)
  for k,v0 in p['effect_medians'].items():eq(statistics.median(x[k]for x in rows),v0)
  if lab in ('arithmetic','rule','all','qualify','update','add','remain'):
   tab=g['totals']if lab=='all'else(g['domains']if lab in ('arithmetic','rule')else g['by'])[lab]
   for k in tab:
    if k=='n':eq(len(rows),tab[k])
    elif k in ('effect','unrelated'):eq(tab[k],p['effect_means'][k])
    else:eq(sum(x[k]for x in rows),tab[k])
 return dict(rows=sum(v[2]for v in rs.values())>=244,rule=sum(v['all_correct']for v in z['rule'])>=22,arithmetic=sum(v['all_correct']for v in z['arithmetic'])>=22)
def run():
 data,top,resources,worst=read_seals()
 spec=read('checks/gate.json')
 gates=dict(A=verify_a(data['A']))
 assert gates['A']['rows']==('B'in data)
 if 'B'in data:gates['B']=verify_b(data['B'])
 assert all(v==spec['panels'][k]['requirements']and all(v.values())==spec['panels'][k]['passed'] for k,v in gates.items())
 for s,r in data.items():
  info=spec['panels'][s]['format']
  eq(len(r),info['n']);eq(sum(x[2]for x in r.values()),info['valid'])
  for c in 'PFU':eq(sum(x[1]==c for x in r.values()),info[c])
  eq(sum(v==('Y','Y')for v in top[s].values()),info['both_top_yes'])
  eq(sum(v==('N','N')for v in top[s].values()),info['both_top_no'])
  eq(sum(r[k][2] and v[0]!=v[1]for k,v in top[s].items()),info['opposite_top'])
  if s=='A':truth={k:x[1]for k,x in read('checks/structure.json')['A'].items()}
  else:truth={v:k in ('both','A')for r0 in read('checks/structure.json')['B'].values()for k,v in r0['uids'].items()}
  h=read('checks/health.json')[s]
  for label in ['all','correct','incorrect']:
   ids=[k for k in truth if label=='all'or truth[k]==(label=='correct')]
   eq(sum(r[k][1]==('P'if truth[k]else 'F')for k in ids),h[label]['correct'])
   for idx,direction in enumerate(['pass_q','fail_q']):
    raw=h[label]['raw'][direction]
    eq(sum(top[s][k][idx]=='Y'for k in ids),raw['yes'])
    eq(sum((1 if truth[k]else -1)*(1-2*idx)*r[k][3+idx]>0 and r[k][2]for k in ids),raw['log_correct']) if info['valid']==len(r)else None
 allow=all(all(v.values())for v in gates.values())
 assert allow==spec['allow_C']
 expect='C_ELIGIBLE' if allow else ('STOP_FORMAT_A' if not gates['A']['rows']else 'STOP_FORMAT_B' if not gates['B']['rows']else 'STOP_CONTROL_CONTENT')
 eq(expect,spec['route'])
 if not allow:
  assert all(not (R/p).exists()for p in ['inputs/C.json','private/C.json','raw/C','checks/C-seal.json'])
 report=dict(ok=True,readout='math.fsum FP64 normalized odds ratio',max_abs_discrepancy_log_odds_or_Z=worst,counts=resources,gates=gates,expected_route=expect,source=sha(Path(__file__)),gate_digest=sha(R/'checks/gate.json'),protocol=sha(R/'protocol.json'),files_verified=sorted(pins.keys()))
 print(save('checks/independent.json',report),resources,expect,'maximum discrepancy',worst)
if __name__=='__main__':run()
