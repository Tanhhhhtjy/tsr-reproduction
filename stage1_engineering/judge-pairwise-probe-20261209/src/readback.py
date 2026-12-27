from paths import *
from pairprobe import read_marks,read_row,tokenizer,CAP,DIGITS
import numpy as np,re,torch
from safetensors import safe_open
from scipy.special import logsumexp
def independent(ids):
    """Find indices from token boundaries first, then check the unique literal mark in decoded text."""
    decode=lambda ts:tokenizer().decode(ts,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    raw=ids[:-1] if ids[-1] in (151643,151645) else ids
    s=decode(raw)
    markers=list(re.finditer(r'(?<!\w)Score (A|B):',s))
    if [m[1] for m in markers]!=['A','B']:return None
    out=[]
    for m in markers:
        found=[]
        for j,t in enumerate(raw):
            if t not in DIGITS:continue
            prefix=decode(raw[:j])
            if not prefix.startswith(s[:m.end()]):continue
            if prefix[m.end():].strip(' \t') or not s.startswith(prefix+str(t-15)):continue
            after=s[len(prefix)+1:]
            if after and not (after[0].isspace() or (after[0] in '.,;:!?)' and not after[1:2].isdigit())):continue
            found.append(j)
        if len(found)!=1:return None
        out+=found
    return tuple(out)
def main(stage):
    torch.set_num_threads(1); pinvalue=pin();result={};snap={}
    expected=rows(stage);start=time.monotonic()
    for i,r in enumerate(expected):
        if stage=='formal' and i%25==0:
            save(RUN/'progress.json',dict(stage='cpu_readback',sealed=len(expected),verified=i,total=len(expected),eta_seconds=(time.monotonic()-start)*(len(expected)-i)/i if i else None,utc=utc(),gpu_seconds=read(RUN/'resource-ledger.json')['gpu_seconds']))
        k=key(r);d=RUN/'raw'/stage/k;rc=read(d/'receipt.json');ids=rc['output_ids'];f=d/'logits.safetensors'
        assert rc['protocol']==pinvalue and rc['layout']==r and rc['raw_sha256']==sha(f)
        eos=(151643,151645)
        assert 1<=len(ids)<=CAP and not any(t in eos for t in ids[:-1]) and ((rc['stop']=='EOS' and ids[-1] in eos) or (rc['stop']=='CAP' and len(ids)==CAP and ids[-1] not in eos))
        mk=read_marks(ids);assert mk==independent(ids)
        with safe_open(f,framework='pt',device='cpu') as z:
            vals=z.get_tensor('logits');assert vals.shape==(len(ids),152064) and vals.argmax(1).tolist()==ids and torch.isfinite(vals).all()
            marks=[]
            for j in mk or ():
                v=vals[j].double().numpy()
                a,mass=read_row(v,ids[j],1);b,_=read_row(v,ids[j],3);six=v[15:21]
                assert abs(mass-np.exp(logsumexp(six)-logsumexp(v)))<1e-12
                for t,u in [(1,a),(3,b)]:
                    assert abs(u-sum(i*np.exp(x/t-logsumexp(six/t)) for i,x in enumerate(six)))<1e-11
                marks.append(dict(index=j,digit=ids[j]-15,u1=a,u3=b,Z=mass))
        text=tokenizer().decode(ids,skip_special_tokens=True,clean_up_tokenization_spaces=False)
        result[k]=dict(panel=r['panel'],pair_id=r['pair_id'],order=r['order'],marks=marks,stop=rc['stop'],tokens=len(ids),text=text)
        snap[k]=[sha(d/'receipt.json'),rc['raw_sha256']]
    n=sum(len(r['marks'])==2 for r in result.values())
    save(RUN/f'{stage}-readouts.json',result);save(RUN/f'{stage}-raw-index.json',snap)
    save(RUN/f'{stage}.json',dict(valid=n,total=len(result),independent_positions_and_utilities=True,verified_all_logits=True,protocol=pinvalue,readout_sha256=sha(RUN/f'{stage}-readouts.json')))
if __name__=='__main__':main(sys.argv[1])
