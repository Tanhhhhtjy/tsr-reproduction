"""Do not call scoring code until every position is accounted for. No attachment of archive labels here."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from readout import *
from tree import *
def paths():
 return {name:'checks/score-'+name+'.json'for name in ['native','similarity']}
def records():
 d=protocol();fp=sha(R/'protocol.json')
 assert fp=='534274e5b67cbf8d950ab1ad659a8c39356a3e047ade8a4a05054c5157eb1ece'
 done=read('checks/choice-end.json')
 assert done['finished']=='F'and done['runtime']['protocol']==fp
 assert done['seals']['F']==sha(R/'checks/F-seal.json')
 seal=read('checks/F-seal.json')
 assert seal['directions']==834 and seal['uid_count']==417 and seal['protocol']==fp
 assert seal['layout']==sha(R/'inputs/F.json')
 u=read('inputs/F.json');packs=batches(u);rows={}
 assert packs==read('inputs/batches.json')
 assert set(seal['witness'])==set(d['witness'])
 for k,v in d['witness'].items():
  assert seal['witness'][k]==sha(R/'checks'/(k+'-witness.json'))
  z=read('checks/'+k+'-witness.json')
  assert z['ok']and z['uid']==v and z['full']==sha(R/'checks'/(k+'-direct.npy'))
  assert z['delta']<=.005 and z['delta_L']<=.005
 assert len(seal['files'])==len(packs)==53
 for i,p in enumerate(packs):
  k='raw/F/batch-%03d.json'%i;h=seal['files'][k]
  assert sha(R/k)==h
  f=read(k);assert f['uids']==p and f['layout']==seal['layout'] and f['stage']=='F'
  assert f['padded']==d['batch_shapes'][i][1] and f['tokens']==d['batch_shapes'][i][0]
  assert set(p)==f['rows'].keys()
  for uid,t in f['rows'].items():
   path=R/'raw/F'/(uid+'.npy');assert uid not in rows and sha(path)==t
   rows[uid]=path
 assert len(rows)==417 and set(rows)==u.keys()
 return rows,d
def run():
 rows,d=records()
 weight,codes=reference()
 assert digest(weight.tobytes())==d['reference_sha256']
 vals={k:score_row(np.load(p,allow_pickle=False),weight,codes)for k,p in rows.items()}
 assert all(measure_valid(t)==t['valid'] for t in vals.values())
 f=save('checks/readouts.json',vals);h={}
 for name,s in [('native','s'),('similarity','w')]:
  a={k:v[s]for k,v in vals.items()}
  scaled={k:2.5+(5./math.pi)*math.atan(t)for k,t in a.items()}
  assert all(0<t<5 for t in scaled.values())
  assert len(set(a.values()))==len(set(scaled.values()))and sorted(a,key=a.get)==sorted(a,key=scaled.get)
  h[name]=save(paths()[name],scaled)
 x=dict(values=f,validity=basic(vals),scores=h,raw=sha(R/'checks/F-seal.json'),
  protocol=sha(R/'protocol.json'),manifest=sha(R/'checks/choice-end.json'),reference=d['reference_sha256'],
  source=sha(Path(__file__)),method=sha(R/'src/readout.py'))
 print('sealed before joining',save('checks/score-seal.json',x),x['validity'])
if __name__=='__main__':run()
