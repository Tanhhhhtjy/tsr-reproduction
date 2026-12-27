import json,hashlib
from pathlib import Path
p=Path(__file__).resolve().parents[1]
def read(n):return json.loads((p/n).read_bytes())
def sha(n):return hashlib.sha256((p/n).read_bytes()).hexdigest()
r=read('summary.json');a=read('checks/independent.json');d=r['by'];u=d['all']
assert a['pass_exact'] and a['file']==sha('summary.json') and not a['sensitivity_flips']
assert a['code']==sha('src/verify.py') and r['rows']==sha('checks/rows.json')
assert sum(a['positions'].values())==71241 and a['full_distributions']==556
text=(p/'REPORT.md').read_text()
rows=[]
for l in text.splitlines():
 if l.startswith('|') and l.split('|')[2][0].isdigit():
  rows.append([float(x.replace('−','-').replace(',','').replace('约 ','')) for x in l.split('|')[2:-1]])
assert len(rows)==23
for i,k in enumerate('header broken space symbol number cap letter stop nl end'.split()):
 b=u['breakdown'][k];v=[b[c]['n'] for c in 'HR']+[b[c]['delta']/139 for c in 'HR']+[b['contributes']]
 assert [round(x,3) for x in v]==rows[i]
for i,k in enumerate('full live body retain letters minus1 minus5'.split(),10):
 b=u['accounting'][k];assert [round(b['mean'],3),b['positive'],d['orig_r']['accounting'][k]['positive'],b['agree']]==rows[i]
for i,k in enumerate('matched orig_h orig_r unknown past current'.split(),17):
 b=d[k]['accounting'];assert [d[k]['n']]+[round(b[c]['mean'],2)for c in ('body','retain')]+[b[c]['positive']for c in ('retain','minus5')]==rows[i]
for k in ('max1','max5'):assert f"{u['mag'][k]/u['mag']['total']:.2%}" in text
assert u['middle']['all_has_alt']['opposite']==2 and u['middle']['all_body']['n']==275
print(json.dumps(dict(report_sha=sha('REPORT.md'),rows=len(rows),ok=True)))
