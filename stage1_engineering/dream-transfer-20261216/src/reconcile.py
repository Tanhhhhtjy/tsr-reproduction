"""Specific accounting for a one-vote-pair change across the archived 57 question panels."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
 a=E/'dream-check-20261215-archive'
 assert hfile(a/'SHA256SUMS')=='7a569c482fde0ec4ef00745b6f0d7121b275fd2e3a98d637c3ca22397d25070f'
 for line in (a/'SHA256SUMS').read_text().splitlines():
  sig,name=line.split('  ',1);assert hfile(a/name)==sig
 old=read(a/'checks/rows.json')['binary'];frame=read(D/'private/frame.json')
 data=read(R/'rows.json');cols={}
 assert set(old)=={i for i,v in data.items() if 'archive' in v}
 for k,name in enumerate(['D2','D1']):
  dif=[];x=y=0
  for i,b in old.items():
   z=data[i]['pair']['slots'][k];assert z['answer']==digest(frame[i]['BC'[k]])
   old_val=b[name];v=z['y']=='YY';x+=old_val;y+=v
   if v!=old_val:dif.append(dict(i=i,was=old_val,now=z['y']))
  cols[name]=dict(prior=x,new=y,differences=dif)
 write(R/'checks/version.json',dict(labels=cols,independent_events=True,old=hfile(a/'checks/rows.json'),new=hfile(R/'rows.json')))
 print(cols)
if __name__=='__main__':main()
