"""Verify all eight additional mechanical directions independently from full BF16 logits."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import numpy as np,torch
from safetensors.torch import load_file
from tokenizers import Tokenizer
from scipy.special import softmax,logsumexp
def main():
    assert os.environ['CUDA_VISIBLE_DEVICES']==''
    torch.set_num_threads(1)
    a=P/'anchors';cfg=read(a/'protocol-draft.json');af=read(REV/'amendment/freeze.json')
    assert sha(a/'protocol-draft.json')==af['anchor_spec']
    leases={r['id']:r for r in read(a/'resource-ledger.json')['leases']}
    tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    dec=lambda ids:tok.decode(ids,skip_special_tokens=False)
    inp=a/'inputs';assert all(sha(inp/k)==sig for k,sig in cfg['new_package'].items())
    xx=np.memmap(inp/'ids.bin','<i4','r');mm=np.memmap(inp/'mask.bin','u1','r')
    vals={};hashes={}
    idx=read(inp/'index.json');assert len(idx)==8 and {r['key'] for r in idx}=={d.parent.name for d in (a/'raw').glob('*/receipt.json')}
    for row in idx:
        k=row['key'];d=a/'raw'/k;rc=read(d/'receipt.json');blob=d/'logits.safetensors';h=sha(blob);i=row['offset'];n=row['length']
        assert h==rc['raw_sha256'] and rc['protocol']==af['anchor_spec'] and rc['base']==cfg['model']['manifest'] and rc['layout']==row['layout']==layout_hash(xx[i:i+n].tolist(),mm[i:i+n].tolist())
        l=leases[rc['lease']];assert l['uuid']==rc['uuid'] and l['utc_start']<=rc['utc']<=l['utc_end'] and not l['initial_pids']
        ids=rc['output_ids'];T=load_file(str(blob))['logits']
        assert list(T.shape)==[len(ids),152064] and T.argmax(1).tolist()==ids and torch.isfinite(T).all() and not set(ids[:-1])&set(EOS)
        assert rc['stop']==('EOS' if ids[-1] in EOS else 'CAP') and (ids[-1] in EOS or len(ids)==192)
        hits=[j for j,c in enumerate(ids) if c in range(15,21) and re.search(r'Score:\s*\Z',dec(ids[:j]))]
        v=z=None
        if hits:
            arr=T[hits[0]].double().numpy();dig=arr[15:21]
            v=float(np.dot(softmax(dig/3),np.arange(6)));z=float(np.exp(logsumexp(dig)-logsumexp(arr)))
        hashes[k]=dict(receipt=sha(d/'receipt.json'),logits=h)
        vals[k]=dict(u=v,Z=z,tokens=len(ids),stop=rc['stop'],hits=hits)
    rows=[]
    for r in read(a/'truth.json'):
        scores=[vals[k]['u'] for k in r['keys']];i=r['winner_slot']
        rows.append(dict(id=r['id'],scores=scores,winner=i,ok=None not in scores and scores[i]>scores[1-i]))
    seal(a/'results.json',dict(n=4,correct=sum(r['ok'] for r in rows),rows=rows,directions=vals,hashes=hashes,expected_input=cfg['new_package'],cpu_script=sha(Path(__file__))))
if __name__=='__main__':main()
