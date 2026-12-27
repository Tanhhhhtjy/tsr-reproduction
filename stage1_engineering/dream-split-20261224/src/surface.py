import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
"""After STOP_INSTRUMENT. Count surface symptoms without looking up any candidate or truth."""
import re
def run():
 assert read('summary.json')['route']=='STOP_INSTRUMENT'
 q=read('checks/picks.json')
 o=collections.Counter()
 for x in q:
  a=x['joint']['readable'];b=x['split']['readable']
  o['both' if a and b else 'joint' if a else 'split' if b else 'neither']+=1
 byjob={x['uid']:x for x in read('raw/outputs.json')['rows']}
 J=read('checks/instrument-rows.json')
 qual={};examples={}
 for kind in ['Count','Color','joint']:
  ids=[t['job']for t in J if t['kind']==kind and t['term']=='all_markers_but_not_valid']
  sub=[byjob[k]['text']for k in ids]
  qual[kind]=dict(n=len(sub),last_num_then_word=sum(bool(re.search(r'\b[0-9]+\s+[a-zA-Z]{2,}\b',x.strip().splitlines()[-1]))for x in sub),literal_equals=sum('Count ='in x or 'Color ='in x for x in sub),long_last_line=sum(len(x.strip().splitlines()[-1].split())>4 for x in sub))
  examples[kind]=[next(t['uid']for t in byjob.values()if t['uid']in ids)]
 v=dict(method='posthoc surface audit only; per call, invalid naturally terminated outputs with each field marker somewhere; last line >4 whitespace words or digit then word, not a new extraction.',overlap=dict(o),features=qual,first_invalid_in_raw_order=examples,origin=sha(R/'raw/outputs.json'),script=sha(Path(__file__)))
 print(save('checks/surface.json',v),qual)
if __name__=='__main__':run()
