import os,sys
from array import array
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from targets import target,fallback,read_reference
from objectives import unwrap,solve,style
from reference_v2 import CAP,EOS,OPEN,reference_layout,grade_layout,legacy
from transformers import AutoTokenizer

def main():
    assert os.environ['CUDA_VISIBLE_DEVICES']=='' and os.environ['HF_HUB_OFFLINE']=='1'
    tok=AutoTokenizer.from_pretrained(ENG/'judge-visibility-probe-20261129/assets/qwen',local_files_only=True,trust_remote_code=False)
    def enc(s):return tok.encode(s,add_special_tokens=False)+[151645]
    def sig(a):return h(array('i',a).tobytes())
    counts=Counter();maxima=Counter();idx={}
    def record(k,typ,xyz,reserve):
        ids,mask,pos=xyz
        assert k not in idx and 0<len(ids)<=4096-reserve and len(ids)==len(mask) and pos==list(range(len(ids)))
        idx[k]=dict(kind=typ,n=len(ids),hashes=[sig(a) for a in xyz],reserve=reserve)
        counts[typ]+=1;maxima[typ]=max(maxima[typ],len(ids))
    def ce(k,prefix,target):
        assert target[-1] in EOS and len(target)<=224
        ids=prefix+target;labels=[-100]*len(prefix)+target
        assert [j for j,v in enumerate(labels[1:]) if v!=-100]==list(range(len(prefix)-1,len(ids)-1))
        record(k,'CE',[ids,[1]*len(ids),list(range(len(ids)))],0)
        idx[k].update(labels_sha256=sig(labels),target_tokens=len(target))
    rows=read(P/'objective.json');pub=read(P/'public.json')
    cases=Counter()
    for r in rows+pub:
        q=r['question'];uid=r['id'];layout=reference_layout(tok,q);record(uid,'reference',layout,CAP)
        if r in rows:
            assert solve(unwrap(q))[0]==r['gold']
            if r['split'] in ('train','dev'):
                gs=r['gold']
                status,origin,ids=target(tok,r,enc('Reference: nonsense'))
                assert (status,origin)==('incorrect_final','program_work')
                assert len(read_reference(tok,ids).work)>=2
                assert target(tok,r,ids)==('self_work','self_work',ids);cases['self_work']+=1
                for raw,want in [(enc('Reference: '+gs),'self_final_only'),(enc('Unsupported leap.\nReference: '+gs),'unverified_work'),([15]*CAP,'format_or_cap')]:
                    assert target(tok,r,raw)[0]==want;cases[want]+=1
                try:target(tok,r,[15])
                except ValueError:cases['incomplete_cannot_fallback']+=1
                else:raise AssertionError('partial receipt passed')
                cases[origin]+=1;ce(uid+'/ce',layout[0],ids)
            if r['split']=='ranking':
                for j,v in enumerate(r['candidates']):
                    t='Recorded result: '+v+'.';domain='closed';k=uid+'/'+str(j)
                    for raw in ['Reference: OPEN','Reference: '+r['gold']]:
                        parsed=read_reference(tok,enc(raw));xyz=grade_layout(tok,q,t,domain,parsed)
                        if parsed.status=='open':assert xyz==legacy.scoring_layout(tok,q,t,domain,'D')
                        record(k+'/'+parsed.status,'rank_'+parsed.status,xyz,80)
        elif r['split'] in ('train','dev'):ce(uid+'/ce',layout[0],enc(OPEN))
        elif r['split']=='KL':
            ids=tok.apply_chat_template([dict(role='user',content=q)],tokenize=True,add_generation_prompt=True)
            record(uid+'/dialogue','dialogue_KL',[ids,[1]*len(ids),list(range(len(ids)))],128)
    # Protected regression/pool layouts already exhaustively rendered and verified under same hashes.
    prior=read(OLD/'v2/layouts.json')
    assert sha(OLD/'v2/layouts.json')==read(OLD/'v2/static-verification.json')['evidence_sha256']['layouts.json']
    unchanged={k:v for k,v in prior['all_layouts'].items() if k.startswith(('POOL/','REGRESSION/'))}
    assert len(unchanged)==291+16+2*(582+112)
    assert all(v['tokens']<=4096 for v in unchanged.values())
    from refpins import check_interface
    check_interface()
    save(P/'layout-index.json',idx)
    save(E/'layouts.json',dict(counts=counts,maxima=maxima,unit_fixtures=cases,sha256=sha(P/'layout-index.json'),prior_identical_renderer_public_pool=len(unchanged),prior_sha=sha(OLD/'v2/layouts.json'),context=4096,cap=224,observed_self_targets=0,loaded_models=0))
    from targets import disclosure
    train=[r for r in rows if r['split']=='train']
    ledger=disclosure(train,{r['id']:enc('Reference: wrong') for r in train},tok)
    assert ledger['mixed_cold_start'] and ledger['groups']['all']['program_work']==240 and ledger['groups']['all']['incorrect_final']==240
    assert 'torch' not in sys.modules
if __name__=='__main__':main()
