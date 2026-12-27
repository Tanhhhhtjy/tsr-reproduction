"""Check direct request keys without reading preferences; no API transport."""
from contextlib import ExitStack, closing
from pathlib import Path
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probe import FULL,LC,POST,W,check,digest,read,rel,save
from cache import key,payload

def pair_keys(q,a,b):
    if a.strip()==b.strip():return []
    return [key(payload(q,x,y)) for x,y in [(a,b),(b,a)]]

def main():
    plan=read(W/'plan.json')
    full={r['row']:r for r in read(FULL)['rows']}
    wanted=set()
    same=0
    for row in plan['rows']:
        r=full[row['row']]
        cs=r['candidates']
        for x,y in [('raw','default'),('lc','default'),('raw','lc')]:
            keys=pair_keys(r['prompt'],cs[row[x]]['text'],cs[row[y]]['text'])
            same+=not keys
            wanted.update(keys)
    with ExitStack() as stack:
        stores={}
        for root in [LC,POST/'phase2-eval']:
            p=root/'annotations.sqlite'
            check(not any(p.with_name(p.name+s).exists() for s in ('-wal','-journal')),'unstable archive')
            stores[rel(p)]=stack.enter_context(closing(sqlite3.connect(f'file:{p}?mode=ro&immutable=1',uri=True)))
        absent=[k for k in sorted(wanted) if not any(db.execute("select 1 from req where key=? and status='done'",(k,)).fetchone() for db in stores.values())]
        save(W/'coverage.json',dict(archive_sha256={p:digest(W.parents[1]/p) for p in stores},pairs=900,
                                    same_text=same,unique_direct_keys=len(wanted),missing=absent,api_calls=0))
        check(not absent,'missing direct comparison')
    print('verified direct coverage',len(wanted),'missing',len(absent))

if __name__=='__main__':main()
