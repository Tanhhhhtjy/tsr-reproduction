"""Offline frozen pair plan and budget for unique missing directions. No API entry point."""
import math
import os
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import (ARMS,B,FULL,FULL_SHA,LC,PROTOCOL,S1,blind,check,digest,pins,read,rel,save,sha_text)
from cache import Cache, MODEL, key, payload

VOCAB='fb374d419588a4632f3f557e76b4b70aebbca790'
VOCAB_SHA='446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d'

def make_pairs(rows,full):
    pairs=[]
    orders={}
    check([r['row'] for r in rows]==[r['row'] for r in full],'row alignment')
    for r,source in zip(rows,full):
        q=source['prompt']
        cs=source['candidates']
        check(sha_text(q)==r['prompt_sha256'] and [(s['id'],s['text_sha256']) for s in r['slots']]==
              [(c['id'],sha_text(c['text'])) for c in cs],'pair plan pool alignment')
        a=cs[r['sp']]
        for arm in ARMS:
            b=cs[r['opponents'][arm]]
            same=a['text'].strip()==b['text'].strip()
            directions=[]
            if not same:
                for left,right in ((a,b),(b,a)):
                    p=payload(q,left['text'],right['text'])
                    k=key(p)
                    check(orders.setdefault(k,p)==p,'key collision')
                    directions.append(k)
                check(directions[0]!=directions[1],'indistinguishable order')
            pairs.append(dict(row=r['row'],arm=arm,selected=a['id'],opponent=b['id'],same_text_zero=same,
                              equal_length=blind.equal(a['text'],b['text']),delta_length=len(a['text'])-len(b['text']),
                              forward=directions[0] if directions else None,reverse=directions[1] if directions else None))
    return pairs,orders

def pair_counts(pairs,hits):
    counts={}
    for arm in ARMS:
        rows=[r for r in pairs if r['arm']==arm]
        tally=dict(same_text_zero=0,both_hit=0,one_hit=0,both_missing=0,hit_directions=0,missing_directions=0)
        for r in rows:
            if r['same_text_zero']:
                tally['same_text_zero']+=1
                continue
            n=sum(k in hits for k in (r['forward'],r['reverse']))
            tally[('both_missing','one_hit','both_hit')[n]]+=1
            tally['hit_directions']+=n
            tally['missing_directions']+=2-n
        counts[arm]=tally
    return counts

def main():
    import tiktoken
    lock=pins()
    selection=read(B/'selections.json')
    check(digest(FULL)==FULL_SHA==selection['full_rows_sha256'] and selection['lambda_exact']==lock['lambda_exact']
          and read(B/'lengths.json')['selections_sha256']==digest(B/'selections.json'),'frozen selections')
    pairs,orders=make_pairs(selection['rows'],read(FULL)['rows'])
    save(B/'comparisons.json',dict(selections_sha256=digest(B/'selections.json'),rows=pairs,
                                   sign='SP first P(m) minus opponent first P(m)',same_text_value=0))
    save(B/'orders.json',orders)
    path=LC/'resources/tiktoken'/VOCAB
    check(digest(path)==VOCAB_SHA,'missing or modified local tokenizer vocabulary')
    os.environ['TIKTOKEN_CACHE_DIR']=str(path.parent)
    enc=tiktoken.get_encoding('o200k_base')
    hits,missing={},{}
    with Cache() as cache:
        for k,p in sorted(orders.items()):
            item=cache.lookup(k,p)
            if item is not None:
                hits[k]=item[1]
            else:
                counts=[len(enc.encode_ordinary(m['content'])) for m in p['messages']]
                n=sum(counts)
                missing[k]=dict(content_tokens_by_message=counts,content_tokens=n,padded_input_tokens=math.ceil(1.05*n)+64,
                                max_output_tokens=1)
        db_hashes=cache.dbs
    save(B/'cache-hits.json',dict(databases=db_hashes,receipts=hits))
    save(B/'missing-orders.json',missing)
    padded=sum(v['padded_input_tokens'] for v in missing.values())
    usd=blind.cost(MODEL,padded,len(missing))
    cap=read(PROTOCOL)['stage_B_single_development_replay']['pre_spend_stop_usd']
    result=dict(model=MODEL,by_comparison=pair_counts(pairs,hits),unique_required_directions=len(orders),
                unique_cached_directions=len(hits),unique_missing_directions=len(missing),
                content_input_tokens=sum(v['content_tokens'] for v in missing.values()),
                padded_input_tokens=padded,max_output_tokens=len(missing),rates_usd_per_million=dict(input=2.5,output=10),
                tokenizer='o200k_base',vocab_sha256=VOCAB_SHA,
                padding_rule='sum over unique missing directions of ceil(1.05 * message content tokens) + 64',
                conservative_incremental_usd=usd,cap_usd=cap,within_cap=usd<=cap,paid_requests_this_step=0,
                incurred_usd_this_step=0,status='AWAITING_OWNER_REVIEW' if usd<=cap else 'STOP_BUDGET',
                files={n:digest(B/n) for n in ['selections.json','lengths.json','comparisons.json','orders.json',
                                               'cache-hits.json','missing-orders.json']})
    save(B/'budget.json',result)
    print((B/'budget.json').read_text().strip(),flush=True)

if __name__=='__main__':
    main()
