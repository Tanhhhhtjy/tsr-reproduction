"""Only project non-quality routing information out of the bundled release file."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
def project(z):
 a=z['arm']
 if a not in {'B','M1'}:return None
 rr=z['results']
 assert len(rr)==7 and [v['slot']for v in rr]==list(range(7))
 out={'uid':z['uid'],'pool_id':z['pool_id'],'arm':a,'scores':[v['self_score'] for v in rr],
      'selected':next((i for i,v in enumerate(rr)if v['selected'] is True),None)}
 assert all(type(x)is int and 1<=x<=5 for x in out['scores'])
 assert sum(v['selected'] is True for v in rr)<=1
 if a=='M1':assert all(v['selected'] is None for v in rr)
 return out
if __name__=='__main__':
 cpu();guard(allow_meta=True)
 out=[p for v in rows(pin(RAW_META))if (p:=project(v))is not None]
 assert len(out)==len({(p['arm'],p['uid'])for p in out})==1536
 save_rows(META,out)
 dump(K/'routing.json',dict(rows=len(out),input_hash=PINS[RAW_META],binding=file(META),columns=sorted(out[0]),script=file(Path(__file__))))
 print('separated',len(out),file(META))
