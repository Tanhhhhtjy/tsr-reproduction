"""Seal an eligibility plan from a complete set of *real* greedy receipts, after cache replay."""
from core import *
def bind_bank(human,program,*,replay_hash,verified_receipts,split=False):
    blocks=read(DIRECT/'private/blocks.json');pairs=read(VERIFY/'data/train-pairs.json')
    keys={k for p in pairs for k in p['keys']}
    if set(program)!=keys or len(keys)!=2304:raise ValueError('program receipt coverage')
    all_refs={k:r['sha256'] for bank in (human,program) for k,r in bank.items()}
    if len(all_refs)!=12514 or all_refs!=verified_receipts or replay_hash!=fingerprint(verified_receipts):
        raise ValueError('cache replay manifest incomplete')
    h=bind_humans(blocks,human)
    from tokenizers import Tokenizer
    t=Tokenizer.from_file(str(ENG/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'))
    decode=lambda seq:t.decode(seq,skip_special_tokens=False)
    src={r['source']:r for r in read(VERIFY/'data/train-sources.json')}
    bound=[];by_family={};by_style={}
    for p in pairs:
        s=src[p['source']];i=p['variant'];current=s['rows'][i]
        if s['family']!=p['family'] or current['id']!=p['id'] or current['slot']!=p['winner_slot']:raise ValueError('wrong truth binding')
        event=bind_program(p,program,decode,current['value'],s['rows'][1-i]['value']);bound.append(event)
        for key,table in [('family',by_family),('style',by_style)]:
            c=table.setdefault(p[key],Counter());c['eligible' if event['active'] else 'masked']+=1
    kept={r['id'] for r in bound if r['active']}
    anchors=[k for r in read(VERIFY/'checks/open-kl-anchors.json')['rows'] for k in r['directions']]
    if any(not human[k]['record']['coords']['body_end'] for k in anchors):raise ValueError('missing or empty open KL target')
    extra=None
    if split:
        from drift import fallback_anchors
        witness={k for item in read(HOME/'checks/witnesses.json')['drift']['program'] for k in item['keys']}
        extra=fallback_anchors(pairs,kept,program,witness)
    seq=list(schedule(blocks,pairs,kept,h,anchors,extra));co=coefficients(len(kept),split)
    return dict(replay_hash=replay_hash,program=bound,human_active=sorted(h),by_family=by_family,by_style=by_style,schedule=seq,
                schedule_sha256=fingerprint(seq),program_kl_anchors=extra,active_coefficients={k:str(v) for k,v in co.items()})
