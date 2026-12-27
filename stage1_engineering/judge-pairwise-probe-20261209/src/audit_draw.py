"""Deterministic text-only subsample for a secondary human-readable CPU audit."""
from paths import *
def main():
    from collections import defaultdict
    from hashlib import sha256
    import re
    rs=read(RUN/'formal-readouts.json');cs=read(RUN/'text-cue-audit.json');by=defaultdict(list)
    key=lambda k:sha256(('paired20261209/text-audit/'+k).encode()).hexdigest()
    for k,x in cs.items():by[rs[k]['panel'],x['flag']].append(k)
    sample=[];links=[]
    for group,ks in sorted(by.items()):
        for k in sorted(ks,key=key)[:12]:
            b=key(k)[:14];body=re.split(r'(?<!\w)Score [AB]:',rs[k]['text'],maxsplit=1)[0].strip()
            sample.append(dict(blind_id=b,body=body));links.append(dict(blind_id=b,key=k,panel=group[0],flag=group[1],stratum_size=len(ks)))
    save(RUN/'text-audit-packet.json',sorted(sample,key=lambda r:r['blind_id']))
    save(RUN/'text-audit-map.json',links)
if __name__=='__main__':main()
