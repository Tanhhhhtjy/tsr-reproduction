"""Bind the earlier raw T1 outcomes. No T1 worker command in this revision."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from scope3 import *
import jobs,neighbors,templates,cache3,fit_plan,layout
def main():
    prereq()
    assert hashfile(AMEND)=='544d9f3ba9231d712a6a929437ab8f76c3d00d0c3f2e6ecb50e4d924c12dc0db'
    assert hashfile(V3PREV/'private/near-kept.json')=='07f4f41c7a328362d9d7334ee5b89dfc9b9f7c19b16222e80edda80374b69ffa'
    assert hashfile(V3PREV/'run/seals/neighbors.json')=='1cc65efa8540b41fa09864ec66e15bd6ac5e42ca8920e4e4ad8e025c4cbbd60e'
    assert all(not list((p/'raw'/Q).glob('*/*'))for p in [V3PREV/'run',RUN])
    assert not list((RUN/'training').glob('**/start-*.json'))
    h,p,g=fit_plan.population()
    assert len(p)==576 and sum(t['family']in ('schema','consensus')for t in p.values())==96
    ui=jobs.interface()
    orig=read(D2/'src/prompts.json');now=layout.PROMPTS
    assert all(orig[k]==now[k]for k in ['C','B_obj','B_open'])
    assert orig['Q'].split('\n\nCase 2.')[1]==now['Q'].split('\n\nCase 2.')[1]
    assert now['Q'].count('\nWork: ')==5
    for x in ['4*12=48; 48-7=41','73>42; flag=off; YES','keys=a,b,c; NO','left=up; right=down; NO']:
        assert 'Work: '+x in now['Q'] and 'Work: '+x in read(D1/'src/prompts.json')['Q']
    original=read(V3PREV/'run/supply.json')
    keep,stats=neighbors.derive(ui,p,cache3.rowset('neighbors'))
    assert stats=={**original,'pass_supply':True} and not original['pass_supply']
    assert keep==read(V3PREV/'private/near-kept.json')and len(keep)==26 and all(longwin(x)=='equal'for x in keep.values())
    write(COLD/'near-kept.json',keep);write(RUN/'supply.json',stats)
    assert hashfile(V3PREV/'private/near-kept.json')==hashfile(COLD/'near-kept.json')
    write(COLD/'near-teachers.json',{k:templates.program_template(ui,k,y,True)for k,y in keep.items()})
    assert all(ui.decode(eosfree(z['target'])).startswith('Listed: direct\nClaim: ')for v in read(COLD/'near-teachers.json').values()for z in v['extract'])
    print('Near 26/26 locked, 52 direct claims, 96 base record views.')
    write(V3/'checks/amendment.json',dict(binding=hashfile(AMEND),spec=hashfile(SPEC),before='BLOCKED_NEAR_SUPPLY',now='REUSE_EXACT_26',base=hashfile(V3PREV/'cache-protocol.json'),pre_fitting_steps=0,pre_Q_outputs=0,pre_panel_outputs=0,record=[192,192],pre_S=hashfile(V3PREV/'run/supply.json'),near_sha=hashfile(COLD/'near-kept.json'),prior_raw_seal=hashfile(V3PREV/'run/seals/neighbors.json'),fields_unchanged=['C','B_obj','B_open','Case 2','D2 reference teacher','four-panel criteria']))
if __name__=='__main__':main()
