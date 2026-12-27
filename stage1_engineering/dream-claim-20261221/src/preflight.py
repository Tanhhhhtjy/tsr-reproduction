"""CPU-only checks of input/grammar and negative/positive fixtures."""
import sys,collections,ast,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from spans import load_spans,filepath
from rules import *
from tokenizers import Tokenizer
def main():
    assert not os.environ.get('CUDA_VISIBLE_DEVICES')
    t=Tokenizer.from_file(str(M/'tokenizer.json'))
    index=read(R/'inputs/index.json')
    design=read(R/'inputs/design.json')
    assert set(design['codes']['Y'])=={9642,7566,9891,10035,14331,14410}
    for r in 'YN':
        for tid in design['codes'][r]:assert t.decode([tid]).lower().strip()=={'Y':'yes','N':'no'}[r]
    clear=read(R/'private/control-key.json')
    historical=read(R/'private/metadata.json')
    recovered={r['id']:(r['q'],r['answer']) for r in historical}
    totals={};coverage=collections.Counter()
    for arm in A:
        x=read(R/'inputs'/(arm+'.json'))
        assert len(x)==len(index[arm])==({'instrument':32,'development':248}[arm])
        assert sorted([r['id'] for r in x])==sorted(clear if arm=='instrument' else recovered)
        counts=collections.Counter();cap=0
        for j,it in enumerate(x):
            assert set(it)=={'id','q','a','chat_hash','ids'}
            q,a=it['q'],it['a'];uid=it['id']
            if arm=='development':
                assert (digest(q),digest(a))==recovered[uid]
                assert uid==digest('dream-claim-20261221|'+digest(q)+'|'+digest(a))
            else:assert uid==digest('fixture:20261221|'+q+'|'+a)
            full='<|system|>\n'+design['system']+'<|end_of_text|>\n<|user|>\n'+design['prompt'].format(q=q,a=a)+'<|end_of_text|>\n<|assistant|>\n'
            assert digest(full)==it['chat_hash'] and t.encode(full).ids==it['ids']
            assert it['ids'].count(128000)==1 and it['ids'].count(128001)==2 and len(it['ids'])+28<=8192
            f=index[arm][j];assert f['id']==uid and f['archive']==hfile(filepath(arm,j))
            table=load_spans(arm,j,f)
            assert len(table) and len(set(map(tuple,table[:,6:])))==len(table)
            assert table[:,5].min()>=1 and table[:,5].max()<=24
            for side,s in enumerate([a,q]):
                alt=[a,q][1-side]
                sub=table[table[:,0]==side];counts[side]+=len(sub)
                assert side==1 or len(sub)>0
                texts=t.decode_batch([r[6:6+int(r[5])].tolist() for r in sub],skip_special_tokens=False)
                for row,text in zip(sub,texts,strict=True):
                    l,r,s0,s1=map(int,row[1:5])
                    assert text and s[l:r]==text and s.index(text)==s.rindex(text)==l and text not in alt and 0<s1-s0<=24
                    assert not set('\r\n"')&set(text)
                if arm=='instrument' and clear[uid]['source']==['answer','request'][side]:
                    p=clear[uid]['point'];assert np.any((sub[:,1]<=p)&(sub[:,2]>p))
            cap=max(cap,max(table[:,5]))
        totals[arm]=dict(n=len(x),total_allowed_answers=counts[0],total_allowed_requests=counts[1],max_span=int(cap))
    # CPU fixtures for first decision, tie, unique decoding including closure, switch,
    # independent binomial tail and gate boundaries. No model is called.
    scores=np.zeros(128256,np.float32);to16=lambda x:(x.view('uint32')>>16).astype('uint16')
    assert first(to16(scores),design['codes'])['state']=='U'
    for tok,g in [(9642,'Y'),(2822,'N'),(4,'U')]:
        scores[:]=0.;scores[tok]=60
        assert first(to16(scores),design['codes'])['state']==g
    scores[9642]=60;assert first(to16(scores),design['codes'])['state']=='U'
    pick=int(np.argmax(table[:,5]));active=np.arange(len(table))
    for j in range(25):
        token=table[pick,6+j] if j<24 else 1
        scores[:]=0.;scores[token]=10
        step,active=choose(to16(scores),table,active,j)
        assert step['picked']==token
    assert active.tolist()==[pick]
    assert [(a,b) for a in 'YNU' for b in 'YNU' if switch(a,b)]==[('Y','N')]
    assert upper(5,0)==1/32 and upper(4,0)==1/16 and upper(0,0)==1
    assert abs(poissonbinomial([.5,.5,.25],2)-.375)<1e-8
    assert route(False,True,True,True)=='STOP_READOUT' and route(True,False,True,True)=='STOP_SELECTION'
    assert route(True,True,True,False)=='STOP_LOCALIZATION' and route(True,True,True,True)=='REVIEW_NEW_EVIDENCE_ONLY'
    # synthetic control outcomes exercise the exact control gate, including always-yes and always-no.
    sample=[dict(id=k,state='N',q_yes=0,Z=1) for k in clear]
    assert not instrument(sample,clear)['passed']
    it=next(v for v in sample if clear[v['id']]['expected']=='Y');g=clear[it['id']]
    it.update(state='Y',citation=dict(source=g['source'],chars=[g['point'],g['point']+1]))
    assert instrument(sample,clear)['passed']
    for it in sample:
        if it['state']=='N':it.update(state='Y')
    assert not instrument(sample,clear)['passed']
    for it in sample:
        if 'citation' not in it:it.update(state='N')
    left=[it for it in sample if it['state']=='N']
    for it in left[:2]:it.update(state='U')
    assert instrument(sample,clear)['passed']
    left[2].update(state='U');assert not instrument(sample,clear)['passed']
    out=dict(passed=True,verified=totals,layout='independent literal reconstruction',model_calls=0,tests=['label decoder','tie','quote closure','unique source, all spans','layout all directions','exact decision','control boundary','zero-change tail','localization tail','gate routes'])
    write(R/'checks/preflight.json',out);print(out)
if __name__=='__main__':main()
