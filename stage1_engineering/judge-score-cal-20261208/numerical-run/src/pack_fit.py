from paths import *
from replay_bank import schedule
from core import coefficients
from drift import fallback_anchors
def main(split):
    assert split, "original packed plan is sealed"
    rows=read(RUN/'checks/cache-rows.json');bank=read(RUN/'preflight/eligibility.json')
    pairs=read(V/'data/train-pairs.json');blocks=read(V2/'schedule-mask.json');w=read(SUP/'witnesses.json')
    sources={s['source']:s for s in read(V/'data/train-sources.json')}
    train=RUN/'fit-inputs';train.mkdir(exist_ok=True);specs={};records={}
    for k,ref in rows.items():
        rc=read(RUN/'raw'/ref['stage']/ref['group']/k/'receipt.json')
        assert rc['sha256']==ref['receipt']
        rec=rc['record'];specs[k]=dict(package=ref['package'],ids=rec['ids'],stop=rec['stop'],coords=rec['coords'],rowfile=str(RUN/'raw'/ref['stage']/ref['group']/k/'score.safetensors') if rec['score_row'] else None)
        if len(k)==64:records[k]=rc
    drift=w['drift']['human']+w['drift']['program']
    for p in drift:
        if p['kind']=='program':
            v=sources[p['source']]['rows'];p.update(gold=v[p['variant']]['value'],foil=v[1-p['variant']]['value'])
    extra=None
    keep={v['id'] for v in bank['program'] if v['active']}
    if split:
        try:extra=fallback_anchors(pairs,keep,records,{k for r in drift if r['kind']=='program' for k in r['keys']})
        except ValueError as exc:
            if str(exc)!='split branch cannot supply 48 program anchors':raise
            save(train/'split-admission.json',dict(route='STOP_D0_ZERO_FIT',reason=str(exc)))
            return
    out=dict(blocks=schedule(blocks,pairs,keep,set(bank['human_active']),bank['anchors'],extra),
        coefs={k:str(v) for k,v in coefficients(len(keep),split).items()},anchors=bank['anchors'],extra=extra,
        pairs={p['id']:p for p in pairs},rows=specs,drift=drift,replay=w['matched_pairs']['human']+w['matched_pairs']['program'],
        gradient=w['gradient_steps'],dialogue=read(DIRECT/'resume/run/inputs/dialogue.json'))
    assert len(out['dialogue'])==24 and len(drift)==32
    save(train/('split.json' if split else 'original.json'),out)
    if split:save(train/'split-admission.json',dict(route='SPLIT_ANCHORS_READY',count=len(extra),hash=filehash(train/'split.json')))
if __name__=='__main__':main('split' in sys.argv)
