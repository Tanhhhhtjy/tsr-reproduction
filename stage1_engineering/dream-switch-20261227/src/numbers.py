"""Read the Markdown back and check the five numeric tables against unrounded values."""
import sys,re,json,hashlib
from pathlib import Path
D=Path(__file__).resolve().parents[1]
assert __debug__ and sys.flags.isolated
r=json.loads((D/'summary.json').read_bytes());d=r['stats'];n=d['all'];arms=('BB','BT','TB','TT')
z=json.loads((D/'checks/channels.json').read_bytes())['stats']['all']
pairs=n['choice']
tables=[]
for x in (D/'REPORT.md').read_text().splitlines():
 if x.startswith('|---'):tables.append([])
 elif x.startswith('|') and (x.split('|')[2].startswith('约') or any(k.isdigit()for k in x.split('|')[2])):tables[-1].append([float(t)for t in re.findall(r'[+\-]?\d+(?:\.\d+)?','|'.join(x.replace('−','-').split('|')[2:]))])
def get(q,names):return [float(f'{100*q[s]:.2f}')for s in names.split()]
w=[]
w.append([get(v,'first later full normal')+[v['total_correct'],v['correct_4']]for v in (n['methods'][k]for k in arms)])
w.append([get(v,'mean lo hi')+[v['up'],v['down']]for v in (r['contrast'][k] for k in ['TT-BB','BT-BB','BT-TT','TB-BB','TB-TT'])])
w.append([sum([get(m['methods'][k],'full')for k in arms],[])+get(m['effect'],'first later')for m in (d[x]for x in ('all','leading_Count','leading_Color','op_addition','op_subtraction','rule_band','rule_lookup'))])
w.append([[get(z['factors'][a+'_'+field],which)[0]for a in 'BT']for field in ('Color','Count')for which in ['valid','conditional']])
w.append([get(pairs[a],'wrong1_available wrong1_chosen correct_rejected any_strict correct_wrong1 opposite')for a in ('BB/BB','BB/OO')])
assert len(w)==len(tables)
for i,(x,y)in enumerate(zip(w,tables)):
 assert x==y,(i,x,y)
print('Markdown OK',len(w),sum(len(row)for body in w for row in body),hashlib.sha256((D/'REPORT.md').read_bytes()).hexdigest())
