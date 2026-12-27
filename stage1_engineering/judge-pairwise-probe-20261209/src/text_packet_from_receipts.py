from paths import *
from pairprobe import tokenizer
from finalize import trace
from hashlib import sha256
from collections import defaultdict
import re
by=defaultdict(list);seen=set()
for r in rows('formal'):
    k=key(r);rc=read(RUN/'raw/formal'/k/'receipt.json')
    assert rc['protocol']==pin() and rc['layout']==r
    text=tokenizer().decode(rc['output_ids'],skip_special_tokens=True,clean_up_tokenization_spaces=False)
    flag=trace(dict(text=text))['flag']
    body=re.split(r'(?<!\w)Score [AB]:',text,maxsplit=1)[0].strip()
    by[r['panel'],flag].append((sha256(('paired20261209/text-audit/'+k).encode()).hexdigest(),body,k))
    seen.add(k)
assert len(seen)==1950
rows=[];links=[]
for (p,f),records in sorted(by.items()):
    for hashed,body,k in sorted(records)[:12]:
        rows.append(dict(blind_id=hashed[:14],body=body));links.append(dict(blind_id=hashed[:14],key=k,panel=p,flag=f,stratum_size=len(records)))
save(RUN/'text-audit-packet.json',sorted(rows,key=lambda r:r['blind_id']))
save(RUN/'text-audit-map.json',links)
