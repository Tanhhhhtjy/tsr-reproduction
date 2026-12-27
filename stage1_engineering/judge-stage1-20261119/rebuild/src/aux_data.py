"""Read inert upstream HumanEval JSONL for the original decontamination lookup."""
import base64,gzip,hashlib,json,sys
from pathlib import Path
import requests
if not sys.flags.isolated:raise SystemExit('use -I')
b=Path(__file__).resolve().parents[1];rev='463c980b59e818ace59f6f9803cd92c749ceae61'
s=requests.Session();s.trust_env=False
r=s.get('https://api.github.com/repos/openai/human-eval/contents/data/HumanEval.jsonl.gz',params={'ref':rev},timeout=(8,30));r.raise_for_status();meta=r.json()
buf=base64.b64decode(meta['content']); g=hashlib.sha1(b'blob '+str(len(buf)).encode()+b'\0'+buf).hexdigest()
if g!=meta['sha']:raise ValueError('git blob mismatch')
data=gzip.decompress(buf); rows=[json.loads(l) for l in data.splitlines()]
if [x['task_id'] for x in rows]!=[f'HumanEval/{i}' for i in range(164)]:raise ValueError('incorrect HumanEval IDs')
p=b/'aux-data/openai_humaneval/test.jsonl';p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
rec=dict(repo='openai/human-eval',revision=rev,git_blob=g,sha256=hashlib.sha256(data).hexdigest(),rows=len(rows),purpose='native substring decontamination; no solution code executed')
(b/'aux-verification.json').write_text(json.dumps(rec,indent=2)+'\n');print(rec)
