"""CPU-only, single-snapshot official evaluator and pre-spend estimator."""
from concurrent.futures import as_completed, ThreadPoolExecutor
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import sys
import time

sys.path.insert(0,str(Path(__file__).resolve().parent))
from pool import W, OLD, RUN, read, put, frozen, j1, near, sha, now
from metrics import row_metrics
import blind

MODEL=blind.FOUR
CAP=15
VOCAB='fb374d419588a4632f3f557e76b4b70aebbca790'
VOCAB_HASH='446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d'
# Keep the first-stage evaluator's checked template, message construction, paired probabilities,
# on-disk raw receipts, token limiter and unknown-charge handling. All output points to this run.
blind.LIMITS={MODEL:16}
blind.TPM={MODEL:400000}
blind.HERE=W
blind.write_once=put
TRIGGER="""CREATE TRIGGER IF NOT EXISTS lc_cap BEFORE INSERT ON attempts
WHEN (SELECT coalesce(sum(usd),0) FROM req) +
     (SELECT coalesce(sum(unknown_usd_bound),0) FROM attempts) + NEW.unknown_usd_bound > 15
BEGIN SELECT RAISE(ABORT, 'STOP: J1-LC authorized $15 envelope'); END"""


def encoder():
    import tiktoken
    dest=W/'resources/tiktoken'/VOCAB
    if not dest.is_file():
        src=OLD/'resources/tiktoken'/VOCAB
        if sha(src)!=VOCAB_HASH:raise ValueError('old token vocabulary hash mismatch')
        dest.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dest)
    if sha(dest)!=VOCAB_HASH:raise ValueError('token vocabulary hash mismatch')
    os.environ['TIKTOKEN_CACHE_DIR']=str(dest.parent)
    return tiktoken.get_encoding('o200k_base')


def payload(q,a,b):
    return dict(model=MODEL,messages=blind.messages(q,a,b),temperature=1,max_tokens=1,logprobs=True,top_logprobs=5)


def key(p):
    return hashlib.sha256(json.dumps(p,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()


def inputs():
    h,pin=frozen();dev=read(W/'dev-precheck.json')
    if not dev['passed'] or dev['holdout_pin']!=pin:raise ValueError('development precheck missing')
    prov=read(W/'j1/provenance.json')
    if prov['pin']!=pin or prov['j1_source']!=sha(OLD/'j1.py') or prov['m1_manifest']!=h['m1_manifest']:raise ValueError('J1 provenance mismatch')
    scores={}
    for r in h['rows']:
        d=read(W/'j1'/f"{r['row']}.json");cs=r['candidates']
        if (d['pin']!=pin or d['row']!=r['row'] or d['default']!=cs[0]['id'] or d['near']!=near(cs)['id'] or
                [e['id'] for e in d['entries']]!=[c['id'] for c in cs] or not all(blind.valid_readout(e) for e in d['entries']) or
                j1.select(d['entries'])['id']!=d['j1']):
            raise ValueError('malformed score '+str(r['row']))
        scores[r['row']]=d
    return h,pin,scores


def budget(h,pin,scores):
    enc=encoder();by_row={};seen=set();upper_tokens=0;upper_orders=0;count_padded=0
    raw_tokens=0
    for r in h['rows']:
        cs=r['candidates'];a=next(c['text'] for c in cs if c['id']==scores[r['row']]['j1'])
        orders=tokens=unique=0
        for c in cs:
            b=c['text']
            if a.strip()==b.strip():continue
            for left,right in [(a,b),(b,a)]:
                p=payload(r['prompt'],left,right)
                counted=sum(len(enc.encode_ordinary(msg['content'])) for msg in p['messages'])
                raw_tokens+=counted
                # Tokenize both actual messages; reserve the verified first-stage 5% and 64-token overhead.
                padded=math.ceil(1.05*counted)+64
                k=key(p);orders+=1;tokens+=padded
                if k not in seen:unique+=1;count_padded+=padded;seen.add(k)
        by_row[r['row']]=dict(m=len(cs),ordered_comparisons=orders,unique_orders=unique,padded_input_tokens=tokens)
        upper_orders+=orders;upper_tokens+=tokens
    return dict(holdout_sha256=pin,model=MODEL,approved_usd=CAP,rate_input_usd_million=2.5,rate_output_usd_million=10,
        no_cache_no_dedup_usd=blind.cost(MODEL,upper_tokens,upper_orders),after_dedup_no_provider_cache_usd=blind.cost(MODEL,count_padded,len(seen)),
        expected_unique_orders=len(seen),nonself_direction_slots=upper_orders,raw_message_content_tokens=raw_tokens,
        conservative_input_tokens_before_dedup=upper_tokens,maximum_output_tokens_per_request=1,
        token_allowance='ceil(1.05 * o200k_base content tokens of both messages) + 64 per order',
        histogram_j1_input_slots=sum(len(r['candidates']) for r in h['rows']),by_row=by_row)


class Official4o(blind.Judge):
    def __init__(self):
        import httpx
        from openai import OpenAI
        envfile=Path.home()/'.cache/tsr-seeta/judge_openai.env'
        if envfile.stat().st_mode & 0o777 != 0o600:raise RuntimeError('official channel file permissions')
        cfg={}
        for line in envfile.read_text().splitlines():
            k,sep,v=line.strip().removeprefix('export ').partition('=')
            if sep and k in ('JUDGE_API_KEY','JUDGE_BASE_URL','OPENAI_ORG_ID','OPENAI_PROJECT_ID','STAGE1_OFFICIAL_PROXY'):
                cfg[k]=v.strip().strip('"').strip("'")
        url='https://api.openai.com/v1';proxy='socks5h://127.0.0.1:28080'
        if not cfg.get('JUDGE_API_KEY') or cfg.get('JUDGE_BASE_URL',url).rstrip('/')!=url or cfg.get('STAGE1_OFFICIAL_PROXY',proxy) not in (proxy,proxy.replace('socks5h','socks5')):
            raise ValueError('official credentials or route invalid')
        self.client=OpenAI(api_key=cfg['JUDGE_API_KEY'],base_url=url,http_client=httpx.Client(proxy=proxy,trust_env=False,timeout=120),
            max_retries=0,organization=cfg.get('OPENAI_ORG_ID'),project=cfg.get('OPENAI_PROJECT_ID'))
        actual=self.client.models.retrieve(MODEL).id
        if actual!=MODEL:raise RuntimeError('official model route unavailable')
        put(W/'logs/route'/f'{time.time_ns()}.json',dict(time=now(),snapshot=actual,proxy=proxy))
        self.open_ledger(W)
        with self.db:self.db.execute(TRIGGER)


def evaluate(h,pin,scores):
    judge=Official4o()
    def work(r):
        d=scores[r['row']];cs=r['candidates'];a=next(c['text'] for c in cs if c['id']==d['j1'])
        weights=[judge.net(MODEL,r['prompt'],a,c['text']) for c in cs]
        rec=row_metrics(r,d,weights)
        put(W/'comparisons'/f"{r['row']}.json",dict(holdout_pin=pin,**rec))
    with ThreadPoolExecutor(16) as ex:
        jobs=[ex.submit(work,r) for r in h['rows']]
        try:
            for f in as_completed(jobs):f.result()
        except BaseException:
            judge.stop.set()
            for f in jobs:f.cancel()
            raise
    s=judge.slots[MODEL]
    put(W/'logs'/f'limiter-{time.time_ns()}.json',dict(peak=s.peak,final_limit=s.limit,TPM=blind.TPM[MODEL],
        peak_reserved_tokens_60s=s.peak_reserved,token_waits=s.token_waits))
    judge.db.close()


if __name__=='__main__':
    h,pin,scores=inputs()
    b=budget(h,pin,scores);put(W/'budget.json',b)
    print(now(),'budget before dedup and provider caching',b['no_cache_no_dedup_usd'],'slots',b['histogram_j1_input_slots'],
          'unique requests',b['expected_unique_orders'],flush=True)
    if b['no_cache_no_dedup_usd']>CAP:raise SystemExit('STOP: projected cost over $15')
    if sys.argv[1]=='official':
        with (W/'evaluator.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            if not (W/'pre-label-lock.json').exists():raise ValueError('need pre-label method lock')
            for name,digest in read(W/'pre-label-lock.json')['files'].items():
                if sha(W/name)!=digest:raise ValueError('pre-label code or holdout changed at '+name)
            evaluate(h,pin,scores)
    elif sys.argv[1]!='budget':raise ValueError('unexpected command')
