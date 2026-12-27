"""Formula, tie/missing, semantic and route boundary checks without reading model outputs."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from summarize import call,route,paired,compare
sys.path.insert(0,str(SELF/'src'))
import design
from transformers import AutoTokenizer
def main():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    pin=package_pin();tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    for text,expected in [('Score: 4',4),('Check 3\nScore: 1\nScore: 5',1),('Score: 3.5\nScore: 4',4),('End Score: 3',None),('Score: 0 ',0),('Score: 5/5',None),(' Score: 5',None),('Score: 10',None),('Score: 5.\nCheck',5),('Score: 4e2',None)]:
        m=design.first_score(tok,tok.encode(text,add_special_tokens=False));assert (m[1] if m else None)==expected
    for n,v,result in [(96,730,'HIGH'),(95,768,'INTERMEDIATE'),(96,729,'INTERMEDIATE'),(51,615,'INTERMEDIATE'),(192,614,'LOW'),(50,768,'LOW')]:
        assert route(n,v)==result
    assert not call([.5,.5],0) and not call([None,1],1) and call([0.,1.],1)
    c=paired([True,True,False,True],[True,False,True,False])
    assert [c[x] for x in ('gain','loss','both','neither','p_two','p_greater')]==[2,1,1,0,1.,.5]
    n=read(P/'layout-bindings.json');deltas={r['new_tokens']-r['old_tokens'] for r in n}
    assert len(deltas)==1 and len(n)==776
    d=read(P/'truth.json');sources={}
    for r in d:
        if r['group']=='closed':sources.setdefault(r['source'],[]).append((r['variant'],r['winner_slot']))
    assert len(sources)==192 and all({v for v,w in a}=={0,1} and {w for v,w in a}=={0,1} for a in sources.values())
    write(P/'static-checks.json',dict(protocol=pin,parser_fixtures=10,route_fixtures=6,tie_missing_and_paired=True,old_new_delta=next(iter(deltas)),truth_flipped_sources=192,model_loaded=False))
if __name__=='__main__':main()
