import math,random,statistics,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).parent))
from paths import OUT,B,load,sha,arm_dir,put,isolate
from runtime import SEED
ARM=sys.argv[1]
E=B
F=arm_dir(ARM)

def main():
    isolate('tsr');assert load(OUT/'seal.json')['arm']==ARM
    labels=load(F/'tsr-historical-receipts.json');res=load(F/'tsr.json')
    strata=load(E.parent/'judge-seqpair-20261121'/'strata.json')
    unique=set();winner={}
    for key,record in labels.items():
        probs=[]
        for receipt in record['receipts']:
            assert receipt['request_id'] not in unique
            unique.add(receipt['request_id'])
            probs.append(receipt['parts'][0]/sum(receipt['parts']))
        net=probs[0]-probs[1];assert net==record['net'] and abs(net)>=.2
        winner[int(key)]=1 if net>0 else 2
    assert len(unique)==res['unique_cached_receipts']==64 and res['api_usd']==0
    for arm in ['B0',ARM]:
        grades={};swap=[]
        for row,w in winner.items():
            item=load(F/'tsr'/arm/f'{row}.json');l=item['logits'];d=(l[0]-l[1])+(l[3]-l[2])
            pred=1 if d>0 else 2 if d<0 else 0;assert pred==item['pred'] and item['margin']==d/2
            grades[row]=int(pred==w);swap.append(int((l[0]-l[1])*(l[2]-l[3])<0))
        eq=strata['equal_clear'];short=strata['selected_inverse'];vals=[[grades[i] for i in eq if winner[i]==j] for j in [1,2]]
        rng=random.Random(SEED);boots=sorted(sum(statistics.mean(group[j] for j in rng.choices(range(len(group)),k=len(group))) for group in vals)/2 for _ in range(1000))
        summary=res['arms'][arm];ba=sum(map(statistics.mean,vals))/2
        assert summary['equal_clear']==dict(point=ba,lo=boots[24],hi=boots[974],bootstrap=boots) and summary['short_winners']==sum(grades[i] for i in short) and summary['agreement']==statistics.mean(swap)
    b=res['arms'][ARM];passed=b['equal_clear']['point']>=.65 and b['equal_clear']['lo']>.50 and b['short_winners']>=4
    assert res['passed']==passed
    put(F/'tsr-verification.json',dict(verified=True,passed=passed,result_sha256=sha(F/'tsr.json'),unique_historical_receipts=64,retention_gate_sha256=sha(F/'retention.json'),api_usd=0))
if __name__=='__main__':main()
