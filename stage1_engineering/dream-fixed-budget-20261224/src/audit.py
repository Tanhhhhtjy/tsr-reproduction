from pathlib import Path
import sys,re
from html.parser import HTMLParser
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_local import *
seen=set()
def check(s,url):
    assert not re.search(r'^[a-z]+:',url)
    to=(s.parent/url.split('#')[0]).resolve()
    assert to.is_relative_to(E.parent) and to.is_file(),url
    seen.add((s.name,url))
for doc in [*R.glob('*.md'),*A.glob('*.md')]:
    for url in re.findall(r'\]\(([^)]+)\)',doc.read_text()):check(doc,url)
class Check(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags=[];self.inputs=[];self.options=[];self.tabs=[];self.styles='';self.sizes=[];self.stacks=[]
    def handle_starttag(self,tag,att):
        t=dict(att)
        assert tag not in ('script','img','link','iframe','object','embed') and all(not k.startswith('on')for k in t)
        if tag=='a':check(R/'index.html',t['href'])
        if tag=='label':self.options.append(t['for'])
        if tag=='i':self.sizes.append(float(t['style'].strip('%').split(':')[1])*45/100+290)
        if tag=='input':
            assert t['type']=='radio' and t['name']=='tier'
            assert ('checked' in t)==(t['id']=='c1')
            self.inputs.append(t['id'])
        if tag=='div' and t.get('class','').startswith('tab '):self.tabs.append(t['class'].split()[-1])
        if tag=='span' and '--k:'in t.get('style',''):self.stacks.append(int(t['style'].split('--k:')[1]))
        if tag not in ('meta','input','br'):self.tags.append(tag)
    def handle_endtag(self,tag):assert self.tags.pop()==tag
    def handle_data(self,d):
        if self.tags and self.tags[-1]=='style':self.styles+=d
obj=Check();obj.feed((R/'index.html').read_text());obj.close()
assert not obj.tags and obj.options==obj.inputs==['c0','c1','c2','c3']
assert obj.tabs==['r0','r1','r2','r3'] and obj.stacks==[44,267,23,125]
assert all('#c%d:checked~.r%d'%(i,i)in obj.styles for i in range(4))
d=rd('summary.json');assert all(sha(R/f)==h for f,h in d['pins'].items())
assert len(obj.sizes)==4 and all(abs(x-y)<1e-6 for x,y in zip(obj.sizes,[d['without_assumptions'][1]]+list(d['conditional_strict_upper'].values())))
assert d['tests']==77384
x=dict(verified=True,scope='Structural check. No browser rendering claimed.',radio_sections=len(obj.tabs),local_links_checked=len(seen),numeric_files_checked=len(d['pins']),
   summary=sha(R/'summary.json'),page=sha(R/'index.html'),script=sha(Path(__file__)))
print(x)
p=R/'release.json'
if p.exists():assert x==rd('release.json')
else:save('release.json',x)
