"""Full CPU audit of the generated token IDs, logits, prompt and model bindings."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from readout import marks, alternate_marks, probabilities
import numpy as np,torch
from scipy.special import logsumexp
from safetensors.torch import load_file
from transformers import AutoTokenizer
def main():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    pin=package_pin();proto=read(P/'protocol-draft.json');d=P/'inputs'
    for path,sig in proto['pins'].items():
        f=ROOT/path
        if f.parent==ROOT/'analysis/judge-verify-then-score-20261206':f=P/'provenance'/f.name
        assert sha(f)==sig,path
    assert sha(P/'truth.json')==proto['metadata_sha'] and sha(P/'layout-bindings.json')==proto['layout_sha']
    assert sha(CLOSED/'evidence-index.json')==read(P/'freeze.json')['original_artifact_index']
    assert sha(P/'src/worker.py')==proto['worker_sha']
    assert all(sha(d/k)==h for k,h in proto['new_package'].items())
    bank=read(d/'index.json');ids=np.memmap(d/'ids.bin','<i4','r');mask=np.memmap(d/'mask.bin','u1','r')
    assert len(bank)==686 and {r['key'] for r in bank}=={f.parent.name for f in (P/'raw').glob('*/receipt.json')}
    torch.set_num_threads(1);tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False);dec=lambda v:tok.decode(v,clean_up_tokenization_spaces=False,skip_special_tokens=False)
    vals={};hashes={};tot=0;err=0.
    leases={z['id']:z for z in read(P/'resource-ledger.json')['leases']}
    for r in bank:
        k=r['key'];dd=P/'raw'/k;f=dd/'receipt.json';z=read(f);blob=dd/'logits.safetensors'
        a=r['offset'];b=a+r['length']
        assert z['group']==r['group'] and z['key']==k and z['protocol']==pin and z['base']==proto['model']['manifest'] and z['raw_sha256']==sha(blob)
        assert z['layout']==r['layout']==layout_hash(ids[a:b].tolist(),mask[a:b].tolist())
        lease=leases[z['lease']];assert lease['uuid']==z['uuid'] and lease['utc_start']<=z['utc']<=lease['utc_end']
        t=z['output_ids'];T=load_file(str(blob))['logits']
        assert T.shape==(len(t),152064) and T.argmax(dim=1).tolist()==t and torch.isfinite(T).all()
        eos=t[-1] in EOS;assert not set(t[:-1]).intersection(EOS) and len(t)<=CAP and (eos or len(t)==CAP) and z['stop']==('EOS' if eos else 'CAP')
        e=t[:-1] if eos else t;hits=marks(e,dec);assert hits==alternate_marks(e,dec)
        v=dict(key=k,group=r['group'],stop=z['stop'],tokens=len(t),hits=hits,u=None,Z=None,digit=None,at=None)
        if hits:
            j=hits[0];logits=T[j].double().numpy();u,mass,ps=probabilities(logits)
            lse=logsumexp(logits[15:21]);alt=np.exp(logits[15:21]-lse)
            emax=max(abs(alt@np.arange(6)-u),abs(np.exp(lse-logsumexp(logits))-mass),*np.abs(alt-ps))
            assert emax<=1e-12 and t[j] in range(15,21);err=max(err,float(emax))
            v.update(u=u,Z=mass,digit=t[j]-15,at=j,probabilities=ps)
        vals[k]=v;hashes[k]=dict(logits=z['raw_sha256'],receipt=sha(f));tot+=len(t)
    seal(P/'readouts.json',vals);seal(P/'raw-hashes.json',hashes)
    write(P/'verification.json',dict(status='VERIFIED',physical_inputs=len(bank),rehashed_source_bindings=len(proto['pins']),public=574,pool=112,full_vocab_width=152064,logit_rows=tot,token_or_marker_mismatches=0,largest_probability_error=err,readouts=sha(P/'readouts.json'),raw_manifest=sha(P/'raw-hashes.json'),protocol=pin))
if __name__=='__main__':main()
