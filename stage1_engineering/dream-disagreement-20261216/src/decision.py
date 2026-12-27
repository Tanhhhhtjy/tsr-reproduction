"""Choose without any quality ballot. Preserve both attempts, abstentions and position failures."""
import os,re,sys,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from design import *
from review import assign
def unlabel(i,rivals,one,two):
 result={}
 for k in rivals:
  result[k]={}
  for a in ['D','P']:
   set_arm=one if a=='D' or not two else two
   head,tail=set_arm['B'+k],set_arm[k+'B']
   x,y=(parse(z['text'],z['finish']) for z in (head,tail))
   z=resolve(x,y,k)
   result[k][a]=dict(**z,codes=[x,y],fallback=a=='P' and not two,reference=[head['output_hash'],tail['output_hash']])
 return result
def rows(a):
 ref=read(R/'checks'/(a+'-recomputed.json'))
 assert ref['physical_layout'] and hfile(receipt(a))==ref['sha']
 return read(receipt(a))['rows']
def main():
 cfg=protocol();items=read(R/'private/initial.json');selection=read(R/'checks/scratch-safe.json')['allow']
 controls=example();doc={};aud={};proof={i:{} for i in selection};codes={}
 nonpublic=set(read(R/'private/deny.json'))
 for name,a in [('M1','verify'),('Mf1','verifyF')]:
  by=collections.defaultdict(lambda:dict(D={},P={}))
  tests={}
  for z in rows(a):
   i,k=z['id'],z['slot'];by[i][k[0]][k[1:]]=z
   if i in controls:continue
   x=scan('',z['text']);aud[a+'|'+i+'|'+k]=x
   assert z['output_hash'] not in nonpublic and not x['denied'] and not x['historical']
  assert set(by)==set(selection)|set(controls)
  for i,r in controls.items():
   ep=by[i]['D']
   tests[i]=dict(**unlabel(i,'H',ep,{})['H']['D'],expected=r['correct'])
  codes[name]=tests
  for i in selection:
   w=items[i];s='HS' if name=='M1' and 'S' in w else 'H'
   o=by[i];assert len(o['D'])==2*len(s)
   choices=unlabel(i,s,o['D'],o['P'])
   doc.setdefault(i,{})[name]=choices
   if name!='M1':continue
   for k in s:
    for way in ('D','P'):
     z=choices[k][way]
     if z['state']!='replace':continue
     arm=way if not z['fallback'] else 'D'
     reasons=[o[arm][key]['text'] for key in ['B'+k,k+'B']]
     code=digest(json.dumps([i,k,*reasons]))
     z['proof']=code
     if code in proof[i]:continue
     # Random orientation and argument order from a private cryptographic key.
     import hmac
     secret=(R/'private/candidate.key').read_bytes()
     b=hmac.new(secret,code.encode(),digestmod='sha256').digest()
     u,v=('B',k) if b[0]%2==0 else (k,'B')
     proposed='L' if u==k else 'R'
     records=[('L then R' if u=='B' else 'R then L',reasons[0]),('R then L' if u=='B' else 'L then R',reasons[1])]
     if b[1]%2:records.reverse()
     text=f"Submission L\n<<<{w[u]}>>>\nSubmission R\n<<<{w[v]}>>>\nSelected side: {proposed}\n"+"\n".join(f"Assessment for {order}\n<<<{body}>>>" for order,body in records)
     proof[i][code]=dict(prompt=w['q'],answer=text)
 write(R/'checks/final-screen.json',aud)
 write(R/'checks/mechanical-decisions.json',codes)
 write(R/'private/proof-items.json',proof)
 write(R/'choices.json',doc)
 save=dict(at=utc(),outputs={a:hfile(receipt(a)) for a in A},n=len(doc),choices=hfile(R/'choices.json'),evidence=hfile(R/'private/proof-items.json'),verification=hfile(R/'checks/mechanical-decisions.json'),script=hfile(Path(__file__)))
 if (R/'checks/locked.json').exists():save['at']=read(R/'checks/locked.json')['at']
 write(R/'checks/locked.json',save)
 print('frozen',len(doc),save['choices'],'screened',len(aud),'flagged',sum(any(x.values()) for x in aud.values()),'distinct claims',sum(map(len,proof.values())))
def panel():
 h=read(R/'checks/locked.json');assert hfile(R/'private/proof-items.json')==h['evidence'] and hfile(R/'choices.json')==h['choices']
 p=read(R/'private/proof-items.json')
 if sum(map(len,p.values()))==0:
  write(R/'checks/zero-replacements.json',dict(n=0,manifest=hfile(R/'checks/locked.json')));return
 c=assign('proof',p,protocol()['panels']['proof'],dict(seal=hfile(R/'checks/locked.json'),rubric=hfile(R/'review/PROOF.md')))
 progress('BLIND_REASONS',expected=c['total'],gpu_seconds=read(R/'resource-ledger.json')['seconds'])
if __name__=='__main__':{'seal':main,'audit':panel}[sys.argv[1]]()

