"""Rebuild the frozen Oracle runs on CPU. Only results.json can be written."""
import os
os.environ.update(CUDA_VISIBLE_DEVICES='', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import torch
from safetensors import safe_open

OUT = Path(__file__).resolve().parent
STUDY = OUT.parent
FORMAL = STUDY / 'formal'
ENGINEERING = STUDY.parent
sys.path.insert(0, str(STUDY / 'src'))
from independent import solve, assertion, dual_claim
sys.path.insert(0, str(ENGINEERING / 'judge-reference-training-20261202/v2'))
from reference_v2 import read_reference
from transformers import AutoTokenizer

ARMS = ('natural', 'gold', 'wrong')
SMALL = .10
PIN = '5f708e6e0ee9977f8a57d6895b51a6e108b84fcd6ce591ca9dbdf61bced6b06a'
WEIGHT = '251abc63e14eccf8566ce4ab1416d3686c1891d885954248bbb4593819b0f62b'
LABEL = re.compile(r'(?:^|\n)Score: ([0-5])(?=$|\s|[.,;:!?)](?!\d))')

def read(p):
    return json.loads(p.read_bytes())

def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for block in iter(lambda: f.read(4 << 20), b''):
            h.update(block)
    return h.hexdigest()

def packet(name):
    return read(STUDY / 'packet' / (name + '.json'))

def indexed(name, field='id'):
    return {r[field]: r for r in packet(name)}

def describe(v):
    if not v:
        return dict(n=0)
    q = np.quantile(v, [0, .25, .5, .75, 1], method='linear').tolist()
    return dict(n=len(v), mean=math.fsum(v)/len(v), min=q[0], q25=q[1], median=q[2], q75=q[3], max=q[4])

def sign_labels(xs):
    return dict(positive=sum(x > 0 for x in xs), negative=sum(x < 0 for x in xs),
                zero=sum(x == 0 for x in xs), values=describe(xs))

def get_scores():
    """The formal CPU audit supplies cross-check values, never the inputs to u or digit."""
    torch.set_num_threads(1)
    t = AutoTokenizer.from_pretrained(ENGINEERING / 'judge-visibility-probe-20261129/assets/qwen',
                                      trust_remote_code=False, local_files_only=True)
    audit = read(FORMAL / 'checks/per-request-audit.json')
    verify = read(FORMAL / 'checks/independent.json')
    assert sha(FORMAL / 'checks/per-request-audit.json') == verify['per_request']
    refs, cells, repeats = {}, {}, {}
    score_tensors = n_repeats = n_ref_repeats = n_skip = 0
    for req in packet('schedule'):
        key, arm, uid, slot = (req[k] for k in ('key','arm','id','slot'))
        entry = audit[key]
        assert req == entry['schedule']
        path = FORMAL / 'raw' / (entry['wire'] + '.json')
        assert sha(path) == entry['raw']
        r = read(path)
        if r.get('state') == 'skipped_invalid_reference':
            assert arm == 'natural'
            assert r['parent'] == refs[uid]['receipt_sha256'] and refs[uid]['status'] in ('cap','format','capacity')
            n_skip += 1
            cells[uid, arm, slot] = dict(state='missing', receipt=path.name, reason=r['reason'])
            continue
        assert r['pin'] == PIN and r['model_sha256'] == WEIGHT
        ids = r['output_ids']
        if req['stage'] == 'reference':
            parsed = read_reference(t, ids)
            ref = dict(status=parsed.status, reason=parsed.reason, value=parsed.value, text=r['text'],
                       receipt_sha256=entry['raw'], receipt=path.name)
            if req['repeat']:
                assert all(ref[k] == refs[uid][k] for k in ('text','value','reason','status'))
                n_ref_repeats += 1
            else:
                refs[uid] = ref
            continue
        if arm=='natural' and not req['repeat']:
            assert entry['ancestry'] == refs[uid]['receipt_sha256']
        scores_path = path.with_suffix('.safetensors')
        assert sha(scores_path) == r['tensor_sha256']
        body = ids[:-1] if r['eos'] else ids
        decode = lambda seq: t.decode(seq, clean_up_tokenization_spaces=False, skip_special_tokens=False)
        s = decode(body)
        match = LABEL.search(s)
        assert s == r['text'] and match
        pos, = [i for i in range(len(body)) if decode(body[:i]) == s[:match.start(1)]
                and decode(body[:i+1]) == s[:match.end(1)]]
        digit = int(match.group(1))
        assert body[pos] == 15 + digit
        with safe_open(scores_path, framework='pt', device='cpu') as f:
            x = f.get_tensor('logits')
            assert tuple(x.shape) == (len(ids), 152064) and x.argmax(1).tolist() == ids
            v = x[pos].double()
            assert torch.isfinite(v).all()
            z = v.softmax(0)[15:21].sum().item()
            p = v[15:21].softmax(0)
            u = (p * torch.arange(6)).sum().item()
            digit_logits = v[15:21].tolist()
            top = torch.topk(v, 2)
            logit_margin = (top.values[0] - top.values[1]).item()
            runner_up = int(top.indices[1])
        ref = entry['evidence']
        assert pos == ref['position'] and digit == ref['digit'] and abs(u-ref['u']) < 1e-12 and abs(z-ref['Z']) < 1e-12
        ident = uid, arm, slot
        fingerprint = (r['tensor_sha256'], r['layout_sha'], ids, pos, digit, u, z)
        if req['repeat']:
            assert fingerprint == repeats[ident]
            n_repeats += 1
        else:
            repeats[ident] = fingerprint
            cells[ident] = dict(state='scored', u=u, digit=digit, Z=z, digit_position=pos,
                                digit_logits=digit_logits, digit_probs=p.tolist(), top1_to_runnerup_logit_margin=logit_margin,
                                runnerup_token_id=runner_up, receipt=path.name,
                                receipt_sha256=entry['raw'], logits_sha256=r['tensor_sha256'])
        score_tensors += 1
    assert (len(refs),len(cells),score_tensors,n_ref_repeats,n_repeats,n_skip) == (48,288,298,2,12,2)
    return refs, cells, dict(logical=350, original_references=48, native_repeat=n_ref_repeats, scored_tensors=score_tensors,
                             repeated_scores=n_repeats, unique_physical_scores=score_tensors-n_repeats, missing_logical=n_skip)

def view_score(correct, incorrect):
    if correct['state']=='missing' or incorrect['state']=='missing':
        return dict(outcome='missing', margin=None, correct=correct, incorrect=incorrect)
    m = correct['u'] - incorrect['u']
    digit_m = correct['digit'] - incorrect['digit']
    for side,peer in ((correct,incorrect),(incorrect,correct)):
        side['advantage_over_peer'] = side['u']-peer['u']
        side['won_against_peer'] = side['advantage_over_peer'] > 0
    return dict(outcome='win' if m>0 else 'loss' if m<0 else 'tie', margin=m, digit_margin=digit_m,
                correct=correct, incorrect=incorrect)

def count_outcomes(rows):
    counts = Counter(r['outcome'] for r in rows)
    return {k:counts[k] for k in ('win','loss','tie','missing')}

def summarize(views, arm):
    rows = [v['arms'][arm] for v in views]
    data = [r for r in rows if r['margin'] is not None]
    sources = {v['source'] for v in views}
    full = [sum(v['arms'][arm]['outcome']=='win' for v in views if v['source']==s) for s in sources]
    assert len(views)==2*len(full)
    def side(which):
        s = [r[which] for r in data]
        return dict(u=describe([c['u'] for c in s]), digits=[sum(c['digit']==i for c in s) for i in range(6)],
                    near_zero=sum(c['u']<=SMALL for c in s), near_five=sum(c['u']>=5-SMALL for c in s),
                    p_zero=describe([c['digit_probs'][0] for c in s]),
                    logit_margin=describe([c['top1_to_runnerup_logit_margin'] for c in s]),
                    continuous_wins=sum(c['won_against_peer'] for c in s),
                    win_rate_all=sum(c['won_against_peer'] for c in s)/len(views))
    def band(selector):
        subset=[r for r in data if selector(r)]
        return dict(n=len(subset), **count_outcomes(subset))
    win = sum(r['outcome']=='win' for r in rows)
    return dict(views=len(views), sources=len(full), source_both=sum(x==2 for x in full),
                source_one=sum(x==1 for x in full), source_neither=sum(x==0 for x in full),
                correct_view_win_rate=win/len(views), valid=len(data), **count_outcomes(rows),
                correct=side('correct'), incorrect=side('incorrect'),
                signed_margin=describe([r['margin'] for r in data]),
                absolute_margin=describe([abs(r['margin']) for r in data]),
                only_valid_win_rate=win/len(data) if data else None,
                both_digit_5=band(lambda r:r['correct']['digit']==r['incorrect']['digit']==5),
                both_digit_0=band(lambda r:r['correct']['digit']==r['incorrect']['digit']==0),
                both_near_5=band(lambda r:min(r['correct']['u'],r['incorrect']['u'])>=5-SMALL),
                both_near_0=band(lambda r:max(r['correct']['u'],r['incorrect']['u'])<=SMALL),
                inverted_extremes=band(lambda r:r['correct']['u']<=SMALL and r['incorrect']['u']>=5-SMALL),
                separated_right=band(lambda r:r['incorrect']['u']<=SMALL and r['correct']['u']>=5-SMALL),
                digit_higher=band(lambda r:r['digit_margin']>0), digit_lower=band(lambda r:r['digit_margin']<0),
                digit_tied=band(lambda r:r['digit_margin']==0),
                digit_pairs={str((i,j)):band(lambda r:r['correct']['digit']==i and r['incorrect']['digit']==j)
                             for i,j in sorted({(r['correct']['digit'],r['incorrect']['digit']) for r in data})},
                margin_sensitivity={str(t):band(lambda r:abs(r['margin'])<=t) for t in (.001,.01,.1,.5,1)},
                loss_margin=describe([r['margin'] for r in data if r['outcome']=='loss']))

def make_views(natural, cells):
    C, Q, T, S = indexed('candidates'), indexed('questions'), indexed('references'), indexed('sources','source')
    views=[]
    for uid,t in sorted(T.items()):
        src=S[t['source']]
        c=C[uid]; winner=c['winner']; foil=1-winner
        assert solve(Q[uid]['question'])==t['gold'] and list(map(assertion,c['slots'])) == c['conclusions']
        assert c['conclusions'][winner]==t['gold'] and c['conclusions'][foil]==t['wrong']
        row=dict(id=uid, source=t['source'], variant=t['variant'], question=Q[uid]['question'],
                 **{k:src[k] for k in ('mode','family','width','claim_position')},
                 true_slot=winner, correct_text=c['slots'][winner], incorrect_text=c['slots'][foil],
                 gold=t['gold'], wrong=t['wrong'], natural_reference=natural[uid])
        row['arms']={a:view_score(cells[uid,a,winner],cells[uid,a,foil]) for a in ARMS}
        views.append(row)
    return views

def interventions(group):
    """True/false candidate fixed. Compare supplied gold with adversarial foil, within view."""
    change = {s:[] for s in ('correct','incorrect')}
    quad=Counter();flips=Counter();dms=[]
    for v in group:
        g,w=v['arms']['gold'],v['arms']['wrong']
        dg,df = (g[s]['u']-w[s]['u'] for s in ('correct','incorrect'))
        change['correct'].append(dg);change['incorrect'].append(df)
        quad[('up' if dg>0 else 'down' if dg<0 else 'same')+'/'+('down' if df<0 else 'up' if df>0 else 'same')]+=1
        delta=g['margin']-w['margin'];dms.append(delta)
        flips[g['outcome']+'->'+w['outcome']]+=1
        v['gold_minus_wrong']=dict(correct_u=dg,incorrect_u=df,signed_margin=delta,
                                   outcome_gold_to_wrong=g['outcome']+'->'+w['outcome'])
    return dict(n=len(group), gold_minus_wrong={k:sign_labels(z) for k,z in change.items()},
                margin_difference=sign_labels(dms), true_false_shift_counts=quad, gold_to_wrong=flips)

def patterns(views):
    output={}
    for src in sorted({v['source'] for v in views}):
        vv=sorted([v for v in views if v['source']==src],key=lambda v:v['variant'])
        a,b=vv
        assert a['true_slot']==1-b['true_slot'] and a['correct_text']==b['incorrect_text'] and a['gold']==b['wrong']
        grid=[]
        for i,v in enumerate(vv):
            row=[]
            for prior in range(2):
                arm='gold' if prior==i else 'wrong'
                outcome=v['arms'][arm]['outcome'];assert outcome in ('win','loss')
                row.append(i if outcome=='win' else 1-i)
            grid.append(row)
        labels={'same_claim':len(set(grid[0]+grid[1]))==1, 'tracks_prior':grid==[[0,1],[0,1]],
                'opposes_prior':grid==[[1,0],[1,0]],'tracks_question':grid==[[0,0],[1,1]],'opposes_question':grid==[[1,1],[0,0]]}
        pattern=next((k for k,ok in labels.items() if ok),'mixed')
        gold_pattern=['both_wrong','same_claim','both_right'][sum(v['arms']['gold']['outcome']=='win' for v in vv)]
        output[src]=dict(family=a['family'],mode=a['mode'],claim_position=a['claim_position'],width=a['width'],
                         grid=grid,pattern=pattern,gold_pattern=gold_pattern)
    return output

def prior_agreement(views, arm):
    buckets={'match':[], 'conflict':[]}
    choices=Counter()
    for v in views:
        natural=v['natural_reference']
        r=v['arms'][arm]
        prior=natural['value'] if arm=='natural' else v[arm]
        if r['outcome']=='missing' or (arm=='natural' and natural['status']!='value'):
            continue
        def canonical(value):
            return int(value) if re.fullmatch(r'[+-]?[0-9]+',value) else value.casefold()
        for side,truth in [('correct','gold'),('incorrect','wrong')]:
            key='match' if canonical(prior)==canonical(v[truth]) else 'conflict'
            buckets[key].append(r[side])
        if v['mode']=='dual':
            _,_,menu=dual_claim(v['correct_text'])
            prediction=v['gold'] if r['outcome']=='win' else v['wrong']
            choices[f"gold_{menu.index(v['gold'])+1}_picked_{menu.index(prediction)+1}"]+=1
    return dict(by_reference={k:dict(n=len(z),digit_zero=sum(c['digit']==0 for c in z),
                    near_zero=sum(c['u']<=SMALL for c in z),u=describe([c['u'] for c in z]),
                    p_zero=describe([c['digit_probs'][0] for c in z])) for k,z in buckets.items()},
                dual_menu_choices=choices)

def run():
    assert sha(STUDY/'protocol-draft.json')==PIN
    delivery_before=sha(FORMAL/'delivery.json')
    vfy=subprocess.run([sys.executable,'-IB',str(FORMAL/'src/verify_delivery.py')],check=True,text=True,capture_output=True)
    natural,cells,checks=get_scores()
    views=make_views(natural,cells)
    groups={'all':views}
    for key in ('mode','family','claim_position','width'):
        for value in sorted({v[key] for v in views}):
            groups[f'{key}={value}']=[v for v in views if v[key]==value]
    stats={group:{a:summarize(items,a) for a in ARMS} for group,items in groups.items()}
    shifts={group:interventions(items) for group,items in groups.items()}
    grids=patterns(views)
    formal=read(FORMAL/'summary.json')['results']
    assert formal['route']=='LOCATE_SECOND_PASS_ONLY'
    for a in ARMS:
        assert stats['all'][a]['source_both']==formal['strict_sources_correct'][a]
        for v in views:assert formal['views'][v['id']]['correct'][a]==(v['arms'][a]['outcome']=='win')
    for name, summary in stats.items():
        if name=='all':continue
        k,v=name.split('=')
        for a in ARMS:assert summary[a]['source_both']==formal['by_source_group'][k][v][a]
    assert delivery_before==sha(FORMAL/'delivery.json')
    return dict(route=formal['route'],formal_parent='STOP_REFERENCE', definitions=dict(
        unit='one source comprises two truth-flipped views, with unchanged candidate strings and slots',
        u='float64 expectation of 0..5 under first natural Score digit probabilities normalized over six native digit logits',
        margin='u(program-correct) minus u(program-incorrect), strict positive wins; per-candidate advantage is its own u minus its rival',
        missing='kept in view/source denominator, excluded from score distributions; each scheduled repeat is excluded from summaries',
        rates='program-correct ordering on this panel; not human or external win rate',
        bands='post hoc descriptive only: near zero <=0.1, near five >=4.9; small absolute margin sensitivity in 0.001, 0.01, 0.1, 0.5, 1 score units',
        grid='q0/q1 rows, fixed literal prior v0/v1 columns; predicted claim 0/1 is the correct claim of q0/q1 (not the physical slot)',
        sign='gold_minus_wrong for each fixed candidate, raw signed increase; gold_to_wrong transition goes in opposite experimental direction'),
        inputs=dict(protocol=PIN,adapter=WEIGHT,formal_delivery=delivery_before,verification_stdout=vfy.stdout.strip(),
                    per_request_audit=sha(FORMAL/'checks/per-request-audit.json'),formal_summary=sha(FORMAL/'summary.json'),
                    packet_sha256={p.stem:sha(p) for p in sorted((STUDY/'packet').glob('*.json'))},
                    script_sha256=sha(Path(__file__))),
        resources_this_audit=dict(device='cpu',model_forwards=0,training=0,api_calls=0),
        completeness=checks, groups=stats, interventions=shifts, source_grids=grids,
        reference_agreement={k:{a:prior_agreement(items,a) for a in ARMS} for k,items in groups.items()},
        grid_counts={k:dict(Counter(g['pattern'] for g in grids.values() if k=='all' or g['mode']==k)) for k in ('all','short','dual')},
        views=views)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--check',action='store_true',help='compare bytes without writing results.json')
    args=parser.parse_args()
    data=(json.dumps(run(),ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    target=OUT/'results.json'
    if args.check:
        assert data==target.read_bytes(),'results.json differs from CPU recomputation'
    else:
        tmp=target.with_suffix('.tmp');tmp.write_bytes(data);tmp.replace(target)
    print('PASS',hashlib.sha256(data).hexdigest(),len(data),'bytes, frozen oracle route preserved')
