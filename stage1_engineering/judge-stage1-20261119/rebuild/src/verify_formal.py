"""Recompute stored paired comparisons from paid receipts without API or model access."""
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys

W = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(W))
from blind import FOUR, MINI, RATES, cost, messages, prob, tournament
from replay import load_frozen, write_once

F = W/'formal'


def request_key(payload):
    encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()
    return hashlib.sha256(encoded).hexdigest()


def main():
    frozen, pin = load_frozen()
    report = json.loads((F/'results.json').read_bytes())
    if pin != report['pin']:
        raise ValueError('result and holdout binding differs')
    db = sqlite3.connect(f'file:{F}/annotations.sqlite?mode=ro', uri=True)
    if db.execute('SELECT count(*) FROM attempts WHERE unknown_usd_bound>0').fetchone()[0]:
        raise ValueError('unknown billed attempts remain')
    indices, used, request_ids = {}, set(), set()
    receipts_digest = hashlib.sha256()
    dollars = 0.
    for key, attempt, ledger_body, usd in db.execute(
            "SELECT r.key,a.id,r.body,r.usd FROM req r JOIN attempts a ON r.key=a.key "
            "WHERE r.status='done' AND a.state='done' ORDER BY r.key,a.id"):
        dest = F/'requests'/key[:2]/key
        raw_request = (dest/'request.json').read_bytes()
        raw_response = (dest/f'{attempt}-response.json').read_bytes()
        request, receipt = json.loads(raw_request), json.loads(raw_response)
        model = request['model']
        response = receipt['response']
        stored = json.loads(ledger_body)
        if (key in indices or request_key(request) != key or model not in RATES or response['model'] != model
                or receipt['http_status'] != 200 or not receipt['request_id']
                or stored['request_id'] != receipt['request_id'] or stored['completion_id'] != response['id']):
            raise ValueError(f'request or receipt identity mismatch at {key}')
        usage = response['usage']
        cached = (usage.get('prompt_tokens_details') or {}).get('cached_tokens') or 0
        expected = cost(model, usage['prompt_tokens']-cached/2, usage['completion_tokens'])
        if not math.isclose(usd,expected,rel_tol=0,abs_tol=1e-12):
            raise ValueError(f'raw usage cost mismatch at {key}')
        top = response['choices'][0]['logprobs']['content'][0]['top_logprobs']
        indices[key] = prob([(t['token'],t['logprob']) for t in top])
        request_ids.add(receipt['request_id'])
        receipts_digest.update(key.encode()+hashlib.sha256(raw_request).digest()+hashlib.sha256(raw_response).digest())
        dollars += expected
    db.close()
    if len(indices) != report['billed']['orders'] or not math.isclose(dollars,report['billed']['usd'],abs_tol=1e-8):
        raise ValueError('verified receipts disagree with reported usage')

    def one(model, q, a, b):
        key = request_key(dict(model=model,messages=messages(q,a,b),temperature=1,
                               max_tokens=1,logprobs=True,top_logprobs=5))
        used.add(key)
        return indices[key]

    def net(model, q, a, b):
        return 0. if a.strip()==b.strip() else one(model,q,a,b)-one(model,q,b,a)

    nref = 0
    for row in frozen['rows']:
        i, q, cs = row['row'], row['prompt'], row['candidates']
        outcome = json.loads((F/'comparisons'/f'{i}.json').read_bytes())
        select = json.loads((F/'j1'/f'{i}.json').read_bytes())
        texts = {c['id']:c['text'] for c in cs}
        chosen, base = texts[select['j1']], texts[row['default']]
        weights = [net(FOUR,q,chosen,c['text']) for c in cs]
        if (outcome['row']!=i or outcome['j1']!=select['j1'] or weights!=outcome['weights']
                or outcome['w_def']!=weights[0]
                or not math.isclose(sum(weights)/len(weights),outcome['w_rand'],abs_tol=1e-14)):
            raise ValueError(f'holdout main contrasts differ at {i}')
        mf = [e for e in select['entries'] if e['id'].startswith('Mf1/')]
        if mf:
            winner = max(mf,key=lambda e:e['expected'])['id']
            if net(FOUR,q,texts[winner],base) != outcome['mf_only']:
                raise ValueError(f'Mf1 contrast differs at {i}')
        if i in frozen['reference']:
            nref += 1
            for name,eligible in [('ref_all',cs),('ref_lc',[c for c in cs if len(c['text'])<=len(base)])]:
                win = tournament(eligible,lambda a,b:net(MINI,q,a,b))
                if win['id']!=outcome[name+'_winner'] or net(FOUR,q,win['text'],base)!=outcome[name]:
                    raise ValueError(f'nested reference contrast differs at {i}')
    if used != set(indices):
        raise ValueError('paid receipts and required directional comparisons differ')
    verified = dict(run_id=report['run_id'], holdout_sha256=pin, rows=len(frozen['rows']),reference_rows=nref,
                    receipts=len(indices), distinct_request_ids=len(request_ids), actual_usage_usd=dollars,
                    ordered_key_request_response_sha256=receipts_digest.hexdigest(),
                    all_directional_comparisons_and_billing_verified=True)
    write_once(F/'cache-integrity.json',verified)
    print(json.dumps(verified))


if __name__=='__main__':
    main()
