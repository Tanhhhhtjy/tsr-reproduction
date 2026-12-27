"""Integrity and navigation only."""
from pathlib import Path
import sys,re,hashlib,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def main():
    pins={};links=0
    for t in ('sealed','analysis-inputs','independent'):
        x=load(t+'.json')
        for k,v in x.get('pins',x.get('inputs',{})).items():
            if k in pins:assert pins[k]==v
            pins[k]=v
    for k,v in pins.items():assert sha((P/k).read_bytes())==v,k
    pages=sorted(A.glob('*.md'))+sorted(R.glob('*.md'))
    for p in pages:
        for s in re.findall(r'\]\(([^)]*)\)',p.read_text()):
            k=(p.parent/s).resolve()
            assert k.is_relative_to(P) and (k.is_file() or k==R/'SHA256SUMS'),s
            links+=1
    x=load('results.json')
    assert x['main']['flag']==[8,5,11] and x['main']['keep']==[26,70,19] and load('independent.json')['ok']
    assert load('rank.json')['strict']['strict']['matched']['w']==20 and x['fixed_R']['exact_alerts']==0
    assert x['main']['p_equal_harm']>.05 and x['matched']['upper']>.05 and x['route']=='NO_SUPPORTED_ALERT'
    report=dict(route=x['route'],n=x['main']['n'],primary=x['main'],matched_p=x['matched']['upper'],matched_E=x['matched']['expect'],
       status='archived development only',critical=x['subsets']['double_reverse'],assets=len(pins),verified=True,links=links,
       pages={str(t.relative_to(P)):sha(t.read_bytes())for t in pages},resources=x['resource'])
    print('summary',put('summary-check.json',report),'assets',len(pins),'links',links)
    rawdata=(json.dumps(report,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    p=R/'summary.json'
    if not p.exists():
        with p.open('xb')as f:f.write(rawdata)
    assert p.read_bytes()==rawdata
if __name__=='__main__':main()
