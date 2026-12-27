"""Independently recover pool ranks from archived probabilities, retaining only safe groups."""
from base import *
def main():
    co=get(OUT/'cohorts.json');r=get(OUT/'control-rows.json');truth=get(P/'truth.json')
    tr={g['id']:g['slots'] for g in truth['pool']};pool=get(V/'checks/pool-readout.json')['directions'];checked=0
    for gid in co['pool_ids']:
        slots=tr[gid];assert len(slots)==7
        for arm in ['raw_D','raw_verify']:
            for tau in [1,3]:
                vals={}
                for j,s in enumerate(slots):
                    if arm=='raw_verify':u=pool[s['key']]['u'+str(tau)]
                    else:
                        pos=get(S/f'raw/Qwen/unique/{gid}/D{j}/receipt.json')['score_positions']
                        if not pos:continue
                        wt=[x**(1/tau) for x in pos[0]['probabilities']]
                        u=pos[0]['score'] if tau==1 else sum(i*x for i,x in enumerate(wt))/sum(wt)
                    if s['nonblank']: vals[j]=u
                top=max(vals.values());low=min(vals.values())
                pairs=sorted([i,k] for i,x in vals.items() for k,y in vals.items() if x==top and y==low and x>y and slots[i]['chars']<=2500 and slots[i]['strip_sha']!=slots[k]['strip_sha'])
                observed=r[arm]['pool'][str(tau)]['per_group'][gid]
                assert (pairs[0] if pairs else None)==observed['pair'] and abs(top-low-observed['spread'])<2e-12
                assert observed['wide']==bool(pairs and top-low>=.30) and observed['wide_010']==bool(pairs and top-low>=.10)
                checked+=1
    write('checks/pool-recheck.json',dict(retained_groups=len(co['pool_ids']),independent_group_arm_temperature_checks=checked,status='PASS'))
if __name__=='__main__':main()
