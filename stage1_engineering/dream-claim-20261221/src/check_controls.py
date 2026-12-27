"""CPU only, consumes the sealed mechanical item outputs, no development labels."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from rules import first,instrument,choose,citation
from spans import load_spans
import numpy as np
def validate(arm):
    ref=read(R/'checks'/(arm+'-seal.json'))
    assert ref['receipt']==hfile(receipt(arm))
    doc=read(receipt(arm))
    assert doc['protocol']==hfile(R/'protocol.json') and doc['inputs']==hfile(R/'inputs'/(arm+'.json'))
    cases=read(R/'inputs'/(arm+'.json'))
    table=read(R/'inputs/index.json')[arm];design=read(R/'inputs/design.json')
    assert len(cases)==len(doc['rows'])==doc['n']
    for j,(x,r) in enumerate(zip(cases,doc['rows'],strict=True)):
        assert j==r['index'] and x['id']==r['id']==table[j]['id'] and x['chat_hash']==r['sha']
        pa=R/'raw'/r['raw']
        assert r['raw_sha']==hfile(pa)==ref['raw_hashes'][x['id']]
        vals=np.load(pa,allow_pickle=False);assert vals.dtype==np.uint16 and len(vals)==r['stored_rows']==len(r['steps'])+1
        assert first(vals[0],design['codes'])=={k:r[k] for k in ('state','first','Z','q_yes','mass_Y','mass_N','tie_max')}
        if r['state']=='Y':
            t=load_spans(arm,j,table[j]);active=np.arange(len(t))
            for st,(u,v) in enumerate(zip(vals[1:],r['steps'],strict=True)):
                result,active=choose(u,t,active,st)
                assert result==v
            assert r['steps'][-1]['picked']==1 and citation(t,active[0],x['a'],x['q'])==r['citation']
        else:assert len(vals)==1 and 'citation' not in r
    return doc['rows']
if __name__=='__main__':
    d=protocol()
    assert not os.environ.get('CUDA_VISIBLE_DEVICES') and read(R/'checks/witness.json')['identical']
    key=read(R/'private/control-key.json')
    assert hfile(R/'private/control-key.json')==d['fixture_key']
    data=validate('instrument')
    out=instrument(data,key)
    out.update(archived=hfile(receipt('instrument')),checked=utc())
    write(R/'checks/instrument.json',out)
    print('CONTROLS',out['totals'],out['gates'],flush=True)
