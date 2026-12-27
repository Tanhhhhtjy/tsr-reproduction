"""Make sure every table number in the original matched report agrees with the machine artifact."""
import json,re
from pathlib import Path
R=Path(__file__).resolve().parents[1]
m=json.loads((R/'results.json').read_bytes())
s=(R/'PAIRED.md').read_text()
tables=[list(map(int,re.findall(r'\| (\d+) ',r))) for r in s.splitlines() if r.startswith('|') and re.search(r'\| \d+ ',r)]
g=json.loads((R/'coverage.json').read_bytes())
for line,kv in zip(tables[:3],[g['ours']['secondary']['shape'],g['ours']['secondary']['at2500'],g['collab']['secondary']['shape']]):
 assert line==[kv[k] for k in ['ab','a','b','none']]
for line,(part,name) in zip(tables[3:],[('all','a_paired'),('all','b_paired'),('cap_sensitivity','a_paired'),('cap_sensitivity','b_paired'),('all','nearest'),('cap_sensitivity','nearest')]):
 assert line==[m[part][name][k] for k in ['n','primary','positive','reversed','both_tie','other']]
assert len(tables)==9
print('9 matched-panel report rows verified')

