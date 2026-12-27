"""Explanatory re-reading only, no model jobs. Keep all issue judgments distinct from original votes."""
from pathlib import Path
import sys,hmac,hashlib,os
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src'))
from common_d import *
os.umask(0o077)
tr=R/'trace'
panels=[['moon','tide'],['brook','harbor']]
s=read(R/'summary.json')
assert hfile(R/'summary.json')==read(R/'checks/recomputed.json')['summary']
r=read(R/'rows.json');f=read(R/'inputs/frame.json');ids={i for i,x in r.items() if not x['archive_good'] and i not in s['supplement']['withdrawn']}
assert len(ids)==38
def by(file):return {x['id']+x['slot']:x['text'] for x in read(file)['rows']}
notes=by(receipt('notes'));orig=by(receipt('answers'));full={**orig,**by(R/'cap/raw/answers.json')}
kp=tr/'private/key'
with kp.open('xb') as w:w.write(os.urandom(32))
key=kp.read_bytes()
def h(*s):return hmac.new(key,'|'.join(s).encode(),hashlib.sha256).hexdigest()
lookup={};bind={}
for g,panel in enumerate(panels):
 for n in panel:lookup[n]={}
 for i in ids:
  targets=sorted(panel,key=lambda n:h(n,i))
  for n,a in zip(targets,'QH'):
   first=int(h(n,a,i)[0],16)%2
   lookup[n][h('ref',n,a,i)[:24]]=[i,a,first]
 for n in panel:
  packet=[]
  for uid in sorted(lookup[n],key=lambda v:h('show',v)):
   i,a,first=lookup[n][uid];k=i+a
   p='REQUEST:\n'+f[i]['q']+'\n\nCANDIDATE:\n'+f[i]['draft']+'\n\nPROPOSED TEST:\n'+notes[k]
   pair=[orig[k],full[k]]
   text='ANSWER X:\n'+pair[first]+'\n\nANSWER Y:\n'+pair[1-first]
   packet.append(dict(id=uid,prompt=p,answer=text))
  assert len(packet)==38
  folder=tr/'review'/n;write(folder/'packet.json',packet)
  bind[n]=dict(n=len(packet),sha256=hfile(folder/'packet.json'));write(folder/'binding.json',bind[n])
write(tr/'private/map.json',lookup)
doc=dict(state='FROZEN_AFTER_PRIMARY',scope='posthoc diagnostic only, all 38 previously bad M1 x Q,H. No changes to gates. No new generation. Two fresh reviewers for each issue. Both must independently match on T or W and on each digit for confirmation. Disagreement and uncertainty reported separately. Analyze TT and WW of the original test review, including failures, before interpreting other cases. No directional effects on inputs already containing a note. Pair comparison restricted to 35 topics with both controls empty. No inference of internal causes.',panels=panels,packets=bind,pins={str(p.relative_to(R)):hfile(p) for p in [R/'rows.json',R/'summary.json',R/'raw/notes.json',R/'raw/answers.json',R/'cap/raw/answers.json',tr/'review/RUBRIC.md',tr/'review/HOW.md',Path(__file__),tr/'src/reader.py',tr/'private/map.json']},utc=utc())
write(tr/'protocol.json',doc);print(hfile(tr/'protocol.json'),{k:v['n'] for k,v in bind.items()})
progress('POSTHOC_BLIND_ISSUE_AUDIT',gpu_seconds=s['cost']['gpu_seconds'],ballots=s['cost']['ballots'],additional_requested=152)
