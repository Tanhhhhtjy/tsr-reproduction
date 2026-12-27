"""One proposal draw, before votes. Public lexical attributes never serve as labels."""
import re
import sys
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
sys.path.insert(0,str(PILOT/'src'))
import frame
from common import panel,corpus
WORDS=('what','which','compare','how')
def describe(r,q):
    last=q.rsplit('\nUser: ',1)[-1] if r['bucket']=='multi' else q
    word=(re.match(r'\s*([a-z]+)\b',last,re.I) or [None,''])[1].lower()
    compact=(r['bucket']!='multi' and word in ('what','which','how') and 4<=len(last.split())<=38 and last.strip().endswith('?') and len(re.findall(r'[.!?](?:\s|$)',last.strip()))==1 and '\n' not in last.strip() and '\x60' not in last)
    return dict(word=word if word in WORDS else 'other',compact=compact,cue=bool(panel.NUMBER.search(last)))
def main():
    orig,bank,questions=frame.construct()
    assert orig['frame_sha256']=='0797e567aa6d777072b5e46df886264787f888fdddf1f2fe14929fd31670065c'
    pilot=read(PILOT/'withheld/selection.json')
    skip={r['root_id'] for r in pilot};assert len(skip)==200
    obj=read(P/'objective.json'); fence=frame.Index()
    for r in pilot:
        q=questions[r['source_id']];fence.add(q)
        if r['bucket']=='multi':
            for t in re.split(r'\n(?:User|Assistant): ',q.removeprefix('User: ')):fence.add(t)
    _,terms,_,protected_hashes=frame.load_fences(list(panel.public_catalogue()))
    old_texts=frame.Index()
    for texts in terms.values():
        for t in texts:old_texts.add(t)
    old_hashes=set.union(*protected_hashes.values())
    assert all(not old_texts.hit(r['question']) and not fence.hit(r['question']) and h(r['question']) not in old_hashes for r in obj)
    for r in obj:fence.add(r['question'])
    # Catch a protected turn in an unselected sibling of a production candidate.
    available={r['root_id'] for r in bank}-skip
    bad=set()
    for msg in corpus():
        if msg['message_tree_id'] in available and fence.hit(msg['text']): bad.add(msg['message_tree_id'])
    eligible=[]
    for r in bank:
        q=questions[r['source_id']]
        if r['root_id'] in skip|bad or fence.hit(q):continue
        eligible.append(dict(id=r['source_id'],source=r['root_id'],bucket=r['bucket'],question=q,prompt_sha=r['question_sha256'],priority=priority('public',r['source_id']),**describe(r,q)))
    eligible.sort(key=lambda r:(r['priority'],r['id']))
    per={'train':96,'dev':5,'reference':20,'ranking':10,'KL':14}
    buckets=tuple(panel.RX);used=set();take=defaultdict(list)
    def add(s,r):
        assert r['id'] not in used
        used.add(r['id']);take[s].append(dict(r,split=s))
    def n(s,b):return sum(r['bucket']==b for r in take[s])
    def reserve(s,pred,count):
        matching=[r for r in take[s] if pred(r)]
        for r in eligible:
            if len(matching)>=count:break
            if r['id'] not in used and pred(r) and n(s,r['bucket'])<per[s]:
                add(s,r);matching.append(r)
        if len(matching)<count:raise ValueError(('INCOMPLETE: supply',s,count,len(matching)))
    # Give rare word cells independent proposal depth before general fill.
    for w in ('compare','which','what','how'):
        for s,m in [('reference',3),('ranking',3),('train',3)]:
            reserve(s,lambda r:r['word']==w,m)
    reserve('train',lambda r:r['bucket']=='creative' and r['cue'],28)
    for b in buckets:
        reserve('train',lambda r:r['bucket']==b and r['cue'],min(16,per['train']))
    reserve('reference',lambda r:r['compact'],24)
    reserve('train',lambda r:r['word'] in WORDS,85)
    for s in per:
        for b in buckets:reserve(s,lambda r:r['bucket']==b,per[s])
    selected=[r for s in per for r in sorted(take[s],key=lambda r:r['priority'])]
    assert len(selected)==len({r['source'] for r in selected})==725
    save(P/'public.json',selected)
    def tab(rows):
        return {b:dict(n=len(rs),numeric_cue=sum(r['cue'] for r in rs),compact=sum(r['compact'] for r in rs),first_word=dict(Counter(r['word'] for r in rs))) for b in buckets if (rs:=[r for r in rows if r['bucket']==b])}
    save(E/'supply.json',dict(pilot_frame=orig,old_intake_excluded=725,pilot_roots_excluded=200,after_pilot_before_sibling_fence=len(available),additional_root_or_near_exclusions=len(available)-len(eligible),available=tab(eligible),selected={s:tab(take[s]) for s in per},proposal_counts={s:len(take[s]) for s in per},selection_unit='root; before votes; no label yield estimated as observed',pilot_or_legacy_overlap=0,manifest_sha=sha(P/'public.json')))
if __name__=='__main__':main()
