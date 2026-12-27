from common import *
def update():
    p={'at':utc(),'training':0,'research_cache':0,'stage':'NUMERIC_SAFETY_SCREEN','screen_protocol':fh(OUT/'screen-protocol.json')}
    for rel,key in [('model/progress.json','safety_gpu'),('rounds/r1/status.json','round'),('rounds/r1/alignment.json','alignment'),('rounds/r1/miss-estimate.json','residual_audit')]:
        f=OUT/rel
        if f.exists():p[key]=read(f)
    if (OUT/'model/resource-ledger.json').exists():
        r=read(OUT/'model/resource-ledger.json');p['actual_safety_gpu_hours']=r['charged_gpu_hours'];p['safety_gpu']={'workers':{},'unique_numeric_reads':r['unique_numeric_reads'],'completed_shards':256}
    if 'round' in p:p['stage']=p['round']['route']
    if 'alignment' in p:p['stage']='JOIN_AND_ARBITRATION'
    if (OUT/'checks/independent-verification.json').exists():p['stage']='CPU_RECONCILED'
    cov=OUT/'checks/live-review-coverage.json'
    if cov.exists():p['r1_actual_vote_coverage']=read(cov)['coverage']
    rounds={}
    for d in sorted((OUT/'rounds').glob('r[0-9]*')):
        data={}
        for name in ['status','alignment','fresh-audit-only','audit-only','miss-estimate']:
            if (d/(name+'.json')).exists():
                v=read(d/(name+'.json'))
                data[name]={k:z for k,z in v.items() if not isinstance(z,(dict,list)) or k.endswith('CI95')}
        if data:rounds[d.name]=data
    p['rounds']=rounds
    if (OUT/'checks/independent-final.json').exists():p['stage']='CPU_COMPLETE_SCIENCE_HOLD'
    save(OUT/'progress.json',p)
if __name__=='__main__':update()
