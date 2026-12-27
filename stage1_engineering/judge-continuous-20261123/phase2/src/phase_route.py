from route import public, order, length, instrument, concentrated, retention, transfer
def action(s):
    if s.get('shared_blocker'):return ['BLOCK_SHARED',s['shared_blocker']]
    arm='L2'
    while True:
        r=s['arms'].get(arm)
        if r is None:return ['FIT_PUBLIC',arm]
        if r.get('invalid'):return ['GROUP_TECHNICAL_INCOMPLETE',arm+' technical failure; development gate unavailable']
        d=r['dev']
        if instrument(d) and concentrated(d) and 'selective' not in r:return ['MEASURE_SELECTIVE',arm]
        if not public(d):
            if arm=='L2':
                if not length(d):arm='N';continue
                if not order(d):arm='P';continue
                return ['GROUP_MECHANISM_REVIEW','L2 gain or instrument only; fourth fit unspent']
            return ['GROUP_FRONTIER_REVIEW',arm+' failed public gate; fourth slot used']
        if 'retention' not in r:return ['GEN_GUARD',arm]
        g=retention(r['retention'])
        if g=='loss' and arm=='L2':
            if not s.get('repair_parent'):return ['REGISTER_REPAIR',arm]
            assert s['repair_parent']=='L2'
            arm='R';continue
        if g!='pass':return ['GROUP_FRONTIER_REVIEW',arm+' generation '+g]
        if s.get('sealed') is None:return ['SEAL',arm]
        assert s['sealed']==arm
        if 'public_transfer' not in r:return ['PUBLIC_TRANSFER',arm]
        if 'tsr' not in r:return ['TSR_ONCE',arm]
        if 'xfer' not in r:return ['TRANSFER_AUDIT',arm]
        return ['GROUP_PASS_REVIEW' if transfer(r['tsr']) else 'GROUP_TRANSFER_LIMIT',arm]
def guard(s,b):
    act,arm=action(s)
    if act.startswith('GROUP_') or act=='BLOCK_SHARED':return [act,arm]
    if b['api_calls']!=0 or b['gpu_cards']!=1 or b['gpu_hours_used']+b['next_gpu_hours']>40:return ['BLOCK_SHARED','cumulative resource envelope']
    if act=='FIT_PUBLIC' and arm not in s['fits'] and b['fits_started']>=4:return ['BLOCK_SHARED','four cumulative fits used']
    if act=='TSR_ONCE' and b['tsr_openings'] and s.get('opened')!=arm:return ['BLOCK_SHARED','TSR already opened']
    return [act,arm]

