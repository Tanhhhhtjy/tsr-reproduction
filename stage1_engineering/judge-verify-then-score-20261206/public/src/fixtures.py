"""Readout / cutoffs / tie, cap and bootstrap sanity checks, independent of probe outcomes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from readout import marks,alternate_marks,probabilities
from measure import pool_group,route,pred
from transformers import AutoTokenizer
from safetensors.torch import load_file
import torch
def main():
    pin=package_pin();assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True);decode=lambda ids:tok.decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    for text,want in [('Score: 5',[5]),('text. Score: 1.',[1]),('text\nScore:4',[4]),('Score: 2\nScore: 3',[2,3]),('score: 5',[]),('SCORE: 5',[]),('Score: 7',[]),('x Score:   0',[0]),('Score : 1',[])]:
        ts=tok.encode(text,add_special_tokens=False);m=marks(ts,decode);assert m==alternate_marks(ts,decode) and [ts[j]-15 for j in m]==want
    assert pred([None,2]) is None and pred([1,1]) is None and pred([4,5])==1
    for n,k,x in [(204,147,'MAINTAINED'),(203,147,'INTERMEDIATE'),(204,146,'INTERMEDIATE'),(190,150,'HARMED'),(205,130,'HARMED')]:assert route(n,k)==x
    g={'id':'unit','slots':[dict(nonblank=True,chars=n,strip_sha=str(i)) for i,n in enumerate([2501,2500,20,4,99,15,1])]}
    m=pool_group(g,[5.,5.,1.,2.,None,None,3.]);assert m['legal'] and m['pair']==[1,2] and m['overcap'] and not m['all_max_overcap'] and m['wide']
    g['slots'][1]['chars']=2501;assert not pool_group(g,[5.,5.,1.,2.,None,None,3.])['legal']
    r=read(P/'truth.json');assert len(r['public'])==287 and sum(r['short'] for r in r['public'])==115 and sum(r['near'] for r in r['public'])==73
    samples=sorted((P/'raw').glob('*/receipt.json'))[:6];assert len(samples)==6
    torch.set_num_threads(1)
    for f in samples:
        rr=read(f);v=load_file(str(f.parent/'logits.safetensors'))['logits']
        assert sha(f.parent/'logits.safetensors')==rr['raw_sha256'] and v.shape==(len(rr['output_ids']),152064) and v.argmax(1).tolist()==rr['output_ids']
    write(P/'checks.json',dict(status='VERIFIED',protocol=pin,readout_fixtures=9,route_boundaries=5,tie_and_overcap_cases=True,early_tensor_argmax_hashes=[sha(f) for f in samples],all_initial_bindings_verified=True))
if __name__=='__main__':main()
