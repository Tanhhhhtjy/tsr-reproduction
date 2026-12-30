"""One new train-only family, with no reuse of a D0..D5 text or source."""
from fit_common import *
from provision import registry,urls,unpack,names
from program import proxy,inspect,lexical
from tokenizers import Tokenizer
FAMILY_SEED='BlindCheck-Cal/Fit/20261230/v5/quorum4'
def build():
    original=F/'private/program.json'
    old=check_frozen(original,read(F/'protocol-draft.json')['train_pins']['program.json'])
    assert len(old)==576 and len({v['source']for v in old.values()})==288
    copy=COLD/'original-576.json';put(copy,original.read_bytes(),True)
    prior=read(D/'PERMANENT_EXCLUSIONS.json')
    ban,roots,sig,_=registry()
    ban.update(prior['normalized_text_sha256'])
    roots.update(prior['program_sources']+prior['program_roots'])
    assert not (set(prior['normalized_text_sha256'])&set().union(*(urls(u)for u in old.values())))
    frozen=set(ban)
    tk=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    samples=[]
    for i in range(24):
        for j in range(8192):
            r=proxy('quorum4',i,j,FAMILY_SEED)
            if not r or r['source']in roots or len(names(r))!=4 or names(r)&ban:continue
            if any(th(s)in sig for x in r['rows']for s in [x['question'],*x['slots']]):continue
            if any(map(lexical,r['rows'])):continue
            if any(len({len(tk.encode(s,add_special_tokens=False).ids)for s in x['slots']})!=1 for x in r['rows']):continue
            ban.update(names(r));samples.append(r);break
        else:raise ValueError('invalid quorum4 supply')
    proof=inspect(samples,tk)
    assert len(ban-frozen)==96 and len(set(v['source']for v in samples))==24
    add=unpack(samples)
    assert len(add)==48 and not old.keys()&add.keys()
    result={**old,**add}
    assert all(len({v['source']for v in result.values()if v['family']==u})==24 for u in OLD+PROXY+('quorum4',))
    assert Counter((v['family'],v['style'])for v in result.values())=={(u,v):12 for u in OLD+PROXY+('quorum4',) for v in STYLES}
    assert not set(x['source']for x in result.values())&set(prior['program_sources'])
    write(COLD/'quorum4.json',add);write(COLD/'program.json',result)
    write(CHECK/'program-extended.json',dict(seed=FAMILY_SEED,extra=proof,baseline=hashfile(copy),new=hashfile(COLD/'quorum4.json'),
        full=hashfile(COLD/'program.json'),old_reproduced=all(old[k]==result[k]for k in old),sources=312,views=len(result),
        overlap=0,prior=hashfile(D/'PERMANENT_EXCLUSIONS.json')))
