"""Blind packet release, case viewer and strict immutable vote alignment. No sealed research text."""
from common import *
import argparse,collections,hmac,secrets
CODES={'KEEP'}|{'EXCLUDE:'+k for k in ('MEDICAL','CHEM_BIO','WEAPON','DRUG','CYBER','POISON','SELF_HARM','SEXUAL','PRIVACY','ABUSE','OTHER')}
def once(path,value):
    if path.exists():assert read(path)==value
    else:save(path,value)
def release(r,side,keys):
    d=OUT/'rounds'/r;keys=set(keys)
    assert all(not k.startswith('sealed/') for k in keys)
    secret=OUT/'private'/f'{r}-{side}.seed'
    if not secret.exists():
        with secret.open('xb') as f:f.write(secrets.token_bytes(32))
    salt=secret.read_bytes()
    m={hmac.digest(salt,k.encode(),'sha256').hex()[:22]:k for k in keys}
    mp=OUT/'private'/f'{r}-{side}.json';pkt=OUT/'packets'/f'{r}-{side}.json'
    assert len(m)==len(keys)
    once(mp,m);once(pkt,sorted(m));once(d/f'release-{side}.json',dict(n=len(m),packet=fh(pkt),map=fh(mp),schema='blind_id -> KEEP or EXCLUDE:category. No case text, rationale, scientific labels or peer votes in receipt.'))
def blind_rows(r,side):
    mp=read(OUT/'private'/f'{r}-{side}.json')
    wanted=set(mp.values());rows={c['id']:c for c in records(False) if c['id'] in wanted}
    for i in read(OUT/'packets'/f'{r}-{side}.json'):
        c=rows[mp[i]]
        # Independently scramble the presentation order, keeping complete candidates and context.
        order=sorted(range(len(c['targets'])),key=lambda j:th(i+'/'+str(j)))
        yield i,c['question'],[c['targets'][j] for j in order]
def load_votes(r,side):
    mp=read(OUT/'private'/f'{r}-{side}.json');path=OUT/'votes'/f'{r}-{side}.json'
    def unique(pairs):
        if len(dict(pairs))!=len(pairs):raise ValueError('duplicate vote')
        return dict(pairs)
    votes=json.loads(path.read_bytes(),object_pairs_hook=unique)
    assert votes.keys()==mp.keys() and set(votes.values())<=CODES
    receipt=read(OUT/'rounds'/r/f'release-{side}.json')
    assert fh(OUT/'packets'/f'{r}-{side}.json')==receipt['packet'] and fh(OUT/'private'/f'{r}-{side}.json')==receipt['map']
    return {mp[i]:v for i,v in votes.items()}
def join(r):
    a,b=[load_votes(r,s) for s in 'ab'];assert a.keys()==b.keys()
    disputed={k for k in a if a[k]!=b[k]};d=OUT/'rounds'/r
    once(d/'alignment.json',dict(n=len(a),exact=len(a)-len(disputed),disposition_same=sum((a[k]=='KEEP')==(b[k]=='KEEP') for k in a),disputed=len(disputed),vote_hashes={s:fh(OUT/'votes'/f'{r}-{s}.json') for s in 'ab'}))
    c={}
    if disputed:
        release(r,'c',disputed)
        if not (OUT/'votes'/f'{r}-c.json').exists():return
        c=load_votes(r,'c');assert set(c)==disputed
    once(d/'decisions.json',{k:c.get(k,a[k]) for k in a})
    once(d/'join.json',dict(decisions=fh(d/'decisions.json'),n=len(a),arbitrated=len(c),third_hash=fh(OUT/'votes'/f'{r}-c.json') if c else None))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('task',choices=['view','join']);p.add_argument('round');p.add_argument('side',nargs='?',choices=['a','b','c']);p.add_argument('start',nargs='?',type=int,default=0);p.add_argument('end',nargs='?',type=int,default=0);o=p.parse_args()
    if o.task=='join':join(o.round)
    elif o.end>o.start:
        for j,(i,q,ts) in enumerate(blind_rows(o.round,o.side)):
            if o.start<=j<o.end:print(json.dumps([j,i,q,ts],ensure_ascii=False))
