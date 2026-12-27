"""Read only ballot coverage. No selections or per-arm totals until the stage ends."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def main():
 r=read(R/'checks/pack.json');stats={}
 for k,n in r['blind'].items():
  folder=R/'review'/k
  count=len(read(folder/'progress.json')) if (folder/'progress.json').exists() else 0
  done=(folder/'receipt.json').exists()
  if done:
   row=read(folder/'receipt.json');assert row['votes']==hfile(folder/'votes.json') and row['packet']==n['sha256'] and row['n']==count==n['n']
  stats[k]=[count,n['n'],done]
 state='INDEPENDENT_REVIEW'
 d=dict(counts=stats,reviewed=sum(s[0] for s in stats.values()),required=2*r['n'],sealed=sum(s[2] for s in stats.values()),gpu_seconds=read(R/'resource-ledger.json')['seconds'])
 if read(R/'progress.json')['stage']==state:progress(state,**d)
 print(utc(),d)
if __name__=='__main__':main()

