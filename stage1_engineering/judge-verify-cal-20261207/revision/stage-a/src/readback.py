"""CPU replay of every generated token, its complete logits and its first Score position."""
from pathlib import Path
import sys, os
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
sys.path.insert(0,str(REV/'amendment'))
from contract import fields, field_on_open, marks, utility
import numpy as np, torch
from scipy.special import logsumexp
from tokenizers import Tokenizer
from safetensors.torch import load_file
from concurrent.futures import ThreadPoolExecutor

def main():
    assert os.environ['CUDA_VISIBLE_DEVICES']==''
    torch.set_num_threads(1)
    assert (REV/'amendment/freeze.json').exists()
    pin=package_pin(); cfg=read(REV/'protocol.json'); bank=P/'inputs'
    truth=read(P/'truth.json')
    assert sha(P/'truth.json')==cfg['truth_sha'] and sha(P/'layout-bindings.json')==cfg['layout_sha']
    for path,sig in cfg['pins'].items():assert sha(ROOT/path)==sig,path
    for name,sig in cfg['new_package'].items():assert sha(bank/name)==sig
    index=read(bank/'index.json'); assert len(index)==1454 and {r['key'] for r in index}=={f.parent.name for f in (P/'raw').glob('*/receipt.json')}
    leases={z['id']:z for z in read(P/'resource-ledger.json')['leases']}
    xx=np.memmap(bank/'ids.bin','<i4','r'); masks=np.memmap(bank/'mask.bin','u1','r')
    tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    decode=lambda ids:tok.decode(ids,skip_special_tokens=False)
    def one(row):
        key=row['key'];d=P/'raw'/key;rc=d/'receipt.json';blob=d/'logits.safetensors';r=read(rc)
        assert r['protocol']==pin and r['base']==cfg['model']['manifest'] and r['key']==key and r['group']==row['group'] and sha(blob)==r['raw_sha256']
        i=row['offset'];j=i+row['length'];assert r['layout']==row['layout']==layout_hash(xx[i:j].tolist(),masks[i:j].tolist())
        lease=leases[r['lease']];assert not lease['initial_pids'] and lease['uuid']==r['uuid'] and lease['utc_start']<=r['utc']<=lease['utc_end']
        ids=r['output_ids'];T=load_file(str(blob))['logits']
        assert T.shape==(len(ids),152064) and T.argmax(1).tolist()==ids and torch.isfinite(T).all().item()
        eos=ids[-1] in EOS
        assert not set(ids[:-1]).intersection(EOS) and len(ids)<=CAP and (eos or len(ids)==CAP) and r['stop']==('EOS' if eos else 'CAP')
        e=ids[:-1] if eos else ids;hits=marks(e,decode)
        assert hits==[i for i,v in enumerate(e) if 15<=v<=20 and decode(e[:i]).rstrip().endswith('Score:')]
        body=decode(e[:hits[0]]).rsplit('Score:',1)[0] if hits else decode(e)
        v=dict(group=row['group'],tokens=len(ids),stop=r['stop'],hits=hits,u3=None,u1=None,Z=None,digit=None,any_field=field_on_open(decode(e)),bytes=blob.stat().st_size,peak=r['peak_reserved'],max_error=0.)
        if hits:
            j=hits[0];arr=T[j].double().numpy()
            u,z=utility(arr,3);u1,_=utility(arr,1);ds=arr[15:21];lse=logsumexp(ds)
            errors=[abs(z-np.exp(lse-logsumexp(arr)))]
            for tau,vv in [(1,u1),(3,u)]:
                alt=np.dot(np.arange(6),np.exp(ds/tau-logsumexp(ds/tau)));errors.append(abs(alt-vv))
            assert max(errors)<1e-12
            v.update(u3=u,u1=u1,Z=z,digit=e[j]-15,max_error=float(max(errors)))
        if key in truth['closed']:
            m=truth['closed'][key]
            v['fields']=fields(body,m['family'],m['question'],m['target'],m['gold'],m['style'])
        return key,v,dict(receipt=sha(rc),logits=r['raw_sha256'])
    vals={};hashes={}
    with ThreadPoolExecutor(max_workers=4) as ex:
        for key,v,h in ex.map(one,index):vals[key]=v;hashes[key]=h
    seal(P/'readouts.json',vals);seal(P/'raw-hashes.json',hashes)
    seal(P/'verification.json',dict(status='VERIFIED',n=len(vals),tokens=sum(r['tokens'] for r in vals.values()),bytes=sum(r['bytes'] for r in vals.values()),worst_numeric_error=max(r['max_error'] for r in vals.values()),peak_reserved_bytes=max(r['peak'] for r in vals.values()),source_pins=len(cfg['pins']),hashes=sha(P/'raw-hashes.json'),readouts=sha(P/'readouts.json'),protocol=pin,script=sha(Path(__file__))))
if __name__=='__main__':main()
