"""Read-only integrity and cross-totals. Never reloads any model or writes a file."""
from pathlib import Path
from html.parser import HTMLParser
from collections import Counter
import hashlib,re,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
P=E.parent
seen={}
def check(path,want):
    path=path.resolve()
    assert path.is_relative_to(P)
    if path not in seen:
        hh=hashlib.sha256()
        with path.open('rb') as fd:
            while b:=fd.read(2**20):hh.update(b)
        seen[path]=hh.hexdigest()
    assert seen[path]==want,path
def get(k):return json.loads((R/'checks'/(k+'.json')).read_bytes())
replay=get('replay')
ind=get('independent')
tok=get('tokens')
for w in [replay['inputs'],tok['input_sha256']]:
    for file,v in w.items():check(P/file,v)
assert len(seen)==ind['pinned_inputs']
check(R/'checks/token-counts.json','77623c60e7f152995621faecb05e98e6abad289057a928749913ae05acbd30a0')
assert all(v==ind['reference_digests']==replay['train_sha'] for v in replay['actual_sha'].values())
s=json.loads((R/'summary.json').read_bytes())
assert ind['status']=='MATCH' and ind['edge_or_final_state_comparisons']==80000 and ind['checked_stops']==15000
assert ind['negative_disagreements']=={'0':324,'1':76}
assert get('fixtures')['grid']==14112 and get('fixtures')['verdict']=='PASS'
assert all(v==0 for v in s['resource'].values())
pr=get('practical')
assert pr['first_vs_all']==dict(changed_H_higher=6,changed_H_tie=244,same_H_tie=3,missing_no_chosen_within_character_limit=311,missing_no_distinct_text_pair=1,missing_nonpositive_score_gap=1,extra_no_chosen_within_character_limit=4)
u=get('rows')
c=get('candidates')
assert len(u)==len(c)==s['n']==5000
panel=get('visual')
check(R/'index.html',panel['sha256'])
class Verify(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links=[];self.ids=set();self.default=[];self.options=[];self.stats=[];self.on=False
    def handle_starttag(self,t,attrs):
        a=dict(attrs)
        if 'id' in a:
            assert a['id'] not in self.ids
            self.ids.add(a['id'])
        if t=='label':self.options.append(a['for'])
        if t=='a':self.links.append(a['href'])
        if t=='input' and 'checked' in a:self.default.append(a['id'])
        if a.get('class')=='count':self.on=True
        assert t not in ['script','iframe']
    def handle_data(self,t):
        if self.on:self.stats.append(int(t.replace(',','')));self.on=False
viz=Verify()
ht=(R/'index.html').read_text()
viz.feed(ht)
assert len(viz.ids)==16 and viz.default==['k1'] and len(viz.stats)==16
assert viz.options==['k%d'%j for j in range(8)] and all('#k%d:checked~#panel%d'%(j,j) in ht for j in range(8))
for i,(side,k,val,a,b,d) in enumerate(panel['panels']):
    assert k==i//2 and side=='PF'[i%2]
    n=Counter()
    for row,x in zip(u,c,strict=True):
        v=row['states'][row[side][k]]
        full=row['states'][row[side][-1]]
        if v==full:n['identical']+=1
        if 'H' in v:n['retained']+=1
        if ('H' in v)!=('H' in full):
            n['missing' if 'H' in full else 'extra']+=1
            if k==1 and side=='F' and v.get('reason')=='no_chosen_within_character_limit':
                assert x['F'][0][0]==5 and x['F'][0][3]>2500
        elif 'H' in v and (v['H'],v['R'])!=(full['H'],full['R']):
            n['changed']+=1
            if side=='P' and k==1 and v['H']!=full['H']:
                lookup={j[1]:j[2] for j in x['C']+x['P']}
                assert lookup[full['H']]==lookup[v['R']]
    tab=s['curves'][side][k]
    assert val==a+b+d==tab['text_or_membership']==viz.stats[i]
    assert (n['missing'],n['extra'],n['changed'])==(a,b,d)
    assert (n['identical'],n['retained'])==(tab['exact'],tab['retained'])
for mode,b in s['lookup'].items():
    assert ind['calls'][mode+'_F']==b['F']['lookups']==sum(pr['only_change_F'][mode]['rounds'])
    assert ind['calls'][mode+'_P']==b['P']['lookups']
    assert b['P']['lookups']+b['F']['lookups']+35000==b['all']['calls_made']
assert {k:s['lookup'][k]['all']['calls_made'] for k in s['lookup']}==dict(waves=76127,serial=75931,eligible=75253)
links=0
for f in list(R.glob('*.md'))+list(A.glob('*.md'))+[R/'index.html']:
    for target in (viz.links if f.suffix=='.html' else re.findall(r'\]\(([^)]*)\)',f.read_text())):
        path=(f.parent/target.split('#')[0]).resolve()
        assert path.is_relative_to(P)
        if path==R/'SHA256SUMS' and not path.exists():continue
        assert path.is_file(),(f,target)
        links+=1
manifest=R/'SHA256SUMS'
if manifest.exists():
    included={}
    for row in manifest.read_text().splitlines():
        file=(R/row[66:]).resolve()
        assert file not in included and (file.is_relative_to(R) or file.is_relative_to(A))
        included[file]=row[:64]
        check(file,row[:64])
    assert set(included)=={f.resolve() for folder in (R,A) for f in folder.rglob('*') if f.is_file() and f!=manifest}
    print('manifest',h(manifest.read_bytes()))
print('PASS',len(seen),'unique SHA-256 inputs and artifacts,',links,'links, 16 chart states, 5000 original indices, both original train files; zero new model calls.')
