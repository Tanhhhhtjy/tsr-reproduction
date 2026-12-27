import sys,os,json,hashlib
from pathlib import Path
R=Path(__file__).resolve().parents[1]
r=lambda f:json.loads((R/f).read_bytes())
s=r('checks/cells.json')
def pack(k,title,hint,down=False):
 d=s[k];c=d['counts']
 return dict(title=title,hint=hint,down=down,b=d['B'],c=[[c[key][str(j)]for j in [-1,0,1]]for key in 'HB?'])
data=[pack('qualified','交出了合格示范','单看这份示范两人都认可'),pack('supported','拿到有三重支持的训练对','示范好，反例差，放在一起也选示范'),
 pack('opposite','三项都指向原来放反','示范差，反例好，放在一起也选反例',True),pack('wins_R','示范胜过反例','只看两份放在一起的结果'),pack('loses_R','反例胜过示范','只看两份放在一起的结果',True)]
v=(R/'src/view.html').read_text().replace('@DATA@',json.dumps(data,ensure_ascii=False,separators=(',',':'))).replace('@CODE@',(R/'src/range.js').read_text())
assert not any(x in v for x in ['http://','https://','@CODE@','@DATA@']) and v.count('<script')==2
p=R/'index.html';b=v.encode()
if p.exists():assert p.read_bytes()==b
else:
 assert not (R/'SHA256SUMS').exists()
 with p.open('xb')as f:f.write(b)
print(hashlib.sha256(b).hexdigest())
