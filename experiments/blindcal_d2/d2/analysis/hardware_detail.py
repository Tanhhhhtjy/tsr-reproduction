"""CPU-only descriptive audit. Device readings describe occupancy, never define a lease or science gate."""
from pathlib import Path
import sys,statistics
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *

def lines(p):
    return [json.loads(x) for x in p.read_bytes().splitlines()]

def details():
    clear_devices()
    verify_pin()
    tr=D/'training'
    intro=[read(tr/f'start-{j}.json')for j in range(2)]
    steps=[lines(tr/f'steps-{j}.jsonl')for j in range(2)]
    assert all([x['i']for x in seq]==list(range(1,49))for seq in steps)
    assert all(u['threads']==u['interop']==1 and u['all_inputs_cuda']and u['all_params_cuda'] and u['method']=='AdamW-fused'for u in intro)
    assert all(x['moment_bytes']==100664064 and x['all_states_cuda']for seq in steps for x in seq)
    assert all(u['wall']<seq[0]['wall'] and u['uid']==seq[0]['uid']for u,seq in zip(intro,steps))
    first=max(r['wall'] for r in intro)
    last=min(seq[-1]['wall'] for seq in steps)
    p=D/'devices/compute-occupancy.jsonl'
    snaps=[s for s in lines(p) if first<=s['utc']<=last]
    assert snaps and all(s['stage']=='update' and [r['uuid']for r in s['readings']]==UIDS for s in snaps)
    def describe(seq):
        return dict(n=len(seq),minimum=min(seq),median=statistics.median(seq),mean=statistics.fmean(seq),maximum=max(seq))
    cards=[]
    for j in range(2):
        vals=[s['readings'][j]['gpu_pct']for s in snaps]
        cards.append(dict(uid=UIDS[j],sampled_gpu_pct=describe(vals),n_zero=vals.count(0),n_full=vals.count(100),
            step_s=describe([r['seconds']for r in steps[j]]),
            peak_allocated_GiB=max(r['allocated']for r in steps[j])/2**30,peak_reserved_GiB=max(r['reserved']for r in steps[j])/2**30))
    notes=read(D/'seals/blind-notes.json')
    human=read(PRIV/'selection.json')['human']
    reasons=Counter(notes[k]['reason']for k in human)
    assert Counter(human.values())==Counter(read(D/'seals/training.json')['human'])
    return dict(protocol=pin(),scope='update interval only, later start through earlier step 48, inclusive. NVML utilization sample, not FLOP efficiency.',
        first=first,last=last,sampler_update_interval=idh(snaps),cards=cards,moment_bytes_per_device=100664064,
        overhead_note='NVML v2 at 2s cadence, one Python thread only, starts after grant with both exclusive PIDs',human_blind_field_reasons=reasons)
if __name__=='__main__':
    v=details()
    out=D/'tables'/'hardware_detail.json'
    if '--record' in sys.argv:write(out,v)
    assert read(out)==v
    print(compact(v['cards']))
