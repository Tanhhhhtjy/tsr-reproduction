"""Reconstruct every published estimate from the actual raw, directional official responses."""
from datetime import datetime
import hashlib
import json
import math
from pathlib import Path
import sqlite3
from statistics import mean
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from pool import W,OLD,PREREG,D2,read,sha,put,lc,now,old_holdout,sampling_frame
from evaluate import MODEL,payload,key,blind,inputs
from metrics import ARMS,SEED,row_metrics,summarize,diagnostics


def check_lineage(h):
    lock=read(W/'pre-label-lock.json')
    if any(sha(W/name)!=digest for name,digest in lock['files'].items()):raise ValueError('pre-label digest changed')
    all_rows,frame,blocked=sampling_frame(old_holdout())
    if frame!=h['frame'] or blocked!=h['excluded']:raise ValueError('native frame/duplicate-text mismatch')
    for r in h['rows']:
        native=all_rows[r['row']]
        if (any(native[k]!=r[k] for k in ('row','prompt','default','rejected')) or lc(native)!=r['candidates']
              or len(native['candidates'])!=r['n_original']):raise ValueError('fixed D2 mismatch on frozen row')
    dev=read(W/'dev-precheck.json')
    for item in dev['rows']:
        path=W/'dev'/f"{item['row']}.json";row=read(path)
        if sha(path)!=item['sha256'] or any(e['repeat']!={k:e[k] for k in ('Z','entropy','prob','expected')} for e in row['entries']):
            raise ValueError('repeat-forward evidence mismatch')
    return dev


def raw_receipts():
    db=sqlite3.connect(f'file:{W}/annotations.sqlite?mode=ro',uri=True)
    if db.execute("SELECT count(*) FROM attempts WHERE unknown_usd_bound>0").fetchone()[0]:raise ValueError('unknown charges outstanding')
    if db.execute("SELECT count(*) FROM req WHERE status!='done'").fetchone()[0]:raise ValueError('unfinished requests outstanding')
    ps={};ids=set();costs=[];n_in=n_cached=n_out=0;digest=hashlib.sha256()
    times=[];started=[];attempt_counts=dict(db.execute('SELECT state,count(*) FROM attempts GROUP BY state'))
    for k,attempt,ledger,charged,at,latency in db.execute(
            """SELECT r.key,a.id,r.body,r.usd,t.at,t.latency FROM req r
               JOIN attempts a ON a.key=r.key JOIN token_window t ON t.attempt=a.id
               WHERE r.status='done' AND a.state='done' ORDER BY r.key,a.id"""):
        dest=W/'requests'/k[:2]/k;rq=(dest/'request.json').read_bytes();rs=(dest/f'{attempt}-response.json').read_bytes()
        request=json.loads(rq);receipt=json.loads(rs);body=json.loads(ledger);response=receipt['response'];rid=receipt['request_id']
        if (key(request)!=k or k in ps or not rid or rid in ids or receipt['http_status']!=200 or body['request_id']!=rid
                or response['id']!=body['completion_id'] or response['model']!=MODEL or request['model']!=MODEL):
            raise ValueError('request/receipt identity failure at '+k)
        usage=response['usage'];p=usage['prompt_tokens'];o=usage['completion_tokens'];c=(usage.get('prompt_tokens_details') or {}).get('cached_tokens',0) or 0
        # Independent arithmetic at the approved snapshot rates. Include input caching only when the provider reports it.
        usd=(2.5*(p-c)+1.25*c+10*o)/1e6
        if (not math.isclose(usd,charged,abs_tol=1e-12) or (p,c,o)!=(body['input'],body['cached_input'],body['output'])):
            raise ValueError('usage mismatch at '+k)
        top=response['choices'][0]['logprobs']['content'][0]['top_logprobs']
        m=math.fsum(math.exp(t['logprob']) for t in top if t['token'].strip()=='m')
        M=math.fsum(math.exp(t['logprob']) for t in top if t['token'].strip()=='M')
        if m+M<=0:raise ValueError('missing m/M probability mass')
        ps[k]=m/(m+M);n_in+=p;n_cached+=c;n_out+=o;costs.append(usd);ids.add(rid)
        digest.update(k.encode()+hashlib.sha256(rq).digest()+hashlib.sha256(rs).digest())
        started.append(at);times.append(at+latency)
    scored_total=math.fsum(costs)
    actual=db.execute("SELECT count(*),sum(usd) FROM req WHERE status='done'").fetchone()
    if len(ps)!=actual[0] or not math.isclose(scored_total,actual[1],abs_tol=1e-9):raise ValueError('scored ledger total mismatch')
    empty_costs=[]
    if db.execute("SELECT count(*) FROM sqlite_master WHERE type='table' AND name='unscored_paid'").fetchone()[0]:
        for attempt,k,rid,i,c,o,usd,state,at,latency in db.execute(
            """SELECT e.attempt,e.key,e.request_id,e.input,e.cached,e.output,e.usd,a.state,t.at,t.latency
               FROM unscored_paid e JOIN attempts a ON a.id=e.attempt JOIN token_window t ON t.attempt=e.attempt ORDER BY e.attempt"""):
            dest=W/'requests'/k[:2]/k
            rq=(dest/'request.json').read_bytes();rs=(dest/f'{attempt}-response.json').read_bytes();rc=json.loads(rs);raw=rc['response']
            ch=raw['choices'][0];u=raw['usage'];cached=(u.get('prompt_tokens_details') or {}).get('cached_tokens') or 0
            independent=(2.5*(i-c)+1.25*c+10*o)/1e6
            if (k not in ps or rid in ids or not rid or rc['request_id']!=rid or key(json.loads(rq))!=k or rc['http_status']!=200
                or raw['model']!=MODEL or ch['finish_reason']!='stop' or ch['message']['content']!='' or ch['message'].get('refusal')
                or ch['logprobs'] is not None or state!='paid_empty_stop' or (i,c,o)!=(u['prompt_tokens'],cached,0)
                or u['completion_tokens']!=0 or not math.isclose(usd,independent,abs_tol=1e-12)):
                raise ValueError('unscored raw receipt reconciliation mismatch')
            ids.add(rid);n_in+=i;n_cached+=c;n_out+=o;empty_costs.append(independent);started.append(at);times.append(at+latency)
            digest.update(k.encode()+hashlib.sha256(rq).digest()+hashlib.sha256(rs).digest())
    db.close();empty_total=math.fsum(empty_costs);total=scored_total+empty_total
    if total>15 or len(empty_costs)!=attempt_counts.get('paid_empty_stop',0):raise ValueError('combined ledger mismatch')
    return ps,dict(receipts=len(ids),valid_scored_receipts=len(ps),paid_empty_stops=len(empty_costs),paid_empty_usd=empty_total,
        unique_request_ids=len(ids),unknown_usd=0,usage_usd=total,
        prompt_tokens=n_in,cached_tokens=n_cached,completion_tokens=n_out,attempts=attempt_counts,
        raw_first_start=datetime.fromtimestamp(min(started)).astimezone().isoformat(),
        raw_last_response=datetime.fromtimestamp(max(times)).astimezone().isoformat(),manifest_sha256=digest.hexdigest())


def main():
    h,pin,scores=inputs();dev=check_lineage(h)
    probabilities,billing=raw_receipts();budget=read(W/'budget.json')
    if billing['valid_scored_receipts']!=budget['expected_unique_orders']:raise ValueError('budget/request set cardinality mismatch')
    used=set();unique_pairs={};rows=[];live_rows=[]
    for r in h['rows']:
        d=scores[r['row']];sel=d['j1'];cs=r['candidates'];a=next(c['text'] for c in cs if c['id']==sel)
        weights=[]
        for c in cs:
            b=c['text']
            if a.strip()==b.strip():
                weights.append(0.);continue
            fk=key(payload(r['prompt'],a,b));rk=key(payload(r['prompt'],b,a));used.update((fk,rk))
            net=probabilities[fk]-probabilities[rk];weights.append(net)
            unique_pairs[tuple(sorted((fk,rk)))]=abs(net)
        result=row_metrics(r,d,weights)
        live=read(W/'comparisons'/f"{r['row']}.json")
        if live.pop('holdout_pin')!=pin:raise ValueError('wrong comparison pin')
        for k in result:
            a,b=result[k],live[k]
            if k=='weights':
                if len(a)!=len(b) or any(abs(u-v)>1e-12 for u,v in zip(a,b)):raise ValueError('directional vector mismatch')
            elif isinstance(a,float):
                if not math.isclose(a,b,abs_tol=1e-12):raise ValueError('per-question metric mismatch '+k)
            elif a!=b:raise ValueError('per-question source mismatch '+k)
        rows.append(result);live_rows.append(live)
    if used!=set(probabilities):raise ValueError('extra or missing charged comparisons')
    table,samples,decision=summarize(rows);live_table,live_samples,live_decision=summarize(live_rows)
    if live_decision!=decision:raise ValueError('raw R2 differs from live decisions')
    for k in table:
        if (table[k]['n']!=live_table[k]['n'] or len(samples[k])!=len(live_samples[k])
                or any(abs(a-b)>1e-12 for a,b in zip(samples[k],live_samples[k]))):raise ValueError('paired bootstrap mismatch '+k)
        for label in ('mean','ci95'):
            x,y=table[k][label],live_table[k][label]
            if x is None and y is None:continue
            if not all(abs(a-b)<=1e-12 for a,b in zip(x if isinstance(x,list) else [x],y if isinstance(y,list) else [y])):
                raise ValueError('raw interval/point mismatch '+k)
    r1=diagnostics(rows,scores)
    r1.update(row_mapping_and_native_d2_verified=True,dev_repeat_identical=dev['identical_repeat'],all_score_rows_revalidated=True,
        status='通过' if r1['Z_below_half']==0 else '复核数字质量尾部',
        external_undecided_unique_pairs=dict(n=len(unique_pairs),count=sum(v<.1 for v in unique_pairs.values()),
                                            rate=mean(v<.1 for v in unique_pairs.values())))
    put(W/'bootstrap.json',dict(seed=SEED,draws=1000,unit='qa2 0-based row',interval='percentile, linear interpolation',
        valid_subset='per contrast, first average all eligible slots within question',metrics=table,samples=samples))
    source=read(W/'j1/provenance.json');limit=read(sorted((W/'logs').glob('limiter-*.json'))[-1])
    attempts=sorted((read(p) for p in (W/'logs/attempts').glob('official-*.json')),key=lambda r:r['start'])
    if not attempts or attempts[-1]['exit']!=0:raise ValueError('official runner incomplete')
    first,last=attempts[0]['start'],attempts[-1]['end']
    elapsed=(datetime.fromisoformat(last)-datetime.fromisoformat(first)).total_seconds()
    integrity=dict(holdout_pin=pin,fixed_D2_sha256=D2,raw_requests_expected=budget['expected_unique_orders'],
        actual_model=MODEL,all_directional_receipts_and_usage_verified=True,verified_rows=len(rows),
        verified_paired_bootstrap_draws_per_metric=1000,verified_metrics=len(table),raw_R2_verified=True,
        raw_root_sha256=billing['manifest_sha256'],unique_request_ids=billing['unique_request_ids'],unknown_usd=billing['unknown_usd'])
    put(W/'cache-integrity.json',integrity)
    result=dict(stage='J1-LC',protocol_sha256=sha(PREREG),run_id=h['run_id'],holdout_pin=pin,model_manifest=h['m1_manifest'],
        native_d2_sha256=D2,qa2_sha256=h['qa2_sha256'],stage1_original_score_caches=h['raw_pool_sha256'],
        candidate_scorer=source,judge=MODEL,limiter=limit,start=first,end=last,external_seconds=elapsed,
        external_active_seconds=sum(t['seconds'] for t in attempts),external_invocations=[{k:t[k] for k in ('start','end','seconds','exit')} for t in attempts],
        budget_usd=15,estimated_before_cache_usd=budget['no_cache_no_dedup_usd'],billed=billing,
        dev_precheck=dev,R1=r1,R2=decision,metrics=table,bootstrap_sha256=sha(W/'bootstrap.json'),
        cache_integrity_sha256=sha(W/'cache-integrity.json'))
    put(W/'results.json',result)
    print(json.dumps(dict(R2=decision,billing=billing,rows=len(rows)),ensure_ascii=False))


if __name__=='__main__':main()
