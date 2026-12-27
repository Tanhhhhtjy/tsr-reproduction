"""CPU-only independent bindings and integer gates. Read only declared inputs; no model import."""
from pathlib import Path
import sys,collections,os,hashlib,json,concurrent.futures,math
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
def main():
    assert os.environ['CUDA_VISIBLE_DEVICES']==''
    prot=load(R/'protocol-draft.json')
    for n,hh in prot['static_bindings'].items():assert sha(R/n)==hh,n
    def confirm(entry):
        p,hh=entry;assert sha(Path(p))==hh,p
    orig=load(E/'pins.json')
    with concurrent.futures.ThreadPoolExecutor(4) as ex:list(ex.map(confirm,orig.items()))
    assert 'hh400' not in str(list(orig)).lower() and all('/judge_openai' not in k for k in orig)
    slots=load(SINGLE/'amended/audit/masked-schedule.json');w=load(ENG/'judge-continuous-20261123/phase2/checks/weights.json')['rows'];layouts=load(E/'training-layouts.json');digests={(r['row'],r['slot']):r for r in layouts}
    expected_safe=[];exc=set();shapes=[]
    for i,b in enumerate(slots):
        assert b['step']==i+1 and b['denominator']==len(b['pairs'])==4
        for j,v in enumerate(b['pairs']):
            k=i*4+j;row=v['row'];assert k==v['position'] and [w[k]['num'],w[k]['den']]==v['weight'] and w[k]['row']==row
            if not v['mask']:exc.add(row);continue
            expected_safe.append(row)
            for z in (0,1):
                e=digests[row,z];assert e['position']==k
                shapes.append((row,z,e['physical']))
    assert exc==set(prot['inputs']['train']['safety_exclusions']) and len(set(expected_safe))==5105 and len(shapes)==len(digests)==10210
    long={(i,s,n) for i,s,n in shapes if n+80>4096}
    assert long=={(x['row'],x['slot'],x['physical']) for x in load(E/'layout-exceptions.json')} and len(long)==6 and len({i for i,s,n in long})==4
    assert max(n for _,_,n in shapes)==5701 and max(n for _,_,n in shapes)+80<=8192
    assert math.ceil(5105*95/100)==prot['prefix_cache']['preflight_gate']['minimum_complete_pairs']==4850
    replays=load(E/'replay-index.json');rs=load(E/'replay-schedule.json');keys={z['key'] for z in replays}
    regen=[k for c in range(12) for k in sorted(keys,key=lambda key:(hashlib.sha256(('20261130|Qwen-KL|%d|%s'%(c,key)).encode()).digest(),key))][:1277]
    assert regen==[z['key'] for z in rs] and [(b['step'],b['replay_position']) for b in slots]==[(b['step'],b['legacy_replay_position']) for b in rs]
    assert len(replays)==len(keys)==112 and sum(x['native_eos'] for x in replays)==109
    pub=prot['measurement']['public'];pp=prot['measurement']['pool'];assert pub['counts_min']==dict(anchor=4,short=65,near=49,long=146) and pub['strict_order_pairs_min']==232 and pub['instrument']['public_valid_min']==551
    assert (pp['instrument']['minimum_valid'],pp['instrument']['per_group_minimum'],pp['legal_groups_min'],pp['legal_and_spread_groups_min'],pp['spread_min'])==(107,6,12,8,.1)
    assert prot['scope']['hard_device_seconds']==28800 and prot['fit']['seed']==20261130 and prot['scope']['formal_fits_max']==1 and prot['scope']['eligible_step']==1277
    assert 'OK' in (E/'tests.log').read_text().splitlines()[-1] and load(E/'eval-layouts.json')['all_matched']
    print(json.dumps(dict(verified=True,protocol_sha256=sha(R/'protocol-draft.json'),static_bindings=len(prot['static_bindings']),original_pins_verified=len(orig),layouts=len(layouts),legacy_guard_conflicts=len(long),requires_main_acceptance_of_8192=True,static_tests=10,dynamic_prefix_coverage=None,formal_ready=False,research_forwards=0,training_steps=0,api_calls=0),indent=1))
if __name__=='__main__':main()
