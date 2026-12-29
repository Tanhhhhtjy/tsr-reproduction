"""Existing v3 training reference metrics on the 3 legacy families. Descriptive, not paired with the new seeds."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import jobs,layout
def run():
    clear_devices();verify_pin()
    h=FIT/'v3r'
    file=h/'private/blocks.json';src=FIT/'private/program.json'
    assert hashfile(src)==hashfile(FIT/'v4/private/program.json')
    v3=read(file);train=read(src)
    assert len(train)==576 and len(v3)==2112
    assert not set(x['source']for x in train.values())&{x['source']for x in jobs.corpus()[0].values()}
    groups=defaultdict(lambda:defaultdict(list))
    for k,r in train.items():
        n=v3[k]
        assert n['kind']in ('Reference','Focus','none')
        groups[r['family']][r['source']].append(n['kind']=='Reference' and n['value']==r['gold']and n['eos'])
    assert len(groups)==12
    summary={}
    for f,g in groups.items():
        assert len(g)==24 and all(len(z)==2 for z in g.values())
        summary[f]=dict(views=sum(map(sum,g.values())),sources=sum(map(all,g.values())))
    old=('studio','courier','unless_mutex')
    tallies={k:sum(summary[x][k]for x in old)for k in ('views','sources')}
    print('legacy',tallies,{x:summary[x]for x in old})
    write(D/'analysis/legacy.json',dict(eligibility='literal Reference + EOS + gold',old=list(old),subset=tallies,per_family=summary,
          old_n=72,paired=False,program_source=hashfile(src),base_cache=hashfile(file)))
if __name__=='__main__':run()
