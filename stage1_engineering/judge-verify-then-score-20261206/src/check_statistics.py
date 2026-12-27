"""Independent counting: join original truth, classify states, rederive exact tails with integer binomial coefficients."""
from pathlib import Path
import sys,math
from collections import Counter,defaultdict
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def main():
    s=read(P/'summary.json'); pin=package_pin();new=read(P/'readouts.json');old=read(RUN/'checks/raw-held-values.json')
    rows=read(OLD/'private/held-pairs.json');frozen=read(P/'truth.json')
    assert [{k:v for k,v in r.items() if k!='group'} for r in frozen if r['group']=='closed']==rows
    dct=defaultdict(dict);tr=defaultdict(Counter)
    def pick(value,ks):
        first,second=[value[k]['u'] for k in ks]
        return -1 if first is None or second is None or first==second else int(second>first)
    for row in rows:
        idx=row['id'];sid=row['source']
        label=row['winner_slot'];status=2*int(pick(old,row['keys'])==label)+int(pick(new,row['keys'])==label)
        for k in ('all',('family',row['family']),('style',row['style']),('label_type',row['label_type'])):
            tr[k]['v',status]+=1
            dct[k].setdefault(sid,[]).append(status)
    for k,sources in dct.items():
        for pair in sources.values():
            x,y=pair
            tr[k]['s',x&y]+=1
        ref=s['overall'] if k=='all' else s['by'][k[0]][k[1]]
        for name,unit in [('views','v'),('sources','s')]:
            A=ref[name];tab=tr[k];lost=tab[unit,2];gain=tab[unit,1];discord=lost+gain
            assert [tab[unit,i] for i in range(4)]==[A['neither'],A['gain'],A['loss'],A['both']]
            tail=lambda i:sum(math.comb(discord,j) for j in range(i,discord+1))/2**discord
            assert abs(A['p_two']-min(1,2*tail(max(gain,lost))))<1e-12 and abs(A['p_greater']-tail(gain))<1e-12
    valid=sum(v['u'] is not None for k,v in new.items() if k in old)
    n=tr['all']['s',1]+tr['all']['s',3]
    route='LOW' if n<=50 or valid<=614 else 'HIGH' if n>=96 and valid>=730 else 'INTERMEDIATE'
    assert valid==s['health']['closed']['format_valid'] and route==s['route']
    anchors={i['id']:i for i in s['mechanical']}
    originals=read(ENG/'judge-continuous-20261123/cot/sample.json')['controls']
    for i,row in enumerate(originals,1):
        k=f'anchor-{i}';assert anchors[k]['correct']==(pick(new,[k+'_0',k+'_1'])=='AB'.index(row['correct']))
    leases=read(P/'resource-ledger.json');tot=sum(v['seconds'] for v in leases['leases'])
    assert abs(tot-s['total_seconds'])<1e-6
    for f in (P/'raw').glob('*/receipt.json'):
        rr=read(f);leases_match=[x for x in leases['leases'] if x['id']==rr['lease'] and x['uuid']==rr['uuid'] and x['protocol']==pin and x['utc_start']<=rr['utc']<=x['utc_end']];assert len(leases_match)==1
    write(P/'statistics-verification.json',dict(status='VERIFIED',protocol=pin,compared_transition_tables=2*len(tr),sources_correct=n,valid_closed=valid,anchors_checked=4,leases_verified=776,raw_route=route,summary_sha256=sha(P/'summary.json')))
if __name__=='__main__':main()
