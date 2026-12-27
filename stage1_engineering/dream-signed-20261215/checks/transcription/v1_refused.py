"""Quarantine only the unsealed tail declared as a transcription offset by the original reviewer. No ballot content inspected."""
import os,json,hashlib,datetime
from pathlib import Path
r=Path(__file__).resolve().parents[1];p=r/'review/b2';x=r/'checks/transcription';x.mkdir(exist_ok=False)
b=(p/'progress.json').read_bytes();assert hashlib.sha256(b).hexdigest()=='e715b538e48558ee9f0c1d39cdf96754ed0921deb21c2fe34ce752b6f1dff8b6'
assert not (p/'votes.json').exists() and not (p/'receipt.json').exists() and not (r/'run/ratings.json').exists()
a=json.loads((p/'packet.json').read_bytes());d=json.loads(b);assert set(d)=={t['id'] for t in a[:171]}
(x/'draft.171.private').write_bytes(b)
for t in a[168:171]:del d[t['id']]
z=(json.dumps(d,sort_keys=True,ensure_ascii=False)+'\n').encode()
tmp=p/'.tail.tmp';tmp.write_bytes(z);tmp.replace(p/'progress.json')
(x/'action.json').write_text(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),reason='b2 reported transcription offset before sealing; author alone will resubmit 168-170. No completed ballot or other reviewer changed.',old=hashlib.sha256(b).hexdigest(),truncated=hashlib.sha256(z).hexdigest(),released_indices=[168,169,170],unsealed=True),indent=1))

