"""Quarantine only the unsealed tail declared as a transcription offset by the original reviewer. No ballot content inspected."""
import os,json,hashlib,datetime
from pathlib import Path
r=Path(__file__).resolve().parents[1];p=r/'review/b2';x=r/'checks/transcription';x.mkdir(exist_ok=True)
b=(p/'progress.json').read_bytes();assert hashlib.sha256(b).hexdigest()=='9ae852dfc01df226d953597f3a9cf1aee014fba3b240cef3dc46803bdc25c1e8'
assert not (p/'votes.json').exists() and not (p/'receipt.json').exists() and not (r/'run/ratings.json').exists()
a=json.loads((p/'packet.json').read_bytes());d=json.loads(b);assert set(d)=={t['id'] for t in a[:186]}
(x/'draft.186.private').write_bytes(b)
for t in a[168:171]:del d[t['id']]
z=(json.dumps(d,sort_keys=True,ensure_ascii=False)+'\n').encode()
tmp=p/'.tail.tmp';tmp.write_bytes(z);tmp.replace(p/'progress.json')
(x/'action.json').write_text(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),reason='b2 reported transcription offset before sealing; author alone will resubmit 168-170. No completed ballot or other reviewer changed.',old=hashlib.sha256(b).hexdigest(),truncated=hashlib.sha256(z).hexdigest(),released_indices=[168,169,170],unsealed=True),indent=1))

