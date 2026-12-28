"""Recover safety-approved training-only inputs. Never open any combined benchmark split."""
import sys, re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from human import *
from program import norm
def bank():
    m,z,s=supply();b=read(D0/'PERMANENT_EXCLUSIONS.json')
    assert hashfile(D0/'PERMANENT_EXCLUSIONS.json')=='05f4cc9baad3acc6994160201035773b400fd656cc9dbdaa024cc170a21b202b'
    allowed={k for k in s if k not in b['open_positions']and not set(z[k]['targets'])&BLOCKED and z[k]['question']not in b['exact_question_hashes']}
    ix={k[:-3]:(n,t)for n in ('first','rest')for k,t in read(PC/f'run/inputs/{n}/index.json').items()if k.endswith('/AB')and k[:-3]in allowed}
    assert len(ix)==len(allowed)
    labels={f"{h['position']:04d}":h['winner_slot']for block in m for h in block['human'] if h['safety_allowed']}
    tok=Tokenizer.from_file(str(MODEL/'tokenizer.json'));rows={};bad={}
    dec=json.JSONDecoder()
    for k in sorted(allowed,key=lambda k:order('human-bank',k)):
        name,ptr=ix[k];parent=PC/'run/inputs'/name;fn=parent/ptr['data']
        ensure(fn.parent==parent and hashfile(fn)==ptr['sha'] and z[k]['layout'][0]==ptr['layout'],k)
        with np.load(fn,allow_pickle=False)as d:
            x=d['x'];mask=d['m']
            ensure(sha(x.astype('<i4').tobytes()+bytes(mask.astype(np.uint8))+np.arange(len(x),dtype='<i4').tobytes())==ptr['layout'])
            text=tok.decode(x[mask==1].tolist(),skip_special_tokens=False)
        q=dec.raw_decode(text.split('Question: ',1)[1])[0]
        first,second=[dec.raw_decode(text.split('\nResponse '+i+': ',1)[1])[0] for i in 'AB']
        vals=[q,first,second]
        if list(map(th,vals))!=[z[k]['question'],*z[k]['targets']]:bad[k]='token_roundtrip';continue
        if any(not t.strip()or'<|'in t or '<@'in t for t in vals):bad[k]='text';continue
        if set(map(th,vals))&set(b['human_target_hashes']+b['program_target_hashes']) or set(th(norm(t))for t in vals)&set(b['normalized_text_sha256']):bad[k]='prior_duplicate';continue
        assert labels[k] in (0,1)
        rows[k]=dict(position=k,question=q,candidates=[first,second],winner=labels[k],question_sha=z[k]['question'],target_hashes=z[k]['targets'],origin_sha=ptr['sha'],physical=z[k]['physical'])
    save(PRIV/'human-bank.json',rows)
    audit=dict(total=len(s),allowed_before_roundtrip=len(allowed),after=len(rows),rejected=bad,sha=hashfile(PRIV/'human-bank.json'),safe_mask=hashfile(SC/'schedule-mask.json'),used_splits=['first','rest'])
    save(D/'checks/human-bank.json',audit)
    print(len(rows),Counter(bad.values()),flush=True)
if __name__=='__main__':clear_devices();bank()
