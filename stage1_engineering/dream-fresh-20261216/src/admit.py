"""Read and accept the two-field return of seats.ballots. Leave original packet creation path pinned."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import candidates as c
from common_d import *
from seats import files,ballots
def checked(g):
 x=read(R/'private'/(g+'.json'));spec=read(files(g)[1])
 assert spec['bindings']['sha256']==hfile(R/'private'/(g+'.json'))
 assert spec['bindings']['engine']==hfile(R/'src/candidates.py')==x['source']
 assert all(hfile(receipt(a))==t['sha256'] for a,t in x['proof'].items())
 votes,risks=ballots(g,x['flagged'],True)
 assert 2*len(votes)==spec['total']
 return x,risks.union(x['withdrawn'])
if __name__=='__main__':
 c.result=checked
 action,*groups=sys.argv[1:]
 if action=='check':
  for k in groups:
   d,r=checked(k);print('validated',k,len(d['rows']),len(r))
 elif action=='release':c.release(groups)
 elif action=='seal':c.seal_judges(groups)
 else:raise ValueError('unknown downstream operation')
