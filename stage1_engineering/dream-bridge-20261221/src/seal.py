"""Verify the package without touching prior receipts or rerunning any calculation."""
from pathlib import Path
import sys,os,ast,json,re,hashlib
from urllib.parse import unquote
from math import isclose
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];P=R.parents[1];A=P/'analysis'/R.name
def sha(p):
    s=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):s.update(b)
    return s.hexdigest()
def get(n):return json.loads((R/'checks'/(n+'.json')).read_bytes())
def save(p,z):
    f=R/p
    if not f.exists():
        with f.open('x') as g:json.dump(z,g,sort_keys=True,indent=1);g.write('\n')
    assert json.loads(f.read_bytes())==z
def main():
    s=json.loads((R/'summary.json').read_bytes())
    assert s['script']==sha(R/'src/aggregate.py') and s['type']=='ARCHIVE_ONLY'
    assert all(s[u]==0 for u in ('training','api','reviews','new_model_forwards','gpu_seconds'))
    sigs={}
    for k in ('cross','verification','attribution','balance','balance-votes','check-balance','overlap','review-cost'):
        x=get(k)
        for p,v in x.get('inputs',x.get('pins',{})).items():
            assert not p.startswith('/') and (P/p).resolve().is_relative_to(P)
            if p in sigs:assert sigs[p]==v
            else:sigs[p]=v
    for p,v in sigs.items():assert sha(P/p)==v,p
    for k,v in s['files'].items():assert sha(R/'checks'/k)==v,k
    assert s['common']['common']==3889 and s['common']['same_score_change']==3832
    assert s['common']['strict_change']==9 and s['common']['same']==48
    assert get('verification')['ok'] and get('check-balance')['ok'] and get('verification')['n']==105000
    over=get('overlap');cost=get('review-cost')
    assert over['script']==sha(R/'src/overlap.py') and cost['code']==sha(R/'src/review_cost.py')
    assert (over['overlap']['n'],over['union'])==(7,11)
    assert cost['n']==83 and cost['quality_vote_cap']==664 and cost['frame']['two']==399
    assert get('balance-votes')['table']['d1_common']['changed_v_R']['absent']==112
    assert s['overlap']['cells']['++']['both_group_no']==29 and s['overlap']['cells']['--']['n']==18
    z=s['length'];assert isclose(z['delta'],sum(z['components'].values())) and round(100*s['contribution_tied_to_total'])==92
    assert abs(s['raw_next']['mean_signed']-s['raw_initial']['mean_signed']-z['delta'])<1e-10
    assert get('check-balance')['by_function']=={'added':5,'same':3,'replace_R':1}
    refs=0;md=0
    for f in [*R.glob('*.md'),*A.glob('*.md'),R/'index.html']:
        t=f.read_text()
        if f.suffix=='.md':md+=1
        for p in re.findall(r'\]\(([^\s)]+)\)',t)+re.findall(r'href="([^"]+)"',t):
            u=(f.parent/unquote(p.split('#')[0])).resolve()
            assert u.is_file() and u.is_relative_to(P),(f,p)
            refs+=1
    for p in (R/'src').glob('*.py'):ast.parse(p.read_text())
    manifest=dict(status='COMPLETE_ARCHIVE_ONLY',receipt=sha(R/'summary.json'),verified=True,pinned_unique=len(sigs),scope='existing archive only',scripts=len(list((R/'src').glob('*.py'))),
             references=refs,markdown=md,check_sha=sha(Path(__file__)),inputs={p.name:sha(p)for p in sorted((R/'checks').glob('*.json')) if p.name!='seal.json'})
    save('checks/seal.json',manifest)
    save('progress.json',dict(status='COMPLETE_ARCHIVE_ONLY',reference='checks/seal.json',counts=dict(questions=5000,archived_reviews=139,additional_quality_frame=459),
            training=0,new_gpu_seconds=0,api=0,new_votes=0,other_actions_launched=False,earlier_route='STOP_INSTRUMENT'))
    print(manifest['status'],len(sigs),'file pins,',md,'Markdown pages,',refs,'links,',manifest['scripts'],'Python modules')
if __name__=='__main__':main()
