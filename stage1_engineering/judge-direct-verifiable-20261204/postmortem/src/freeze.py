from pathlib import Path
import sys,hashlib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from collections import defaultdict
assert sha(S/'protocol-draft.json')==PIN and read(RUN/'summary.json')['route']=='STOP_CLOSED'
salt='DirectVerifiable-Cal/postmortem/family-style/v1'
def rank(source):return hashlib.sha256((salt+'|'+source).encode()).digest()
pairs=read(S/'private/held-pairs.json');cells=defaultdict(set)
for row in pairs:cells[row['family'],row['style']].add(row['source'])
assert len(cells)==24 and all(len(v)==8 for v in cells.values())
ids=sorted(s for v in cells.values() for s in sorted(v,key=rank)[:2])
subset=sorted(k for r in pairs if r['source'] in ids for k in r['keys'])
assert len(set(ids))==48 and len(set(subset))==192
steps=[256,512,768,1024,1277];cp={}
for step in steps:
 path=RUN/f'checkpoints/{step:04}';c=read(path/'commit.json');assert c['step']==step
 adapter=path/'adapter/adapter_model.safetensors'
 assert c['files']['adapter/adapter_model.safetensors']==sha(adapter)
 cp[str(step)]=dict(adapter=sha(adapter),commit=sha(path/'commit.json'),config=sha(path/'adapter/adapter_config.json'))
train=read(RUN/'packages/train/index.json');tk=sorted(v['key'] for v in train); assert len(tk)==1536
jobs={}
for lane in (0,1):
 jobs['fitseen-'+str(lane)]=dict(step=1277,requests=[['train',k,'unique'] for k in tk[lane::2]]+[['held',k,'witness'] for k in subset[:2]])
for step in steps[:-1]:
 jobs[f'path-{step:04}']=dict(step=step,requests=[['held',k,'unique'] for k in subset]+[['held',k,'repeat'] for k in subset[:2]])
pins={}
for stage in ('held','train'):
 evidence=read(RUN/f'checks/package-{stage}.json')
 assert all(sha(RUN/'packages'/stage/n)==v for n,v in evidence['files'].items())
 pins[stage]=evidence['files']
seal(P/'plan.json',dict(frozen_utc=utc(),original=PIN,old_result='STOP_CLOSED',salt=salt,sources=ids,selection='smallest two SHA256(salt|source ID) in each of 6 families x 4 carriers; ignore scores and winners',checkpoints=cp,jobs=jobs,blind_packages=pins,source_id_file_sha256=sha(S/'private/held-pairs.json'),diagnostic_only=True,main_endpoint='both truth flips strictly correct; ties/missing always incorrect; also per-view',timeline='Use raw archived as step 0 and terminal archived as 1277 on the same 48. Four comparisons to terminal: paired gains/losses, exact two-sided McNemar, Holm; no model selection; no inference about unsampled steps.',losses='Pre-update event losses, quartiles and fixed 12 bins of 64 program events; compare early/late half and family-balanced means, 95% bootstrap over source IDs; raw native reference on the same pairs. For descriptive onset require two consecutive 64-event bins below first bin, report first; independent initial raw comparator by matched event; no per-event optimum.',errors='Report signed and absolute margins; |u_true-u_false| bins [0,.1),[.1,1),[1,3),[3,5]; greedy extreme 0/5 and pair count 0/1/2. Numeric absolute difference 1,2-10,11+, larger option; explicit choice list positions in dual; slot, char length, physical-token length. Report denominators, fixed-side preference across truth flips.',workload=dict(directions=2304,tech_controls=12,estimate_gpu_h=[.8,1.3],time_cap=None),resources='Three independent local lanes, single full physical A800 UUID per worker. Check immediately before load; reject occupied; terminate own child on foreign PID. No model optimizer, no external API.'))
print('frozen',sha(P/'plan.json'),len(ids),sum(len(j['requests']) for j in jobs.values()))
