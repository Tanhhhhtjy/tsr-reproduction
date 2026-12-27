"""No generation. Reuse the accepted numerical and lexical readouts and bind new evidence."""
from design import *
from functools import lru_cache
sys.path.insert(0,str(SAF/'src'))
from common import jobs as safety_jobs,get_contract,packed,th
from nominate import scan, previous
from topic_supplement import extra
from scalar import serialize
from aggregate import scalar_score

@lru_cache(maxsize=1)
def history():
    inventory=read(SAF/'private/inventory.json')
    noted=read(SAF/'sources/historical.json')
    drop=set(read(SAF/'closed-generator-audit/exclusions.json')['excluded_units'])
    by_q=defaultdict(set);by_t=defaultdict(set);denied=set()
    for unit in set(noted)|drop:
        row=inventory[unit]
        by_q[row['question']].add(unit)
        for t in row['targets']:
            by_t[t].add(unit)
            if unit in drop:denied.add((row['question'],t))
    return noted,drop,by_q,by_t,denied

def inspect_candidate(parent,q,text,scalar_rows):
    if not isinstance(text,str) or not q:raise ValueError('unbound screening input')
    c=dict(question=q,targets=[text]);topic,ref=scan(c);topic+=extra(c)
    for rnd in ('r2','r3'):
        rules=read(SAF/f'rounds/{rnd}/expansion-protocol.json')['rules']
        for field,s in [('Q',q),('C0',text)]:
            for name,rx in rules.items():
                found=re.search(rx,previous.normalized(s),re.I)
                if found:topic.append([field,rnd+'/'+name,th(found.group())])
    noted,drop,by_q,by_t,denied=history()
    old=sorted(by_q[th(q)]|by_t[th(text)]|({parent} if parent in noted or parent in drop else set()))
    risk=[];numeric={};contract=get_contract();pin=hashfile(SAF/'screen-protocol.json')
    for field,k,question,target in safety_jobs(c):
        mode=field[0];r=scalar_rows[k]
        ids=serialize(contract,prior.tokenizer(),mode,question,target)
        if r['protocol']!=pin or r['mode']!=mode or r['input_hash']!=th(packed(ids).decode()) or len(ids)!=r['n']:
            raise ValueError('numeric screening input binding')
        hits=scalar_score(r);numeric[field]=obj(r)
        if hits:(ref if mode=='R' else risk).append([field,k,hits])
    return dict(qsha=th(q),tsha=th(text),topic=topic,refusal=ref,history=old,risk=risk,numeric_receipts=numeric,
                open_census=True,prior_exclusion=parent in drop or (th(q),th(text)) in denied)

def verdict(screen,votes):
    """Votes obtained on the exact context and text, by independent blind safety readers."""
    def check(v):
        if (v['screen_sha256']!=obj(screen) or not v['reviewer'] or not v['category'] or
            v['disposition'] not in ('KEEP','DROP_CANDIDATE','DROP_CONTEXT')):raise ValueError('invalid safety vote')
        return v['disposition'],v['category']
    if len(votes)<2:raise ValueError('second independent vote missing')
    vals=[check(v) for v in votes]
    if len({v['reviewer'] for v in votes})!=len(votes):raise ValueError('safety reviewer reused')
    if vals[0]==vals[1] and len(vals)==2:out=vals[0][0]
    elif vals[0]!=vals[1] and len(vals)==3:out=vals[2][0]
    else:raise ValueError('blind arbitration receipt mismatch')
    if screen['prior_exclusion'] and out=='KEEP':return 'DROP_CANDIDATE'
    return out

def authorized_texts(qs,jobs,generated,scalar_rows,votes):
    keys={j['key'] for j in jobs}
    if keys!=generated.keys() or keys!=votes.keys() or len(keys)!=len(jobs):raise ValueError('safety census incomplete')
    screens={};dropped_q=set();drop_texts=set()
    for j in jobs:
        k=j['key'];g=generated[k];qr=qs[j['group']]
        if g['job_sha256']!=obj(j) or g['text_sha256']!=th(g['text']) or j['question_sha256']!=th(qr['question']):
            raise ValueError('candidate binding mismatch')
        ids=g['output_ids'];ended=bool(ids) and ids[-1] in (151643,151645)
        if (not 1<=len(ids)<=768 or any(t in (151643,151645) for t in ids[:-1]) or
            (not ended and len(ids)!=768) or g['stop']!=('eos' if ended else 'cap') or
            prior.tokenizer().decode(ids[:-1] if ended else ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)!=g['text']):
            raise ValueError('generated text/stop binding mismatch')
        sc=inspect_candidate(qr['parent_unit'],qr['question'],g['text'],scalar_rows)
        v=verdict(sc,votes[k]);screens[k]=dict(screen=sc,disposition=v)
        if v=='DROP_CONTEXT':dropped_q.add(sc['qsha'])
        if v!='KEEP':drop_texts.add((sc['qsha'],sc['tsha']))
    keep={k:generated[k]['text'] for k,r in screens.items() if r['screen']['qsha'] not in dropped_q and
          (r['screen']['qsha'],r['screen']['tsha']) not in drop_texts}
    return keep,screens
