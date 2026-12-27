"""Frozen holdout budget, bounded P-Pair evaluation and prompt-level aggregation."""
import argparse
from collections import deque
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import random
import re
import sqlite3
import time
import threading
from statistics import mean, median
from assets import HERE, DIAG, sha
from replay import REBUILT, load_frozen, write_once
from j1 import select

FOUR='gpt-4o-2024-08-06'
MINI='gpt-4o-mini-2024-07-18'
LIMITS={FOUR:16,MINI:32}
TPM={FOUR:400_000,MINI:1_800_000}
RATES={FOUR:(2.50,10),MINI:(.15,.60)}  # protocol estimate, USD / million tokens
TEMPLATE=HERE/'resources/alpaca_eval_clf.txt'
if sha(TEMPLATE)!='784227e6dc2832fc08c43d2c8ea3a308e7523780187a1aaad2f85e30bac85f62':
    raise ValueError('AlpacaEval 0.6.6 template mismatch')
sysmsg,usermsg=TEMPLATE.read_text().split('<|im_start|>user')
SYS=sysmsg.removeprefix('<|im_start|>system').replace('<|im_end|>','').strip()
USER=usermsg.replace('<|im_end|>','').strip()
def messages(q,a,b):
    mapping={'instruction':q,'output_1':a,'output_2':b}
    return [{'role':'system','content':SYS},{'role':'user','content':re.sub(r'\{(instruction|output_1|output_2)\}',lambda m:mapping[m[1]],USER)}]
def prob(top):
    weights={'m':0.,'M':0.}
    for token,logp in top:
        if token.strip() in weights: weights[token.strip()]+=math.exp(logp)
    if not sum(weights.values()): raise ValueError('no m/M mass in top five')
    return weights['m']/sum(weights.values())
def equal(a,b):
    return bool(len(b)) and 5*abs(len(a)-len(b))<=len(b)
def row_stats(cands,j,w):
    """Entries retain generation multiplicity. Equal-length contrasts need a genuinely different answer."""
    if len(cands)!=len(w) or w[j]!=0 or not all(-1<=v<=1 for v in w): raise ValueError('incomplete comparisons')
    a=cands[j]['text']; lens=[len(c['text']) for c in cands]
    eq=[v for c,v in zip(cands,w) if a.strip()!=c['text'].strip() and equal(a,c['text'])]
    return dict(w_def=w[0],w_rand=mean(w),dl_def=len(a)-lens[0],dl_rand=len(a)-mean(lens),
                w_def_eq=w[0] if equal(a,cands[0]['text']) else None,w_rand_eq=mean(eq) if eq else None,
                n_alt_eq=len(eq))
def interval(xs,draws=1000):
    if not xs:return dict(n=0,mean=None,ci95=None)
    rng=random.Random(20261119)
    res=sorted(mean(rng.choices(xs,k=len(xs))) for _ in range(draws))
    def percentile(p):
        h=p*(len(res)-1); a=int(h); return res[a]+(h-a)*(res[min(a+1,len(res)-1)]-res[a])
    return dict(n=len(xs),mean=mean(xs),ci95=[percentile(.025),percentile(.975)])
def summarize(rows):
    result={k:interval([r[k] for r in rows if r.get(k) is not None]) for k in
        ('w_def','w_rand','dl_def','dl_rand','w_def_eq','w_rand_eq','mf_only','mf_dl','mf_eq',
         'ref_all','ref_all_dl','ref_all_eq','ref_lc','ref_lc_dl','ref_lc_eq')}
    primary=[result['w_def'],result['w_rand']]
    eq=[result['w_def_eq'],result['w_rand_eq']]
    if any(abs(result[k]['mean'])>100 for k in ('dl_def','dl_rand')) or any(v['n'] and v['mean']<0 for v in eq):
        label='length gate failed'
    elif any(v['n']==0 for v in eq):
        label='unresolved'
    elif any(v['ci95'][1]<.08 for v in primary):
        label='minimum dual gain unsupported'
    elif all(v['mean']>=.08 and v['ci95'][0]>0 for v in primary) and all(v['n'] and v['mean']>0 for v in eq):
        label='pass'
    else: label='unresolved'
    return dict(metrics=result,R2=label)
def cost(model,inputs,outputs):
    ri,ro=RATES[model]; return (ri*inputs+ro*outputs)/1e6
def budget(frozen):
    rows=frozen['rows']; ref=set(frozen['reference'])
    # Direct comparisons are all reusable. Source stratum may require one separate 4o pair.
    count4=2*sum(len(r['candidates'])-1 for r in rows)
    extra4=2*sum(sum(c['id'].startswith('Mf1/') for c in r['candidates'])>=2 for r in rows)+4*len(ref)
    mini=0
    for r in rows:
        if r['row'] in ref:
            entries=r['candidates']
            within=sum(len(c['text'])<=len(entries[0]['text']) for c in entries)
            mini+=2*(len(entries)-1 + within-1)
    key=json.loads((DIAG/'out/ours_x4_raw.json').read_text())['usage']
    per=key['in_tok']/key['calls']
    tpm_hours=max((count4+extra4)*(per+1)/TPM[FOUR],mini*(per+1)/TPM[MINI])/60
    return dict(primary_4o_orders_upper=count4,extra_4o_orders_upper=extra4,mini_orders_upper=mini,
                m_by_row={r['row']:len(r['candidates']) for r in rows},usd_ceiling=25,rates_per_million=RATES,
                mean_input_tokens_proxy=per,usd_estimate_before_cache_savings=
                cost(FOUR,(count4+extra4)*per,count4+extra4)+cost(MINI,mini*per,mini),
                concurrency=LIMITS,tpm=TPM,planning_wall_hours=[0.5,1.5],hours_at_tpm_for_estimated_uncached_tokens=tpm_hours,
                hours_at_1s_to_3s_before_cache_or_backoff=[((count4+extra4)/LIMITS[FOUR]+mini/LIMITS[MINI])*x/3600 for x in (1,3)])

class ModelSlots:
    def __init__(self,model,stop,root):
        self.model=model; self.limit=LIMITS[model]; self.active=0; self.peak=0
        self.condition=threading.Condition(); self.resume_at=0.; self.stop=stop; self.root=root
        self.tokens=deque();self.long_calls=deque(maxlen=4);self.token_waits=0;self.peak_reserved=0

    def restore(self,starts):
        self.tokens.extend((float(t),int(n)) for t,n in starts)

    @contextmanager
    def acquire(self,n_tokens=1):
        if not 0<n_tokens<=TPM[self.model]:raise ValueError('single request exceeds model TPM')
        with self.condition:
            while True:
                if self.stop.is_set():raise RuntimeError('official queue paused')
                now=time.time()
                while self.tokens and self.tokens[0][0]<=now-60:self.tokens.popleft()
                total=sum(n for t,n in self.tokens)
                if total+n_tokens<=TPM[self.model] and self.active<self.limit and time.monotonic()>=self.resume_at:break
                if total+n_tokens>TPM[self.model]:self.token_waits+=1
                self.condition.wait(timeout=.5)
            self.tokens.append((now,n_tokens));self.peak_reserved=max(self.peak_reserved,total+n_tokens)
            self.active+=1;self.peak=max(self.peak,self.active)
        try:yield now
        finally:
            with self.condition:
                self.active-=1;self.condition.notify_all()

    def throttle(self,retry,seconds,status,code,reason='provider_rate_or_quota'):
        with self.condition:
            prior=self.limit;self.limit=LIMITS[self.model]//2
            wait=max(seconds,min(60,2**(retry+1))) if reason=='provider_rate_or_quota' else 0
            self.resume_at=max(self.resume_at,time.monotonic()+wait)
            write_once(self.root/'rate-events'/f'{time.time_ns()}-{self.model}.json',
                dict(model=self.model,prior=prior,limit=self.limit,reason=reason,delay_s=wait,http_status=status,provider_code=code))
            self.condition.notify_all()

    def observe(self,n_tokens,elapsed):
        if n_tokens<2000:return
        with self.condition:
            self.long_calls.append((elapsed,n_tokens/max(elapsed,.001)))
            slow=elapsed>30 or (len(self.long_calls)==4 and median(x[0] for x in self.long_calls)>10.4 and median(x[1] for x in self.long_calls)<200)
            if slow and self.limit>LIMITS[self.model]//2:self.throttle(0,0,None,None,'long_prompt_throughput')

class Judge:
    def __init__(self):
        import httpx
        from openai import OpenAI
        # Explicit official route. No fallback to default environment keys/providers.
        cfg={}
        path=Path(os.getenv('STAGE1_JUDGE_ENV',str(Path.home()/'.cache/tsr-seeta/judge_openai.env')))
        if path.is_file() and path.stat().st_mode & 0o777 == 0o600:
            for line in path.read_text().splitlines():
                k,sep,v=line.strip().removeprefix('export ').partition('=')
                if sep and k in ('JUDGE_API_KEY','JUDGE_BASE_URL','OPENAI_ORG_ID','OPENAI_PROJECT_ID','STAGE1_OFFICIAL_PROXY'): cfg[k]=v.strip().strip('"').strip("'")
        key=cfg.get('JUDGE_API_KEY')
        if not key: raise RuntimeError('official judge credentials unavailable')
        if cfg.get('JUDGE_BASE_URL','https://api.openai.com/v1').rstrip('/')!='https://api.openai.com/v1':
            raise ValueError('check configured official base URL')
        proxy='socks5h://127.0.0.1:28080'
        if cfg.get('STAGE1_OFFICIAL_PROXY',proxy) not in (proxy,proxy.replace('socks5h','socks5')):
            raise ValueError('unexpected official proxy')
        client=httpx.Client(proxy=proxy,trust_env=False,timeout=120.)
        self.client=OpenAI(api_key=key,base_url='https://api.openai.com/v1',http_client=client,max_retries=0,
            organization=cfg.get('OPENAI_ORG_ID'),project=cfg.get('OPENAI_PROJECT_ID'))
        route={}
        for model in (FOUR,MINI):
            route[model]=self.client.models.retrieve(model).id
            if route[model]!=model:raise RuntimeError('snapshot unavailable')
        write_once(HERE/'formal/route'/(str(time.time_ns())+'.json'),dict(proxy=proxy,snapshots=route))
        self.open_ledger(HERE/'formal')

    def open_ledger(self,root):
        self.root=root;self.stop=threading.Event();self.lock=threading.RLock();self.key_locks={}
        self.slots={m:ModelSlots(m,self.stop,root) for m in LIMITS}
        self.db=sqlite3.connect(root/'annotations.sqlite',check_same_thread=False,timeout=30)
        self.db.execute('CREATE TABLE IF NOT EXISTS req (key TEXT PRIMARY KEY, status TEXT, body TEXT, usd REAL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS attempts (id INTEGER PRIMARY KEY,key TEXT,state TEXT,receipt TEXT,unknown_usd_bound REAL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS token_window (attempt INTEGER PRIMARY KEY,model TEXT,at REAL,tokens INTEGER,actual INTEGER,latency REAL)')
        import tiktoken
        url='https://openaipublic.blob.core.windows.net/encodings/o200k_base.tiktoken'
        vocab=HERE/'resources/tiktoken'/hashlib.sha1(url.encode()).hexdigest()
        if sha(vocab)!='446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d':raise ValueError('o200k token vocabulary mismatch')
        os.environ['TIKTOKEN_CACHE_DIR']=str(vocab.parent)
        self.encoder=tiktoken.get_encoding('o200k_base')
        for model,slots in self.slots.items():
            slots.restore(self.db.execute('SELECT at,max(tokens,coalesce(actual,0)) FROM token_window WHERE model=? AND at>? ORDER BY at',(model,time.time()-60)))
            if any(e['model']==model for e in (json.loads(p.read_bytes()) for p in (root/'rate-events').glob('*.json'))):slots.limit=LIMITS[model]//2
        for attempt,k in self.db.execute('SELECT id,key FROM attempts WHERE unknown_usd_bound>0').fetchall():
            dest=root/'requests'/k[:2]/k; response=dest/f'{attempt}-response.json';error=dest/f'{attempt}-error.json'
            if response.is_file():
                self.finish(k,attempt,json.loads((dest/'request.json').read_bytes())['model'],json.loads(response.read_bytes()))
            elif error.is_file() and json.loads(error.read_bytes())['http_status'] in (400,401,402,403,404,429):
                with self.db:self.db.execute("UPDATE attempts SET state='failed',unknown_usd_bound=0 WHERE id=?",(attempt,))
            else:
                self.db.close()
                raise RuntimeError(f'unknown charge, official receipt required before retry: {k} attempt {attempt}')

    def finish(self,k,attempt,model,receipt):
        raw=receipt['response']; usage=raw['usage']
        top=[(t['token'],t['logprob']) for t in raw['choices'][0]['logprobs']['content'][0]['top_logprobs']]
        cached=(usage.get('prompt_tokens_details') or {}).get('cached_tokens',0) or 0
        body=dict(top=top,model=raw['model'],completion_id=raw['id'],request_id=receipt['request_id'],
            input=usage['prompt_tokens'],cached_input=cached,output=usage['completion_tokens'])
        billed=cost(model,body['input']-cached/2,body['output'])
        with self.lock,self.db:
            self.db.execute("UPDATE req SET status='done',body=?,usd=? WHERE key=?",(json.dumps(body),billed,k))
            self.db.execute("UPDATE attempts SET state='done',receipt=?,unknown_usd_bound=0 WHERE id=?",(body['request_id'],attempt))
            self.db.execute('UPDATE token_window SET actual=?,latency=? WHERE attempt=?',(body['input']+body['output'],receipt.get('elapsed_seconds'),attempt))
        if body['model']!=model:raise RuntimeError('returned model mismatch')
        if not body['request_id']:raise RuntimeError(f'charged response missing x-request-id; reconcile receipt {k}/{attempt} before resuming')
        return prob(top)

    def one(self,model,q,a,b):
        msg=messages(q,a,b)
        payload=dict(model=model,messages=msg,temperature=1,max_tokens=1,logprobs=True,top_logprobs=5)
        k=hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        with self.lock:key_lock=self.key_locks.setdefault(k,threading.Lock())
        with key_lock:
            try:return self.cached_or_submit(k,model,msg,payload)
            except Exception:
                self.stop.set();raise

    def cached_or_submit(self,k,model,msg,payload):
        with self.lock:hit=self.db.execute('SELECT status,body FROM req WHERE key=?',(k,)).fetchone()
        if hit and hit[0]=='done':
            body=json.loads(hit[1])
            if body['model']!=model:raise RuntimeError('cached provider model mismatch')
            if not body['request_id']:raise RuntimeError(f'charged response missing x-request-id; reconcile stored receipt {k} before resuming')
            return prob(body['top'])
        # UTF-8 bytes bound text tokens conservatively; include message overhead.
        est=cost(model,128+sum(len(x['content'].encode()) for x in msg),1)
        encoded=sum(len(self.encoder.encode_ordinary(x['content'])) for x in msg)
        allowance=math.ceil(1.05*encoded)+64+payload['max_tokens']
        dest=self.root/'requests'/k[:2]/k
        write_once(dest/'request.json',payload)
        for retry in range(6):
            with self.slots[model].acquire(allowance) as at:
                with self.lock,self.db:
                    spent=self.db.execute('SELECT coalesce(sum(usd),0) FROM req').fetchone()[0]
                    reserved=self.db.execute('SELECT coalesce(sum(unknown_usd_bound),0) FROM attempts').fetchone()[0]
                    if spent+reserved+est>25:raise RuntimeError('approved estimated envelope exhausted')
                    self.db.execute("INSERT OR IGNORE INTO req VALUES (?,'pending',NULL,0)",(k,))
                    attempt=self.db.execute("INSERT INTO attempts(key,state,unknown_usd_bound) VALUES (?,'sent',?)",(k,est)).lastrowid
                    self.db.execute('INSERT INTO token_window(attempt,model,at,tokens) VALUES (?,?,?,?)',(attempt,model,at,allowance))
                started=time.monotonic()
                try:
                    response=self.client.chat.completions.with_raw_response.create(**payload).http_response
                except Exception as exc:
                    status=getattr(exc,'status_code',None);code=getattr(exc,'code',None)
                    receipt=dict(error_type=type(exc).__name__,http_status=status,provider_code=code,request_id=getattr(exc,'request_id',None))
                    write_once(dest/f'{attempt}-error.json',receipt)
                    with self.lock,self.db:
                        self.db.execute('UPDATE attempts SET state=?,receipt=?,unknown_usd_bound=? WHERE id=?',
                            ('failed',json.dumps(receipt),0 if status in (400,401,402,403,404,429) else est,attempt))
                    quota=code in ('insufficient_quota','billing_hard_limit_reached','quota_exceeded')
                    if status==429 or quota:
                        headers=getattr(getattr(exc,'response',None),'headers',{})
                        try:wait=float(headers.get('retry-after',0))
                        except (ValueError,TypeError):wait=0
                        self.slots[model].throttle(retry,wait,status,code)
                        if (not quota or retry==0) and status in (400,402,403,429) and retry<5:continue
                    raise RuntimeError(f'official response unavailable: {status}, receipt {k}/{attempt}') from None
                elapsed=time.monotonic()-started
                receipt=dict(http_status=response.status_code,request_id=response.headers.get('x-request-id'),response=response.json(),elapsed_seconds=elapsed)
                write_once(dest/f'{attempt}-response.json',receipt)
                win=self.finish(k,attempt,model,receipt)
                usage=receipt['response']['usage'];actual=usage['prompt_tokens']+usage['completion_tokens']
                if actual>allowance:
                    with self.slots[model].condition:
                        self.slots[model].tokens.append((time.time(),actual-allowance))
                        self.slots[model].throttle(0,0,None,None,'token_estimate_underflow')
                self.slots[model].observe(usage['prompt_tokens'],elapsed)
                return win
        raise RuntimeError('rate limit retries exhausted')
    def net(self,model,q,a,b):
        if a.strip()==b.strip():return 0.
        return self.one(model,q,a,b)-self.one(model,q,b,a)
def tournament(entries,net):
    bracket=list(entries)
    while len(bracket)>1:
        out=[]
        for a,b in zip(bracket[::2],bracket[1::2]):
            out.append(a if net(a['text'],b['text'])>=0 else b)
        if len(bracket)%2:out.append(bracket[-1])
        bracket=out
    return bracket[0]
def valid_readout(e):
    ps=e['prob']
    return (e['digit_ids']==[16,17,18,19,20] and 0<e['Z']<=1+1e-12 and len(ps)==5
            and all(0<=v<=1 for v in ps) and abs(sum(ps)-1)<1e-9
            and abs(e['expected']-sum(k*v for k,v in enumerate(ps,1)))<1e-9
            and math.isfinite(e['entropy']))

def evaluate(frozen,pin):
    if frozen['version']==REBUILT:
        health=json.loads((HERE/'formal/dev-precheck.json').read_bytes())
        if not health['passed'] or health['run_id']!=frozen['rebuild']['run_id'] or health['j1_source']!=sha(HERE/'j1.py'):
            raise ValueError('rebuilt development forward preflight missing or stale')
    root=HERE/'formal/j1'; ref=set(frozen['reference'])
    p=json.loads((root/'provenance.json').read_bytes())
    if p['pin']!=pin or p['j1_source']!=sha(HERE/'j1.py'):raise ValueError('wrong score provenance')
    # Fully validate every score row before the first paid call.
    scores={}
    for r in frozen['rows']:
        d=json.loads((root/(str(r['row'])+'.json')).read_bytes()); entries=d['entries']
        if (d['pin']!=pin or d['row']!=r['row'] or d['default']!=r['default'] or
            [c['id'] for c in entries]!=[c['id'] for c in r['candidates']] or
            not all(valid_readout(c) for c in entries) or select(entries)['id']!=d['j1']):
            raise ValueError('bad score row')
        scores[r['row']]=d
    judge=Judge(); result=[];started=time.time()
    def primary(r):
        q=r['prompt']; cs=r['candidates']; d=scores[r['row']]; ids=[c['id'] for c in cs]
        j=ids.index(d['j1']); a=cs[j]['text']; base=cs[0]['text']
        w=[judge.net(FOUR,q,a,c['text']) for c in cs]
        s=dict(row=r['row'],j1=d['j1'],weights=w,**row_stats(cs,j,w))
        mf=[e for e in d['entries'] if e['id'].startswith('Mf1/')]
        if mf:
            winner=select(mf)['id']; winner_text=cs[ids.index(winner)]['text']
            s['mf_only']=judge.net(FOUR,q,winner_text,base)
            s['mf_dl']=len(winner_text)-len(base)
            s['mf_eq']=s['mf_only'] if equal(winner_text,base) else None
        return s
    def reference(r):
        q=r['prompt'];cs=r['candidates'];base=cs[0]['text'];s={}
        for name,subset in [('ref_all',cs),('ref_lc',[c for c in cs if len(c['text'])<=len(base)])]:
            win=tournament(subset,lambda x,y:judge.net(MINI,q,x,y))
            s[name]=judge.net(FOUR,q,win['text'],base);s[name+'_winner']=win['id']
            s[name+'_dl']=len(win['text'])-len(base)
            s[name+'_eq']=s[name] if equal(win['text'],base) else None
        return s
    with ThreadPoolExecutor(LIMITS[FOUR]) as main_pool,ThreadPoolExecutor(LIMITS[MINI]) as ref_pool:
        jobs={main_pool.submit(primary,r):(r['row'],'main') for r in frozen['rows']}
        jobs.update({ref_pool.submit(reference,r):(r['row'],'ref') for r in frozen['rows'] if r['row'] in ref})
        parts={}
        try:
            for f in as_completed(jobs):
                i,kind=jobs[f];part=parts.setdefault(i,{})
                part[kind]=f.result()
                if 'main' in part and (i not in ref or 'ref' in part):
                    write_once(HERE/'formal/comparisons'/(str(i)+'.json'),{**part['main'],**part.get('ref',{})})
        except BaseException:
            judge.stop.set()
            for f in jobs:f.cancel()
            raise
    result=[{**parts[r['row']]['main'],**parts[r['row']].get('ref',{})} for r in frozen['rows']]
    summary=summarize(result)
    entries=[entry for d in scores.values() for entry in d['entries']]
    summary['R1']=dict(n_retained=frozen['n_retained'],R_keep=frozen['n_retained']/5000,
        holdout=len(result),mean_Z=mean(e['Z'] for e in entries),mean_entropy=mean(e['entropy'] for e in entries),
        locked_5=mean(e['prob'][4]>.99 for e in entries),replaced=mean(d['j1']!=d['default'] for d in scores.values()),
        future=mean(d['j1'].startswith('Mf1/') for d in scores.values()),
        exact_top_ties=mean(sum(e['expected']==select(d['entries'])['expected'] for e in d['entries'])>1 for d in scores.values()))
    summary['R1_check']=dict(fixed_D2_sha256=frozen['d2_sha256'],validated_candidate_count=len(entries),
        retained_rejected_match_verified_D2=True,min_Z=min(e['Z'] for e in entries),median_Z=median(e['Z'] for e in entries),
        status='行号、固定 D2 与五档概率格式已核验',Z_below_one_half=sum(e['Z']<=.5 for e in entries))
    summary['R1_Default']=dict(n_retained=frozen['n_retained'],R_keep=frozen['n_retained']/5000,
        holdout=len(result),replaced=0.,future=mean(d['default'].startswith('Mf1/') for d in scores.values()),
        discrete_top_ties=mean(len(r['candidates'])>1 for r in frozen['rows']))
    mf_entries=[e for e in entries if e['id'].startswith('Mf1/')]
    mf_rows=[[e for e in d['entries'] if e['id'].startswith('Mf1/')] for d in scores.values()]
    mf_rows=[group for group in mf_rows if group]
    if mf_entries:
        summary['R1_Mf_only']=dict(n_applicable=len(mf_rows),mean_Z=mean(e['Z'] for e in mf_entries),
            mean_entropy=mean(e['entropy'] for e in mf_entries),locked_5=mean(e['prob'][4]>.99 for e in mf_entries),
            replaced=mean(select(group)['id']!=group[0]['id'] for group in mf_rows),
            exact_top_ties=mean(sum(e['expected']==select(group)['expected'] for e in group)>1 for group in mf_rows))
    summary['billed']=dict(zip(('orders','usd'),judge.db.execute("SELECT count(*),sum(usd) FROM req WHERE status='done'").fetchone()))
    summary['billed']['unknown_usd_upper']=judge.db.execute('SELECT coalesce(sum(unknown_usd_bound),0) FROM attempts').fetchone()[0]
    ledger={m:dict(requests=0,input_tokens=0,cached_input_tokens=0,output_tokens=0,usd=0.) for m in LIMITS}
    for body,usd in judge.db.execute("SELECT body,usd FROM req WHERE status='done' ORDER BY key"):
        body=json.loads(body);usage=ledger[body['model']]
        usage['requests']+=1;usage['input_tokens']+=body['input'];usage['cached_input_tokens']+=body['cached_input']
        usage['output_tokens']+=body['output'];usage['usd']+=usd
    summary['billed']['by_model']=ledger
    summary['lineage']=dict(qa2_sha256=frozen['qa_sha256'],d2_sha256=frozen['d2_sha256'],
        original_score_caches=frozen['cache_hashes'],j1_weights=p['weights'],j1_source=p['j1_source'],
        official_rubric_source=p['prompt_source'],external_template_sha256=sha(TEMPLATE))
    if frozen['version']==REBUILT:
        base=json.loads((HERE/'rebuild/base-verification.json').read_bytes())
        data=json.loads((HERE/'rebuild/data-verification.json').read_bytes())
        source=json.loads((HERE/'rebuild/provenance-comparison.json').read_bytes())
        summary['lineage'].update(base_revision=base['official_revision'],input_revision=data['upstream_commit'],
            native_archive=source['archive'],native_run_plan_sha256=source['run_plan_sha256'],
            comparison_only_merge=source['merge_commit'],
            m1_manifest=frozen['rebuild']['m1_manifest'],model_manifest_sha256=sha(HERE/'rebuild/base-verification.json'),
            input_manifest_sha256=sha(HERE/'rebuild/data-verification.json'))
    summary.update(version=frozen['version'],run_id=frozen.get('rebuild',{}).get('run_id'),bootstrap=dict(seed=20261119,draws=1000,unit='qa2 row',interval='percentile 95%'),rates_per_million=RATES)
    summary['concurrency']={m:dict(configured=LIMITS[m],peak=slot.peak,final=slot.limit,tpm=TPM[m],
                             max_reserved_60s=slot.peak_reserved,token_waits=slot.token_waits) for m,slot in judge.slots.items()}
    summary['pin']=pin
    results_file=HERE/'formal/results.json'
    if not results_file.exists():
        summary['successful_invocation_seconds']=time.time()-started;write_once(results_file,summary)
    else:
        old=json.loads(results_file.read_bytes())
        if any(old[k]!=v for k,v in summary.items() if k!='concurrency'):raise ValueError('result changed on resume')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['budget','execute'])
    a=p.parse_args(); d,pin=load_frozen()
    estimate=budget(d);estimate['holdout_sha256']=pin;write_once(HERE/'formal/budget.json',estimate)
    print('USD estimate:',estimate['usd_estimate_before_cache_savings'],flush=True)
    if estimate['usd_estimate_before_cache_savings']>25:raise SystemExit('STOP: projected cost exceeds $25')
    if a.action=='execute':
        with (HERE/'formal/evaluator.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            evaluate(d,pin)
