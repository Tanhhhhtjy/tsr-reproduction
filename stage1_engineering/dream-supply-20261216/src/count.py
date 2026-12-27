"""Count, without reading votes, the remaining legal slots on development questions only."""
import sys,hashlib,collections,json
from pathlib import Path
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent
Study=E/'dream-disagreement-20261216';B=E/'judge-stage1-20261119/rebuild';D=B/'run/data/iter1'
sys.path.insert(0,str(B/'src/frozen/src'))
from score_validation import annotate_record
def rd(p):return json.loads(p.read_bytes())
def pin(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def hh(s):return hashlib.sha256(s.encode()).hexdigest()
def save(f,z):
 assert f.resolve().is_relative_to(R);f.parent.mkdir(exist_ok=True,parents=True)
 if f.exists():assert rd(f)==z
 else:f.write_text(json.dumps(z,sort_keys=True,indent=1,ensure_ascii=False)+'\n')
def batches(ids):
 for slot,role in [('chosen','H'),('future','B')]:
  path=D/f'1_{slot}_judgement.json';assert pin(path)==rd(Study/'checks/origins.json')[str(path.relative_to(P))]
  arr=rd(path)
  for i in ids:
   v=annotate_record(arr[int(i)]);assert len(v['responses'])==7
   yield i,role,v['prompt'],list(zip(v['responses'],v['scores']))
def count():
 ok=rd(Study/'checks/safe.json');meta=rd(Study/'checks/intake.json')
 ids=sorted(i for i in ok['allow'] if meta[i]['panel']=='extension')
 cnt=collections.Counter();unseen=collections.defaultdict(set);per=collections.Counter()
 origin=rd(Study/'private/initial.json')
 for i,kind,q,rows in batches(ids):
  assert q==origin[i]['q']
  for text,score in rows:
   cnt[kind+'all']+=1
   if not text.strip() or score==None or len(text)>2500 or hh(text)==meta[i]['R_locked'] or text.strip()==origin[i].get('R','').strip():continue
   cnt[kind+'legal']+=1
   if any(k in text for k in ['<|','|>','<<<','>>>','\0']):cnt[kind+'markup']+=1
   if text in origin[i].values():cnt[kind+'seen']+=1;continue
   unseen[i].add(hh(text));per[kind+'/'+str(score)]+=1
 n=sum(map(len,unseen.values()));o=dict(n=len(ids),more_answers=n,votes=2*n,stats=cnt,score=per)
 save(R/'checks/initial-counts.json',o);print(o)
if __name__=='__main__':count()
