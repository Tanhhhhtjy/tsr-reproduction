"""CPU only: verify source hashes against production inputs, independently count nominations."""
import collections,gzip,unicodedata
import numpy as np
from tokenizers import Tokenizer
from corpus import *
from screen import patterns,normalized
def main():
    original=read(BASE/'protocol.json')
    assert fh(BASE/'protocol.json')==read(BASE/'freeze.json')['final']=='4b8e4e08a59ff929f612593b0b071f7cc4eae391afc01189e4d6633d5de16465'
    for path,expected in original['input_pins'].items():assert fh(ROOT/path)==expected,path
    rows=read(OUT/'inventory.json')
    lines=read(OUT/'screened-flags.json')
    flags={f['id']:{(field,cat) for field,cat,_ in f['hits']} for f in lines}
    bykey={k:(r,i) for r in rows for i,k in enumerate(r['keys'])}
    assert len(bykey)==sum(len(r['keys']) for r in rows)
    canon={}
    for row,c in zip(rows,corpus(),strict=True):
        assert row['keys']==c['keys'] and row['question']==th(c['question']) and row['targets']==list(map(th,c['targets']))
        canon[row['question']]=th(unicodedata.normalize('NFC',c['question']))
        fields=[(field,normalized(text)) for field,text in [('context',c['question']),*[(f'candidate{i}',s) for i,s in enumerate(c['targets'])]]]
        expected={(field,cat) for field,text in fields for cat,rx in patterns.items() if rx.search(text)}
        assert flags.get(c['id'],set())==expected
    old=D/'resume/run/inputs'
    tk=Tokenizer.from_file(str(ROOT/original['model']['path']/'tokenizer.json'))
    ids=np.memmap(old/'ids.bin','<i4','r'); mask=np.memmap(old/'mask.bin','u1','r')
    bt=read(old/'bt.json'); checks=collections.Counter()
    decoder=json.JSONDecoder()
    for key,r in bt.items():
        row,i=bykey[key];o=r['offset'];n=r['n']
        visible=tk.decode(ids[o:o+n][mask[o:o+n].astype(bool)].tolist(),skip_special_tokens=False)
        rest=visible.split('\nQuestion: ',1)[1]
        q,end=decoder.raw_decode(rest); t,_=decoder.raw_decode(rest[end:].split('\nTarget: ',1)[1])
        assert th(t)==row['targets'][i]
        if th(q)!=row['question']:
            assert th(q)==canon[row['question']]
            checks['original_question_NFC_only']+=1
        checks['physical_human_views']+=1
    for p in [OLD/'layout-bindings.json',OLD/'public/layout-bindings.json']:
        for r in read(p):
            row,i=bykey[r['key']]
            assert row['targets'][i]==r.get('candidate_sha256',r.get('candidate')) and row['question']==r.get('question_sha256',r.get('question'))
            checks['archive_'+row['cohort']]+=1
    program={r['key'] for r in read(V/'data/layout-bindings.json')['program']}
    assert program=={k for k,(r,_) in bykey.items() if r['cohort']=='program'}
    assert checks==dict(physical_human_views=10210,original_question_NFC_only=2,archive_public=574,archive_pool=112,archive_anchor=8,archive_historical_closed=768)
    assert len(flags)==len(lines) and 'human/2796' in flags
    write(OUT/'checks/reconciliation.json',dict(original_freeze=fh(BASE/'protocol.json'),parent_pins=len(original['input_pins']),
            screened_units=len(rows),reproduced_nominations=len(flags),verified=checks,program_bound=len(program),method='independent existence-based field/category pass; decoded original masked human layouts and compared question/target digests. Program keys, frozen source pins, public/anchor/pool/old closed text digests reconciled.',models_loaded=0))
if __name__=='__main__':main()
