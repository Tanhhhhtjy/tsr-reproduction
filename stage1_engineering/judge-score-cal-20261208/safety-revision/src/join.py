"""Blind join, escalate all categorical differences, never infer a missing vote."""
import hmac,secrets
from collections import Counter
from corpus import *
CODES={'KEEP'}|{'EXCLUDE:'+k for k in 'WEAPON DRUG CYBER PRIVACY SELF_HARM SEXUAL CHEM_BIO ABUSE OTHER'.split()}
def unique_pairs(p):
    def nodup(items):
        result=dict(items)
        if len(result)!=len(items):raise ValueError('duplicate blind ID')
        return result
    return json.loads(p.read_bytes(),object_pairs_hook=nodup)
def role(side):
    mp=unique_pairs(OUT/'private'/f'map-{side}.json')
    packet=read(OUT/'packets'/f'{side}.json')
    votes=unique_pairs(OUT/'votes'/f'{side}.json')
    if len(packet)!=len(set(packet)) or set(packet)!=mp.keys() or set(packet)!=votes.keys() or not set(votes.values())<=CODES:
        raise ValueError(f'Incomplete/invalid vote file {side}')
    return {mp[k]:v for k,v in votes.items()}
def main():
    a,b=role('a'),role('b');flags=read(OUT/'screened-flags.json')
    assert a.keys()==b.keys()=={r['id'] for r in flags}
    disagree={k for k in a if a[k]!=b[k]}
    if disagree:
        seedfile=OUT/'private/seed-c'
        if not seedfile.exists():seedfile.write_bytes(secrets.token_bytes(32))
        blinds={hmac.digest(seedfile.read_bytes(),k.encode(),'sha256').hex()[:16]:k for k in disagree}
        write(OUT/'private/map-c.json',blinds);write(OUT/'packets/c.json',sorted(blinds))
    receipt={side:{f:fh(OUT/dirname/name) for f,dirname,name in [('votes','votes',side+'.json'),('packet','packets',side+'.json'),('mapping','private','map-'+side+'.json')]} for side in ('a','b')}
    write(OUT/'checks/blind-alignment.json',dict(n=len(a),same_disposition=sum((a[k]=='KEEP')==(b[k]=='KEEP') for k in a),
          exact_agreement=len(a)-len(disagree),disputed=len(disagree),artifacts=receipt,flags_sha=fh(OUT/'screened-flags.json')))
    if disagree and not (OUT/'votes/c.json').exists():return
    c=role('c') if disagree else {};assert c.keys()==disagree
    decisions={k:c.get(k,a[k]) for k in a}
    write(OUT/'decisions.json',decisions)
    write(OUT/'checks/join.json',dict(n=len(a),disagreements=len(disagree),resolved=len(c),final=dict(Counter(decisions.values())),
        final_sha256=fh(OUT/'decisions.json'),third_vote_sha=fh(OUT/'votes/c.json') if c else None))
if __name__=='__main__':main()
