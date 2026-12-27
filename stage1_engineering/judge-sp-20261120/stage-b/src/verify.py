"""Read-only verification of frozen decisions, native QA/candidates, exact messages and incremental budget."""
from fractions import Fraction as F
import math
import os
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from shared import A,ARMS,B,FULL,HOLD,LC,MODEL,POST,ROOT,S1,check,digest,pins,read,rel,save
from plan import VOCAB,VOCAB_SHA
import assets
import replay
sys.path.insert(0,str(LC/'src'))
import evaluate as legacy

def main():
    import tiktoken
    lock=pins()
    budget=read(B/'budget.json')
    for name,sha in budget['files'].items():
        check(digest(B/name)==sha,name)
    sels=read(B/'selections.json')
    check(digest(B/'selection-inputs.json')==sels['inputs_sha256'],'selection source manifest')
    for name,sha in read(B/'selection-inputs.json').items():
        check(digest(ROOT/name)==sha,name)
    archive_lock=read(LC/'pre-label-lock.json')['files']
    for n in ['src/evaluate.py','../judge-stage1-20261119/blind.py','../judge-stage1-20261119/j1.py',
              '../judge-stage1-20261119/resources/alpaca_eval_clf.txt']:
        check(digest(LC/n)==archive_lock[n],n)
    h=read(HOLD)
    prompts=assets.qa_rows()
    check(h['qa2_sha256']==assets.QA_HASH,'QA pin')
    src=S1/'rebuild/run/data/iter1'
    original,hashes=replay.load_pools(src,False)
    check(hashes==h['raw_pool_sha256'],'native cache hashes')
    orders=read(B/'orders.json')
    hits=read(B/'cache-hits.json')['receipts']
    gaps=read(B/'missing-orders.json')
    comparisons=read(B/'comparisons.json')['rows']
    indexed={(p['row'],p['arm']):p for p in comparisons}
    check(len(comparisons)==len(indexed)==900 and len(sels['rows'])==300,'pair coverage')
    used=set()
    ds=[];rs=[]
    max_tokens=0
    over_tokenizer_default=0
    tok_max=read(MODEL/'tokenizer_config.json')['model_max_length']
    model_max=read(MODEL/'config.json')['max_position_embeddings']
    lam=F(lock['lambda_exact'])
    full=read(FULL)['rows']
    check([s['row'] for s in sels['rows']]==[r['row'] for r in full]==h['holdout'],'membership')
    for row,selection in zip(full,sels['rows']):
        rid=row['row']
        check(row==replay.legal_row(rid,prompts[rid],*(x[rid] for x in original)),f'native pool {rid}')
        lc_name=f'j1/{rid}.json'
        check(archive_lock[lc_name]==selection['bounded_scores_sha256']==digest(LC/lc_name),'bounded score digest')
        data=read(POST/'raw-j1'/f'{rid}.json')['entries']
        cs=row['candidates']
        lengths=[len(c['text']) for c in cs]
        check([e['id'] for e in data]==[c['id'] for c in cs],'order')
        max_tokens=max(max_tokens,max(e['n_tokens'] for e in data))
        over_tokenizer_default+=sum(e['n_tokens']>tok_max for e in data)
        ratio=[e['expected'].as_integer_ratio() for e in data]
        common=max(q for _,q in ratio)
        # Integer cross-multiplication, no shared winner or rational score implementation.
        values=[n*(common//q)*lam.denominator*1000-lam.numerator*max(0,l-lengths[0])*common
                for (n,q),l in zip(ratio,lengths)]
        i=values.index(max(values))
        check(selection['sp']==i,'integer selector mismatch')
        a=cs[i]['text']
        raw=max(range(len(cs)),key=lambda j:data[j]['expected'])
        lc=max((j for j,l in enumerate(lengths) if l<=lengths[0]),key=lambda j:data[j]['expected'])
        ds.append(len(a)-lengths[0]);rs.append(len(a)-F(sum(lengths),len(cs)))
        for arm,j in zip(ARMS,[0,raw,lc]):
            p=indexed[rid,arm]
            b=cs[j]['text']
            check((p['selected'],p['opponent'])==(cs[i]['id'],cs[j]['id']) and
                  p['equal_length']==(len(b)>0 and 5*abs(len(a)-len(b))<=len(b)) and
                  p['delta_length']==len(a)-len(b),'pair metadata')
            check(p['same_text_zero']==(a.strip()==b.strip()),'text equality')
            if p['same_text_zero']:
                check(p['forward'] is None and p['reverse'] is None,'zero pair')
            else:
                for field,left,right in [('forward',a,b),('reverse',b,a)]:
                    body=legacy.payload(prompts[rid],left,right)
                    k=legacy.key(body)
                    check(p[field]==k and orders[k]==body,'message/order identity')
                    used.add(k)
    lengths=read(B/'lengths.json')
    check(max_tokens<=model_max and F(sum(ds),len(ds))==F(lengths['delta_default'])
          and sum(rs)/len(rs)==F(lengths['delta_random']),'lengths or model context')
    check(set(orders)==used==set(hits)|set(gaps) and not set(hits)&set(gaps),'direction partition')
    check(digest(LC/'resources/tiktoken'/VOCAB)==VOCAB_SHA,'o200k digest')
    os.environ['TIKTOKEN_CACHE_DIR']=str(LC/'resources/tiktoken')
    enc=tiktoken.get_encoding('o200k_base')
    padded=0
    for k,g in gaps.items():
        counts=[len(enc.encode_ordinary(msg['content'])) for msg in orders[k]['messages']]
        upper=math.ceil(1.05*sum(counts))+64
        check(g['content_tokens_by_message']==counts and g['content_tokens']==sum(counts) and g['padded_input_tokens']==upper,
              'missing tokens')
        padded+=upper
    usd=F(5*padded+20*len(gaps),2*10**6)
    check(padded==budget['padded_input_tokens'] and float(usd)==budget['conservative_incremental_usd']
          and budget['within_cap']==(usd<=5),'cost')
    verification=dict(passed=True,rows=len(ds),native_pool_slots=sum(len(r['candidates']) for r in full),
                      bounded_score_hashes_checked=300,verified_pairs=len(indexed),unique_order_keys=len(used),
                      unique_missing=len(gaps),new_usd_exact=str(usd),verified_input_hashes=len(read(B/'selection-inputs.json')),
                      native_judgment_file_hashes=hashes,qa2_sha256=h['qa2_sha256'],
                      prior_prelabel_lock_sha256=digest(LC/'pre-label-lock.json'),archived_prompt_tokens_max=max_tokens,
                      tokenizer_advisory_max=tok_max,archived_slots_above_tokenizer_advisory=over_tokenizer_default,
                      model_context=model_max,tokenization_untruncated=True,budget_sha256=digest(B/'budget.json'))
    save(B/'verification.json',verification)
    print((B/'verification.json').read_text().strip())

if __name__=='__main__':
    main()
