"""One private packet. Supply the reader's own packet directory and one of view, vote, status, seal."""
import sys,hashlib,json,os,datetime
from pathlib import Path
os.umask(0o077)
D=Path(sys.argv[1]).resolve()
action=sys.argv[2]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def fetch(p):return json.loads(p.read_bytes())
def commit(p,b):
 t=p.with_name('.'+p.name+'.tmp');t.write_text(json.dumps(b,sort_keys=True,ensure_ascii=False)+'\n')
 t.replace(p)
p=D/'packet.json';items=fetch(p);expected=fetch(D/'binding.json');assert sha(p)==expected['sha256'] and len(items)==expected['n']
v=D/'progress.json';b=fetch(v) if v.exists() else {}
if action=='status':
 print(len(items),'assigned',len(b),'completed','pending indexes',[i for i,it in enumerate(items) if it['id'] not in b][:10])
elif action=='view':
 i,j=map(int,sys.argv[3:5]);assert 0<=i<j<=len(items)
 for z in range(i,j):print(json.dumps([z,items[z]['prompt'],items[z]['answer']],ensure_ascii=False))
elif action=='vote':
 i=int(sys.argv[3]);raw=json.load(sys.stdin);assert type(raw)==list and 0<=i<i+len(raw)<=len(items) and not (D/'receipt.json').exists()
 for ix,vote in enumerate(raw,i):
  code,rs=vote.split(' ',1)
  assert (code in ['N','U','S'] or (len(code)==3 and code[0] in 'TW' and set(code[1:]) <= set('01?'))) and 3<=len(rs.strip())<=220,(ix,'invalid')
  key=items[ix]['id'];assert key not in b
  b[key]=[code,rs.strip()]
 commit(v,b);print('saved',len(b),'/',len(items))
elif action=='seal':
 assert len(b)==len(items) and set(b)=={x['id'] for x in items}
 if not (D/'receipt.json').exists():
  commit(D/'votes.json',b)
  commit(D/'receipt.json',dict(n=len(items),packet=sha(p),votes=sha(D/'votes.json'),utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),complete=True))
 c=fetch(D/'receipt.json');assert sha(D/'votes.json')==c['votes']
 print(len(items),c['votes'])
else:raise ValueError

