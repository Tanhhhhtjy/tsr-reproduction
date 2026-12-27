"""A local, anonymous paired-outcome viewer, no requests, cookies, or content from untrusted questions."""
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def build():
 r=read(R/'run/results.json');audit=read(R/'checks/independent-all.json')
 assert audit['complete'] and audit['hash']==hfile(R/'run/results.json')
 anonymized={k:{t:{a:b for a,b in r['strata'][k][t].items()} if r['strata'][k][t] else None for t in ('cover','choose','miss')} for k in K}
 anonymized['all']={t:r['paired'][t] for t in ('cover','choose','miss')}
 safe=dict(paired=anonymized,n=r['n'],withdrawn=r['safety']['total'],review=r['review']['quality_ballots'],check=r['protocol'][:12])
 html=(R/'src/display.html').read_text()
 out=R/'index.html'
 text=html.replace('STUDY_DATA',json.dumps(safe,ensure_ascii=False))
 assert all(t not in text for t in ['STUDY_DATA','https://','http://','fetch(','src=','<iframe'])
 if out.exists():assert out.read_text()==text
 else:
  with out.open('x') as f:f.write(text)
 print(hfile(out))
if __name__=='__main__':build()
