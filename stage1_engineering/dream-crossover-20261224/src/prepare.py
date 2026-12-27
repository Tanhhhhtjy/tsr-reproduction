import pathlib,sys,ast
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from layout import *
from metric import gatetests
from rank import test
def prepare():
 plan()
 tok,s=setup()
 assert s==old(U,'inputs/definition.json')
 assert old(U,'checks/independent.json')['expected_route']=='STOP_CONTROL_CONTENT'
 for k in ('layout.py','metric.py','run.py','base.py'):
  old(U,'src/'+k,False)
  ast.parse((R/'src'/k).read_text())
 assert (R/'src/layout.py').read_bytes()==(U/'src/layout.py').read_bytes().split(b'def gen(stage):')[0]
 assert (R/'src/metric.py').read_bytes()==(U/'src/metric.py').read_bytes().split(b'def test_a(r):')[0]
 ref=old(U,'inputs/B.json')
 index={v:k for k,v in old(U,'private/B.json').items()}
 x=old(X,'inputs/questions.json')
 seen={digest(canon(r['tokens']))for r in old(X,'inputs/layouts.json')}|{digest(canon(r['ids']))for r in old(C,'inputs/instrument.json')}
 assert len(seen)==6176
 for sec in ['A','B']:
  for z in old(U,f'inputs/{sec}.json').values():seen.update(z['physical'])
 assert len(seen)==6752
 data={};groups={};now_seen=set();pos=collections.Counter()
 for src,v in sorted(x.items()):
  assert v['A']!=v['B']
  for j in ['A','B']:
   q=v['questions'][j]
   assert (v['A']in solve(q))==(j=='A') and (v['B']in solve(q))==(j=='B')
   uid0,check=make(tok,s,q,v['A'])
   assert uid0==index[src+'|'+j] and check==ref[uid0]
   uid,packet=make(tok,s,q,v['B'])
   assert uid not in data and len(packet['pre'])==len(check['pre']) and packet['tail']==check['tail']
   t,=[i for i,(a,b)in enumerate(zip(packet['pre'],check['pre']))if a!=b]
   assert tok.decode([packet['pre'][t]])==v['B']and tok.decode([check['pre'][t]])==v['A']
   assert seen.isdisjoint(packet['physical'])and now_seen.isdisjoint(packet['physical'])
   now_seen.update(packet['physical'])
   groups[uid]=dict(previous=uid0,key=src,world=j,changed_index=t)
   pos[len(packet['pre'])-t]+=1
   data[uid]=packet
 assert len(data)==128 and len(groups)==128 and len(now_seen)==256 and len(pos)==1
 info=save('inputs/definition.json',s)
 pp=save('private/D.json',groups)
 ld=save('inputs/D.json',data)
 out=dict(layout=ld,private=pp,definition=info,origins=pins,known=len(seen),intersection=len(seen&now_seen),new=256,remained=256,one_candidate_token=len(groups),source_pair_offsets=dict(pos),qa=test()+gatetests(),tokens=sum(len(v['pre'])+sum(map(len,v['tail']))for v in data.values()),physical=sum(2*len(v['pre'])+sum(map(len,v['tail']))for v in data.values()))
 print(save('checks/D-binding.json',out),ld,out['tokens'],out['qa'])
if __name__=='__main__':prepare()
