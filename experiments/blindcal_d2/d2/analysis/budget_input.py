"""D2 throughput references, no change to lease or future experiments."""
from pathlib import Path
import sys,statistics
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
def run():
    clear_devices();verify_pin()
    result={}
    for st in STAGES:
        doc=read(stage_dir(st)/'manifest.json')['batches']
        for cap in sorted({it['cap']for it in doc.values()}):
            rows=[read(D/'raw'/st/g/'receipt.json')for g,r in doc.items() if r['cap']==cap]
            sec=sum(o['seconds']for o in rows)/2
            n=sum(o['n'] for o in rows)
            tx=sum(sum(len(v['ids'])for v in o['rows'].values())for o in rows)
            result[st+'_'+str(cap)]=dict(batches=len(rows),n=n,mean_batch=n/len(rows),ideal_balanced_rate=n/sec,
                ideal_balanced_seconds=sec,mean_physical=sum(sum(v['physical']for v in o['rows'].values())for o in rows)/n,
                mean_generated=tx/n,generated_per_second=tx/sec)
    def cost(k,n):return n/result[k]['ideal_balanced_rate']/60
    ex=dict(q_seconds_as_minutes=cost('blind_256',2112),human_compare_as_open_min=cost('pair_224',3072),
        upper_bound_pairs_per_35min_open_only=result['pair_224']['ideal_balanced_rate']*2100/2,
        d2_step_speed_384_min=statistics.median(v['seconds']for v in map(json.loads,(D/'training/steps-0.jsonl').read_text().splitlines()))*384/60,
        estimate_only=True)
    out=dict(raw=result,counterfactual=ex,scope='D2 predictions using average per-call time. Actual Fit mix, batching, steps and answers differ. No loading or CPU barrier time included.',protocol=pin())
    if '--record'in sys.argv:write(D/'tables/d2-throughput.json',out)
    assert read(D/'tables/d2-throughput.json')==out
    print(compact(ex))
if __name__=='__main__':run()
