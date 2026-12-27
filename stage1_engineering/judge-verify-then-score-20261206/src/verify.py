"""Independently replay archived tensors on CPU, retaining each natural first-score location."""
from pathlib import Path
import sys,re,json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
sys.path.insert(0,str(SELF/'src'))
import design
import torch,numpy as np
from transformers import AutoTokenizer
from safetensors.torch import load_file
from scipy.special import logsumexp

def run():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    torch.set_num_threads(1)
    pin=package_pin();proto=read(P/'protocol-draft.json');d=P/'inputs';bank=read(d/'index.json')
    assert all(sha(d/name)==h for name,h in proto['new_package'].items())
    for orig,h in proto['inputs'].items():
        path=ROOT/orig
        if path.name=='PROBE.md':
            archived=(P/'provenance/PROBE.frozen.md').read_bytes()
            assert (P/'provenance/PROBE.appended.md').read_bytes().startswith(archived) and sha(P/'provenance/PROBE.frozen.md')==h
        else:assert sha(path)==h,orig
    assert sha(P/'truth.json')==proto['labels_sha256'] and sha(P/'layout-bindings.json')==proto['layout_manifest']
    assert set(i['key'] for i in bank)==set(f.parent.name for f in (P/'raw').glob('*/receipt.json')) and len(bank)==776
    ids=np.memmap(d/'ids.bin','<i4','r');masks=np.memmap(d/'mask.bin','u1','r')
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    dec=lambda ids:tok.decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    vals={};sigs={};maxerr=0.;ntot=0
    for row in bank:
        k=row['key'];folder=P/'raw'/k
        path=folder/'receipt.json';r=read(path);blob=folder/'logits.safetensors';toks=r['output_ids'];eos=toks[-1] in EOS
        a=row['offset'];b=a+row['length']
        assert r['protocol']==pin and r['base']==proto['model']['manifest'] and r['layout']==row['layout']==layout_hash(ids[a:b].tolist(),masks[a:b].tolist())
        assert (r['key'],r['group'])==(k,row['group']) and r['raw_sha256']==sha(blob)
        tensor=load_file(str(blob))['logits']
        assert tensor.shape==(len(toks),152064) and tensor.argmax(1).tolist()==toks and torch.isfinite(tensor).all()
        assert len(toks)<=CAP and (eos or len(toks)==CAP) and r['stop']==('EOS' if eos else 'CAP') and not set(toks[:-1]) & set(EOS)
        ids_out=toks[:-1] if eos else toks;text=dec(ids_out)
        mark=design.first_score(tok,ids_out)
        # Independent line/position reconstruction, without using the primary regex or its captured group.
        offsets=[];scanned=0
        for line in text.split('\n'):
            if line.startswith('Score: ') and len(line)>7 and line[7] in '012345':
                rem=line[8:]
                ok=(not rem or rem[0].isspace() or (rem[0] in '.,;:!?)' and (len(rem)==1 or not rem[1].isdigit())))
                if ok:offsets.append((scanned+7,int(line[7])))
            scanned+=len(line)+1
        val=dict(group=row['group'],stop=r['stop'],n=len(toks),mark=None,digit=None,u=None,Z=None,terminal_line=False,number_of_marks=len(offsets),last_line_u=None,last_line_at=None,check_before_first=False,tokens_after_first_digit=None)
        if not offsets:assert mark is None
        else:
            posi,digit=offsets[0]
            ix=next(i for i,t in enumerate(ids_out) if t==digit+15 and dec(ids_out[:i])==text[:posi])
            assert mark==(ix,digit)
            logits=tensor[ix].double().numpy();u,z,ps=design.distribution(logits)
            s=logits[15:21];nn=logsumexp(s);p6=np.exp(s-nn)
            err=max(abs(p6@np.arange(6)-u),abs(np.exp(nn-logsumexp(logits))-z),np.max(abs(ps-p6)))
            assert err<=1e-12;maxerr=max(maxerr,float(err))
            exact=re.search(r'(?:^|\n)Score: ([0-5])\Z',text.rstrip())
            if exact:
                last_digit=int(exact[1]);j=next(i for i,t in enumerate(ids_out) if t==15+last_digit and dec(ids_out[:i])==text[:exact.start(1)])
                val.update(last_line_u=design.distribution(tensor[j].double().numpy())[0],last_line_at=j)
            val.update(u=u,Z=z,digit=digit,mark=ix,terminal_line=val['last_line_at']==ix,probabilities=ps.tolist(),check_before_first=bool(text[:posi-7].strip()),tokens_after_first_digit=len(ids_out)-ix-1)
        vals[k]=val;sigs[k]=dict(receipt=sha(path),tensor=r['raw_sha256']);ntot+=len(toks)
    seal(P/'readouts.json',vals);seal(P/'receipt-hashes.json',sigs)
    write(P/'verification.json',dict(protocol=pin,inputs_rehashed=len(proto['inputs']),directions=len(sigs),logit_rows=ntot,vocab=152064,full_tensor_finite=True,all_argmax_and_stops_checked=True,two_parser_disagreements=0,max_expected_mass_error=maxerr,readouts_sha256=sha(P/'readouts.json'),raw_index_sha256=sha(P/'receipt-hashes.json')))
if __name__=='__main__':run()
