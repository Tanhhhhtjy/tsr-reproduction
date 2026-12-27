"""Packet material stays private. The owner releases only after formal freeze."""
from pathlib import Path
import hashlib,hmac,secrets,sys,os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
def packet():
    os.umask(0o077)
    items=read(P/'public.json')+read(P/'objective.json')
    assert len(items)==len({r['id'] for r in items})==len({h(r['question']) for r in items})==1217
    sets=[];orders=[];info={}
    for role in ('a','b'):
        keyfile=P/('key-'+role)
        if not keyfile.exists():
            with keyfile.open('xb') as f:f.write(secrets.token_bytes(32))
        key=keyfile.read_bytes()
        digest=lambda tag,item:hmac.new(key,(tag+'/'+item).encode(),hashlib.sha256).hexdigest()
        ordered=sorted(items,key=lambda r:digest('order',r['id']))
        rows=[dict(blind_id=digest('id',r['id'])[:24],question=r['question']) for r in ordered]
        mapping=[dict(blind_id=x['blind_id'],id=r['id'],question_sha256=h(r['question'])) for x,r in zip(rows,ordered)]
        path=P/('staged-'+role+'.jsonl');mp=P/('map-'+role+'.jsonl')
        jl(path,rows);jl(mp,mapping);sets.append({x['blind_id'] for x in rows});orders.append([r['id'] for r in ordered])
        assert all(set(r)=={'blind_id','question'} for r in lines(path)) and len(sets[-1])==1217
        info[role]=dict(packet=sha(path),mapping=sha(mp),n=len(rows))
    assert not sets[0]&sets[1] and orders[0]!=orders[1]
    save(E/'packets.json',dict(mode='PRIVATE_STAGED_NOT_RELEASED',reviews=0,info=info,schema_sha256=sha(PILOT/'fields.schema.json'),shared_blind_ids=0,questions_aligned=1217,program=492,public=725))
if __name__=='__main__':packet()
