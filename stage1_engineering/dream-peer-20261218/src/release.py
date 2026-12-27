"""Cross-file integrity of this release. No prior evaluation, training, or vote computation."""
from pathlib import Path
from html.parser import HTMLParser
from collections import Counter
import hashlib, json, re, os, sys, ast
R=Path(__file__).resolve().parents[1];P=R.parents[1];A=P/'analysis'/R.name
def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def load(p):return json.loads(p.read_bytes())
def check(name):return load(R/'checks'/(name+'.json'))
class Page(HTMLParser):
    def __init__(self):
        super().__init__();self.ids=set();self.links=[];self.widths=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:assert a['id'] not in self.ids;self.ids.add(a['id'])
        if 'href' in a:self.links.append(a['href'])
        assert 'src' not in a
        if 'style' in a and 'width:' in a['style']:self.widths.append(float(re.search(r'width:([0-9.]+)%',a['style'])[1]))
def run():
    assert __debug__
    files=['prejoin','join-receipt','summary-inputs','attribution','order','cues','reason-summary','trace-summary','secondary-verification','issues',
        'mix-bounds','order-sensitivity','feasibility','contrast','local-bound','local']
    pins={}
    for f in files:
        t=check(f)
        for path,s in t.get('pins',t).items():
            assert len(s)==64 and s==pins.setdefault(path,s)
    changed=[k for k,v in pins.items() if not (P/k).resolve().is_relative_to(P) or sha(P/k)!=v]
    assert not changed,changed
    docs=[*R.glob('*.md'),*A.glob('*.md'),R/'index.html']
    paths=[]
    for doc in docs:
        t=doc.read_text()
        if doc.name=='index.html':
            p=Page();p.feed(t);ref=p.links
            assert len(p.widths)==6 and all(abs(v*459/100-n)<.001 for v,n in zip(p.widths,[178,133,190,100,194,140]))
        else:ref=re.findall(r'\]\(([^)]+)\)',t)
        paths.extend(str((doc.parent/o.split('#')[0]).resolve().relative_to(P)) for o in ref)
    missing=[i for i in sorted(set(paths)) if not (P/i).is_file() and i not in [str((R/x).relative_to(P)) for x in ('SHA256SUMS','checks/release.json')]]
    assert not missing,missing
    for f in (R/'src').glob('*.py'):ast.parse(f.read_text())
    assert check('ui')['distinct_choices']==12*15
    run=load(R/'summary.json')
    v=check('verification');w=check('mix-verification');k=check('local-verification');j=check('secondary-verification')
    assert v['checks']==w['status']==k['technical']==j['technical_status']=='PASS'
    for f,code in [('check_new',v['script']),('enumerate_mix',w['code']),('verify_local',k['script'])]:
        assert code==sha(R/'src'/(f+'.py'))
    assert run['route']==v['route']=='NO_JOINT_SUPPORT'
    assert not any(run[key] for key in ['new_votes','hours_GPU','inference','paid_calls','training'])
    assert w['raw']==sha(R/'checks/mix-rows.json')
    t=check('mix-bounds')['results'];a=check('attribution')['results']['fresh_h']
    order=check('order')['results'];p0=check('feasibility')['results']['clean']
    c=check('contrast')['results'];z=check('local')['stats']
    totals=t['total'];ss=w['switches'];side=w['by_source']
    assert sum(ss.values())==totals['n']==459 and totals['S14']==ss['01']+ss['11']==194
    assert ss['10']+ss['11']==totals['S_H']==a['opened']==178
    assert totals['S14']-totals['S_H']==(side['B_only_01']-side['H_only_10'])+side['both_01']-side['both_10']==16
    assert totals['cover14']-t['bygroup']['B_only']['n']==311
    assert a['known_missed']==sum(j['cue_subsets']['fresh_h']['misses_by_selection'].values())==122
    assert a['known_marked_missed']==21 and a['marked_good']==22
    assert order['fresh_h']['first_unread']==11 and order['fresh_b']['first_unread']==14 and order['paired']['keys_shared']==0
    assert check('reason-summary')['stats']['codes']['F']['both']==check('trace-summary')['results']['YY']['questions']==82
    assert c['all']['n']==p0['opposite']==56 and c['all']['F_both']==z['located']['n']==k['full_pairs']==43
    assert sum(k['changes'].values())==43 and k['breakdown']['N_correct_hit']==2 and k['breakdown']['N_correct_outside']==9
    body=dict(release='dream-peer-20261218',technical_status='PASS',route=run['route'],components=run['components'],
          verification='Input hashes, result relations, internal links, recorded separate CPU cross-checks. Not external validation or an independent second reader.',
          new_work=dict(GPU_hours=0,model_calls=0,training=0,external_API=0,label_votes=0,blind_or_protected_access=False),
          current_only=dict(covered=311,chosen=178,missed_full_score=122,flagged_of_missed=21,flagged_good=22),
          mixture=totals,content_codes=check('reason-summary')['stats'],known_controls=p0,local_stat=z,
          inputs=dict(pin_ledgers=len(files),unique_files=len(pins),upstream=sum(not k.startswith(('engineering/'+R.name+'/','analysis/'+R.name+'/')) for k in pins)),
          consistency=dict(marked_texts=v['candidates'],linked_rows=v['linked_rows'],finite_subsets=w['grid_cases'],local_scans=k['scans'],links=len(paths),
              unique_link_targets=len(set(paths)),documents=len(docs),python_files=len(list((R/'src').glob('*.py'))),script=sha(Path(__file__))),
          evidence=['summary.json','checks/verification.json','checks/secondary-verification.json','checks/mix-verification.json','checks/local-verification.json','checks/ui.json'])
    path=R/'checks/release.json'
    encoded=(json.dumps(body,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode()
    if path.exists():assert encoded==path.read_bytes()
    else:
        with path.open('xb') as f:f.write(encoded)
    print(body['technical_status'],body['route'],body['inputs'],body['consistency'])
if __name__=='__main__':run()
