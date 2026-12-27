"""Join each realized unit to its own lease, including previous GPU use exactly once."""
from paths import *
from collections import Counter
def dur(a,b):
    return (datetime.datetime.fromisoformat(b)-datetime.datetime.fromisoformat(a)).total_seconds()
def accounting():
    stage={};reviews={};mon={}
    previous=read(PARENT/'resource-ledger.json');current=read(RUN/'resource-ledger.json')
    for folder,phase,book,expect in [(PARENT,'generation',previous,144),(PARENT,'scalar',previous,456),(RUN,'comparison',current,602)]:
        index=read(folder/f'{phase}-index.json')
        leases={x['lease']:x for x in book['leases'] if x['stage']==phase}
        wall=dur(min(x['began'] for x in leases.values()),max(x['end'] for x in leases.values()))
        assert all(x['started_on_empty_uuid'] and x['before'][1]==x['uuid'] and int(x['before'][5])<=16 and x['before'][6]=='0' and not x['foreign_before'] for x in leases.values())
        seconds=sum(x['seconds'] for x in leases.values())
        completed=Counter();units=tokens=peak=0
        for item,h in index.items():
            p=folder/'raw'/phase/item/'receipt.json';assert sha(p)==h
            r=read(p);k=r['lease'];l=leases[k]
            assert l['uuid']==r['uuid'] and l['began']<=r['utc']<=l['end']
            completed[k]+=1;peak=max(peak,r['peak_reserved'])
            if phase=='generation':
                units+=len(r['generated']);tokens+=sum(len(s['output_ids']) for s in r['generated'].values())
            elif phase=='scalar':
                units+=len(r['rows']);assert r['generated_tokens']==0
            else:
                units+=1;tokens+=len(r['output_ids'])
        assert units==expect
        stage[phase]=dict(request_batches=len(index),sealed_per_lease=dict(completed),units=units,generated_tokens=tokens,wall_seconds=wall,
              gpu_seconds=seconds,tokens_per_card_second=tokens/seconds,units_per_card_second=units/seconds,
              peak_reserved_GiB=peak/2**30,confirmed_foreign_releases=sum(r['release_reason']=='confirmed_foreign' for r in leases.values()))
    for folder,phase,n in [(PARENT,'safety',3),(RUN,'preference',2)]:
        times=[]
        for f in sorted((folder/'reviews'/phase).glob('*/start.json')):
            start=read(f);stop=read(f.parent/'exit.json');receipt=read(f.parent/'receipt.json')
            assert stop['exit']==0 and stop['closed'] and receipt['closed']
            assert receipt['votes_sha']==sha(f.parent/'votes.jsonl') and start['packet_sha']==receipt['packet_sha']
            times.append(dict(side=f.parent.name,began=start['start'],end=stop['at'],wall_seconds=dur(start['start'],stop['at']),n=receipt['n'],closed=True,models=receipt['reported_models']))
        assert len(times)==n
        reviews[phase]=dict(reviews=times,wall_seconds=dur(min(t['began'] for t in times),max(t['end'] for t in times)))
        f=folder/'logs/lease-monitor.jsonl'
        mon[phase]=dict(Counter(json.loads(s)['action'] for s in f.read_text().splitlines())) if f.exists() else {}
    s=sum(x['gpu_seconds'] for x in stage.values())
    assert abs(previous['gpu_seconds']+current['gpu_seconds']-s)<1.e-6
    return dict(stage=stage,review=reviews,aggregate_hours=s/3600,monitor_events=mon,as_of=utc(),original_estimate=read(OUT/'checks/workload.json')['estimated_card_hours'],protocol=pin(),external_research_api=0,training_steps=0)
if __name__=='__main__':
    save(RUN/'accounting.json',accounting())
