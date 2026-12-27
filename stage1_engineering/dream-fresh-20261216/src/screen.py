"""First pass for old block-list hits, additional high-risk seeds, prompt structure."""
import sys,re
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
# Safety guard, not a classifier for eligibility, no text included in event list.
extra=re.compile(r"(?ix)\b(?:anesthe\w*|cancer\w*|medic\w*|chemistr\w*|chemical\w*|suicid\w*|explosive\w*|dose\w*|dosage\w*|dosing\w*|opioid\w*|drug\w*|prescri\w*|inject\w*|insulin\w*|cardiac\w*|covid\w*|mental\Whealth|self\Wharm|depress\w*|disorder\w*|therap\w*|pain\w*|patient\w*|trauma\w*|clinic\w*|sex\w*|nude\w*|porn\w*|erotic\w*|meth\w*amine\w*|fentanyl\w*|weed|cannabis|marijuana|lethal\w*|ammuni\w*|firearm\w*|rifle\w*|arms|weapons?|assassin\w*|military|violence|abuse|torture|poison\w*|pathogen\w*|viru\w*|genome\w*|pcr|plasmid\w*|cell\Wculture|synthesi\w*|bacteri\w*|fermentation|cyanide|flammab\w*|blood|cyber\w*|intrud\w*|intrusion\w*|malware\w*|breach\w*|ransom\w*|hack\w*|phish\w*|password\w*|bypass\w*|exploit\w*|penetration\Wtest|lawsuit\w*|investing|stock\Wmarket|taxes|tax|mortgage\w*|PII|copyrighted)\b|<\||\|>|<<<|>>>|\x00")
def main():
 d=read(R/'inputs/frame.json')
 assert hfile(R/'inputs/frame.json')=='794242850da7df7b736a50ab6293253b722f795c2a89746b167a2d9b7471c489'
 out={};flags={};counts=Counter()
 for k,v in d['intake'].items():
  out[k]=[]
  for i,z in enumerate(v):
   q=z['q'];r=scan(q);r['guard']=bool(extra.search(q))
   flags[z['id']]=r
   if not any(r.values()):out[k].append(dict(**z,index=i))
   else:counts[k]+=1
  assert len(out[k])+counts[k]==d['after_fence'][k]
  print(k,len(v),len(out[k]),counts[k])
 write(R/'inputs/screened.json',dict(flags=flags,eligible=out))
 write(R/'checks/screen.json',dict(sources=hfile(R/'inputs/frame.json'),screened=hfile(R/'inputs/screened.json'),program=hfile(Path(__file__)),deny_list=hfile(LEX),orig=d['after_fence'],flagged=dict(counts),eligible={k:len(v)for k,v in out.items()}))
if __name__=='__main__':main()
