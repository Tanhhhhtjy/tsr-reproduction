"""Re-read original frames, reapply both lexical versions, verify previous identifiers and evidence digests."""
from common import *
from nominate import scan,history
from topic_supplement import extra
def run():
    topics=read(OUT/'sources/topics-combined.json');ref=read(OUT/'sources/refusal.json');h=read(OUT/'sources/historical.json')
    assert h==history()
    n=0;covered=set()
    for c in records(True):
        k=c['id'];t,f=scan(c);t+=extra(c)
        assert t==topics.get(k,[]) and f==ref.get(k,[])
        covered.add(k);n+=1
    assert covered.issuperset(set(topics)|set(ref)|set(h))
    from collections import Counter
    category=Counter(code for hits in topics.values() for _,code,_ in hits)
    m={'n':n,'topics_hits_by_category':category,'historical_safety_inputs':sorted({e['source'] for rs in h.values() for e in rs}),
        'primary_lexical_source_files':{str(path.relative_to(ROOT)):fh(path) for path in [PRE/'src/screen.py',ENG/'judge-singlecal-20261129/amended/src/screen.py',OUT/'src/nominate.py',OUT/'src/topic_supplement.py']},
        'source_receipts_sha256':{f:fh(OUT/'sources'/f) for f in ('topics.json','topics-intrusion-supplement.json','topics-combined.json','refusal.json','historical.json')}}
    save(OUT/'checks/replayed-sources.json',m)
if __name__=='__main__':run()
