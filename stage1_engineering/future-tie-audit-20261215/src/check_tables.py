from pathlib import Path
import re,json
R=Path(__file__).resolve().parents[1]
def get(p):return json.loads((R/p).read_bytes())
s=get('summary.json');t=s['main']
lines=[line for line in (R/'PRIMARY.md').read_text().splitlines() if line.startswith('|') and re.search(r'\| [0-9]+ \|',line)]
def numbers(row):return [int(z) for z in row.split('|') if z.strip().isnumeric()]
assert len(lines)==12
assert [numbers(l)[0] for l in lines[:5]]==[t['clear']['gain'],t['clear']['loss'],t['both_good'],t['both_fail'],t['uncertain']]
for c,row in zip('YNSU',lines[5:9]):
 assert numbers(row)==[t['transition'].get(c+d,0) for d in 'YNSU']+[t['D1'][c]]
for label,row in zip(['shorter_over100','near','longer_over100'],lines[9:]):
 a=s['groups'][label];assert numbers(row)==[a['n'],a['clear']['gain'],a['clear']['loss'],a['both_good'],a['both_fail'],a['uncertain']]
print('12 primary report lines match sealed receipts')

