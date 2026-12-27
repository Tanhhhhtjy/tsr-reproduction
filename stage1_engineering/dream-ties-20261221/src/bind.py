"""No logits requested here. Deduplicate prompts, not just row numbers."""
from pathlib import Path
import os,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from orig import *
def main():
 assert not os.environ.get('CUDA_VISIBLE_DEVICES')
 d1=S/'formal/j1'
 z=read(d1/'provenance.json')
 assert hfile(S/'j1.py')==z['j1_source']=='9e8a449919dfe09a3b9a037bfd35e79ea4662e35923cfa5b48e01787cd236a43'
 sys.path.insert(0,str(S))
 import j1,transformers
 assert hfile(j1.UP)==z['prompt_source']
 assert transformers.__version__==z['transformers']
 tok=transformers.AutoTokenizer.from_pretrained(M,local_files_only=True,trust_remote_code=False)
 sources={'formal':d1,'lc':E/'judge-lc-20261120/j1','raw':P/'analysis/judge-lc-posthoc-20261120/raw-j1','dev':B/'j1-dev','dev-lc':E/'judge-lc-20261120/dev'}
 index=defaultdict(list); batches={};rawfiles={}
 for name,d in sources.items():
  prov=read(d/'provenance.json')
  assert prov['weights']==z['weights'] and prov.get('source',prov.get('j1_source'))==z['j1_source']
  rawfiles[rel(d/'provenance.json')]=hfile(d/'provenance.json')
  nums=[];nr=0
  for p in sorted(d.glob('*.json')):
   if not p.stem.isdigit():continue
   b=p.read_bytes();row=json.loads(b)
   rawfiles[rel(p)]=sha(b)
   assert row['row']==int(p.stem)
   nums.append(str(row['row']))
   for e in row['entries']:
    assert e['digit_ids']==[16,17,18,19,20] and len(e['prompt_sha256'])==64
    index[e['prompt_sha256']].append(dict(origin=name,row=row['row'],slot=e['id']))
    nr+=1
  assert len(nums)==(2 if name.startswith('dev') else 300)
  batches[name]=dict(rows=len(nums),entries=nr,row_ids=nums)
 pools,text,role=source()
 ctrl=archive(C,'inputs/instrument.json');ctrkey=archive(C,'private/control-key.json')
 assert len(ctrl)==len(ctrkey)==32 and set(ctrkey)=={x['id'] for x in ctrl}
 wanted={(i,k) for i,k in eligible_candidates(pools,role)}
 targets={('control',x['id']):(x['q'],x['a']) for x in ctrl}
 targets.update({x:text[x] for x in wanted})
 rows=[];idsmap={};controls=[];registry=[];overlap=[];extra=Counter()
 for (i,k),(q,a) in sorted(targets.items()):
  assert not any(c in q or c in a for c in ('<|','|>','\0'))
  full=j1.prompt_text(tok,q,a)
  ids,digits=j1.input_ids(tok,full)
  assert digits==[16,17,18,19,20] and full.endswith('Score: ') and len(ids)<4096
  h=sha(full);assert h not in idsmap
  if h in index:overlap.append({'id':h,'source':index[h]})
  idsmap[h]=ids
  part=role.get(i,'control')
  rec=dict(id=h,bind=sha(canon(ids)),n=len(ids),part=part)
  registry.append(rec)
  (controls if i=='control' else rows).append(dict(**rec,root=i,key=k,q=sha(q),a=sha(a)))
 for arm in ('old','fresh'):
  sel=[r for r in rows if r['part']==arm]
  extra[arm]=dict(roots=len({r['root'] for r in sel}),directions=len(sel),tokens=sum(r['n'] for r in sel))
 for a,b in batches.items():
  s=set(b.pop('row_ids'));b['same_legacy_row_number']=len(set(k for k in pools if role[k]=='old')&s)
 ctrln={t['id']:t for t in controls}
 ctrlunits=defaultdict(set)
 for zt in controls:
  v=ctrkey[zt["key"]];ctrlunits[v["group"],v["k"]].add(v["expected"])
 assert len(ctrlunits)==16 and all(v=={'Y','N'} for v in ctrlunits.values())
 assert len(rows)==818 and len(set(idsmap))==850
 ordered=sorted(registry,key=lambda r:(r['part']!='control',sha('ties-sort/'+r['id'])))
 out=dict(input_sources=used,archive_hashes=rawfiles,renderer={rel(p):hfile(p) for p in [S/'j1.py',S/'assets.py',S/'replay.py',j1.UP]},batches=batches,previous_entries=sum(x['entries'] for x in batches.values()),previous_unique=len(index),overlap=overlap,n_overlap=len(overlap),counts=extra,control=len(controls),roles=Counter(role.values()),requested=len(registry),n_tokens=sum(x['n'] for x in registry),maximum=max(x['n'] for x in registry),run=(B/'run-id.txt').read_text().strip(),checks=dict(safe_old=True,safe_fresh=True,special_tokens_ok=True,identical_render=True,truncations=0,no_external_judges=True),digests={})
 for path,value in [('inputs/ids.json',idsmap),('inputs/jobs.json',ordered),('private/ties.json',rows),('private/controls.json',controls)]:
  out['digests'][path]=write(path,value,pretty=False)
 write('checks/binding.json',out)
 print(canon({k:v for k,v in out.items() if k not in ['input_sources','archive_hashes','digests','renderer']}))
 if overlap:raise SystemExit('REUSE_REQUIRED')
if __name__=='__main__':main()
