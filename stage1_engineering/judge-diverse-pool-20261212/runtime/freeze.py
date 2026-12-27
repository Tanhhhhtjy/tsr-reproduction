import datetime, pathlib, hashlib, json, subprocess, sys
from pathlib import Path
def digest(f):
    with open(f,'rb') as q:return hashlib.file_digest(q,'sha256').hexdigest() if hasattr(hashlib,'file_digest') else hashlib.sha256(q.read()).hexdigest()
def data(f):return json.loads(Path(f).read_bytes())
def rows(f):return [json.loads(l) for l in Path(f).read_text().splitlines()]
def save(f,x):Path(f).write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def now():return datetime.datetime.now(datetime.timezone.utc).isoformat()
draft='accepted-draft/protocol-draft.json'
a=data(draft)
assert digest(draft)=='3751456d1b223202657675d0ed3203fe871ff27bdb174d63b939712116af97d6'
for n in ['build_bundle','write_protocol']:
    subprocess.run([sys.executable,'-B','src/'+n+'.py'],check=True)
b=data('protocol-draft.json')
new=b['pins'];old=a['pins']
assert old.keys()==new.keys()
diff=[k for k in old if old[k]!=new[k]]
assert all(k.split('20261212/')[-1] in ['src/design.py','src/write_protocol.py','src/check.py','inputs/prompts.jsonl','inputs/generation.jsonl','checks/layout.json'] for k in diff)
a.update(version=b['version'],status='FROZEN',launch_allowed=True,pins=new)
a['generation']['brief_suffix']='\n\nAnswer in at most three sentences.'
assert a==b
d=0
for r,s in zip(rows('accepted-draft/inputs/generation.jsonl'),rows('inputs/generation.jsonl')):
    if r['slot']==5:
        assert r['prompt_ids_sha256']!=s['prompt_ids_sha256']
        for k in ['prompt_ids_sha256','input_tokens']:r[k]=s[k]
        d+=1
    assert r==s
assert d==24
with open('checks/cpu.log','w') as f:subprocess.run(['bash','src/check.sh'],stdout=f,stderr=subprocess.STDOUT,check=True)
cpu=json.loads(Path('checks/cpu.log').read_text().splitlines()[-1])
assert cpu['tests']==16 and cpu['failures']==cpu['errors']==0
save('checks/verification.json',dict(**cpu,cpu_log_sha=digest('checks/cpu.log'),status='PRELAUNCH_PASSED',utc=now()))
save('freeze.json',dict(protocol_sha256=digest('protocol-draft.json'),accepted_draft=digest(draft),authorization=digest('../../analysis/judge-diverse-pool-20261212/ACCEPTANCE.md'),changed_pins=diff,changed_jobs=d,other_jobs_identical=120,cpu=cpu,utc=now()))
print(Path('freeze.json').read_text())
