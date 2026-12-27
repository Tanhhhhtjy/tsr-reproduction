"""Only select from recorded per-token likelihoods and anonymous slot order."""
from pathlib import Path
import sys,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from stats import choose
def main():
 protocol();art=read(receipt('M1'));m=read(R/'inputs/mapping.json')
 assert read(R/'checks/read-seal.json')==dict(M1=hfile(receipt('M1'))) and art['protocol']==hfile(R/'protocol.json')
 values={(r['id'],z['answer']):z['logp']/z['n']for r in art['rows']for z in r['answers']}
 cards={}
 for i,r in m.items():
  arms={}
  for name,s in r['arms'].items():
   rows=[dict(**t,prob=values[i,t['answer']])for t in s]
   arms[name]=dict(slots=rows,pick=choose(rows))
  if r['panel']=='old':
   rows=[s for s in arms['archive']['slots'] if s['name'] in 'BH']
   assert len(rows)==2
   arms['pair']=dict(slots=rows,pick=choose(rows))
  cards[i]=arms
 write(R/'decisions.json',cards)
 write(R/'checks/predictions.json',dict(utc=utc(),choices=hfile(R/'decisions.json'),raw=hfile(receipt('M1')),inputs=hfile(R/'inputs/mapping.json'))) if not (R/'checks/predictions.json').exists() else None
 assert hfile(R/'decisions.json')==read(R/'checks/predictions.json')['choices']
 print('choices sealed',len(cards),len(values),hfile(R/'decisions.json'))
if __name__=='__main__':main()
