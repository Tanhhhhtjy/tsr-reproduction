"""Verify derived counts and the local report links. No model imports."""
from pathlib import Path
from html.parser import HTMLParser
from math import comb,log,isclose
import sys,hashlib,os,json,re
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
E=R.parent;P=E.parent;A=P/'analysis'/R.name
read=lambda p:json.loads(p.read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
i=read(R/'summary.json');l=read(R/'resource-ledger.json')
for rel,digest in i['inputs'].items():assert sha(P/rel)==digest
def d(k):return E/('dream-'+k+('-20261224'if k=='review'else'-20261227'))
for k,sign in i['manifests'].items():
 assert sha(d(k)/'SHA256SUMS')==sign
t=read(d('prose')/'checks/sources.json')
a=read(d('prose')/'checks/independent.json')
s=i['summary']
assert a['verified']and a['decision']==s['route']
g=0;loss=0
def won(z):return all(z['ok'])and z['d'][0]>0 and z['d'][1]<0
for v in t.values():
 x=won(v['prose']['native']);y=won(v['prose']['similarity'])
 g+=y and not x;loss+=x and not y
assert g==s['difference']['gain'] and loss==s['difference']['loss'] and len(t)==64
prob=sum(comb(g+loss,m)for m in range(g,g+loss+1))/2**(g+loss)
assert isclose(prob,s['difference']['p'])
for area,b in s['prose'].items():
 for style,w in b.items():
  for method,n in w.items():
   assert n==sum(won(r[style][method])for r in t.values()if area in ('all',r['domain']))
f=read(d('stop-invariance')/'checks/independent-footprint.json')
assert f['verified'] and f['steps_pairs']==s['population']['pairs']
u=read(d('stop-invariance')/'checks/independent.json')
assert u['verified'] and abs(log(2)-u['main']-s['loss']['just_tail'])<1e-10
v=read(d('concordance')/'checks/independent.json')
assert v['verified'] and v['overview']['dual']['plus']['recovered']==s['orders']['found_when_hidden']
assert v['overview']['dual']['single']['recovered']==s['orders']['found_when_no_R_comparisons']
c=read(d('concordance')/'checks/completion.json')
assert c['having_BH_does_not_change_any_R_prediction_with_both_edges_hidden']==278
assert l['new_model_evaluations']['prose']==1040 and l['new_model_evaluations']['signal']==718
assert all(l[k]==0 for k in ('api','gpu_seconds','new_training','new_reviewers'))
class Links(HTMLParser):
 def __init__(self,entries):
  super().__init__();self.items=[];self.stack=[];self.sections=set()
  self.feed(entries);self.close()
 def handle_starttag(self,t,kv):
  assert t not in ('base','script','iframe','img','link','object')
  if t=='a':self.items.append(dict(kv)['href'])
  if 'id'in dict(kv):
   key=dict(kv)['id'];assert key not in self.sections;self.sections.add(key)
  if t not in ('meta','br','hr'):self.stack.append(t)
 def handle_endtag(self,t):assert self.stack.pop()==t
docs=[R/'index.html',R/'REPLAY.md',A/'INDEX.md']
links=Links(docs[0].read_text())
assert not links.stack
portable=[]
for ref in links.items:
 if ref.startswith('#'):assert ref[1:]in links.sections
 else:
  p=(R/ref).resolve()
  assert p.is_relative_to(P) and p.is_file()
  portable.append(p)
for m in docs[1:]:
 for target in re.findall(r'\]\(([^)]+)\)',m.read_text()):
  p=(m.parent/target.split('#')[0]).resolve();assert p.is_relative_to(P)and p.is_file(),target
  portable.append(p)
assert len(portable)>=18 and len(links.sections)==4
obj=dict(verified=True,protocols=len(i['manifests']),bound_inputs=len(i['inputs']),paired_exact=prob,prose_topics=len(t),
 documents={str(q.relative_to(P)):sha(q)for q in docs},targets={str(q.relative_to(P)):sha(q)for q in portable},
 route=s['route'],sha_summary=sha(R/'summary.json'),code=sha(Path(__file__)))
rec=R/'checks/verification.json';b=(json.dumps(obj,sort_keys=True,indent=1)+'\n').encode()
if rec.exists():assert rec.read_bytes()==b
else:
 assert not (R/'SHA256SUMS').exists()
 with rec.open('xb')as h:h.write(b)
listing=''.join(sha(p)+'  '+os.path.relpath(p,R)+'\n'for p in sorted([*A.rglob('*'),*R.rglob('*')]) if p.is_file() and p.name!='SHA256SUMS')
fd=R/'SHA256SUMS'
if fd.exists():assert fd.read_text()==listing
else:
 with fd.open('x') as f:f.write(listing)
print('sources',len(t),'ledgers',len(i['manifests']),'files',len(listing.splitlines()),'links',len(portable),'check',sha(fd))
