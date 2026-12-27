"""Export only aggregate counts after independent verification. No questions, text, model responses or identifiers."""
import sys,collections,csv,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from recount_public import replay,calculate,LABELS
def single(path,content):
 path.parent.mkdir(mode=0o700,exist_ok=True)
 if path.exists():
  assert path.read_bytes()==content,path
 else:
  with path.open('xb') as out:out.write(content)
def prepare():
 proof=read(R/'checks/independent-all.json')
 assert proof['complete'] and proof['hash']==hfile(R/'run/results.json')
 r=read(R/'run/results.json')
 folder=R/'counts'
 tab=collections.Counter((s['kind'],s['h']['label'],s['b']['label']) for s in read(R/'run/questions-measured.json'))
 stream=io.StringIO()
 out=csv.writer(stream,lineterminator='\n')
 out.writerow(['stratum','M1','Mf1','questions'])
 for (k,h,b),n in sorted(tab.items()):
  assert k in K and h in LABELS and b in LABELS and n>0
  out.writerow([k,h,b,n])
 path=folder/'paired-cells.csv'
 single(path,stream.getvalue().encode('ascii'))
 single(folder/'recount_public.py',(R/'src/recount_public.py').read_bytes())
 dig=replay(path)
 for stratum,group in dig.items():
  source=r['paired'] if stratum=='paired' else r['strata'][stratum]
  for metric,values in group.items():
   for key,value in values.items():assert source[metric][key]==value,(stratum,metric,key)
 write(folder/'recount.json',dig)
 write(R/'checks/cells.json',dict(complete=True,rows=sum(tab.values()),cells=len(tab),output={s:hfile(folder/s) for s in ['paired-cells.csv','recount_public.py','recount.json']},source=proof['hash'],generator=hfile(Path(__file__))))
 print('Anonymous cells match report',sum(tab.values()),'questions',len(tab),'cells')
if __name__=='__main__':prepare()
