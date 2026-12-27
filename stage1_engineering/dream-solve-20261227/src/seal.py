import os,hashlib,json,datetime,re,sys
from pathlib import Path
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
R=Path(__file__).resolve().parents[1];A=R.parent.parent/'analysis'/R.name
read=lambda f:json.loads((R/f).read_bytes())
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
s=read('summary.json');a=read('checks/independent.json');raw=read('raw/outputs.json')
assert a['verified'] and s['raw']==a['raw_hash']==sha(R/'raw/outputs.json')
assert a['protocol']==sha(R/'protocol.json')==read('freeze.json')['sha256']==s['protocol']
assert s['decision']==a['status']
assert s['output_tokens']==a['stats']['generated']
for p,h in read('protocol.json')['bindings'].items():assert sha(R/p)==h
assert read('progress.json')['stage']=='WRITTEN'
ledger={k:raw[k]for k in ['start','end','elapsed','cpu_s','peak_mib','n','training','runtime','cores','protocol']}
ledger.update(affinity_change=read("checks/processor.json"),nice=15,clock_label="wall of model worker")
ledger.update(api=0,gpu_seconds=0,real_answers=0,simulated_answers=128,max_tokens=8192,actual_with_eos=s['output_tokens'],technical_first_positions=2,command='../judge-stage1-20261119/rebuild/env/bin/python -IBu src/worker_nfs.py cpu')
p=R/'resource-ledger.json'
if p.exists():assert read(p)==ledger
else:
 with p.open('x')as fp:json.dump(ledger,fp,sort_keys=True,indent=2)
count=0
for p in [*A.glob('*.md'),*R.glob('*.md')]:
 for k in re.findall(r'\]\(([^)]+)\)',p.read_text()):
  assert(p.parent/k.split('#')[0]).exists(),(p,k)
  count+=1
assert count>=6
files=sorted(p for p in [*R.rglob('*'),*A.glob('*.md')] if p.is_file()and p.name!='SHA256SUMS'and not p.is_relative_to(R/'work'))
listing=''.join(sha(p)+'  '+os.path.relpath(p,R)+'\n'for p in files)
p=R/'SHA256SUMS'
if p.exists():assert p.read_text()==listing
else:
 with p.open('x')as f:f.write(listing)
print('checked',count,'links',len(files),'items',sha(p))
