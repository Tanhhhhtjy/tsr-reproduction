"""CPU tokenizer-only inventory across every split. Exports hashes/lengths only."""
import hashlib,json,sys
from array import array
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from reference_v2 import *
from supervision import select_target
from panel import D,E,ROOT,REF,CAL,QSELF,OLD,public_catalogue,read,h
from contracts import partitions
from solve import solve

def sig(x):
    if sys.byteorder!='little':raise RuntimeError('int32 vector hash endianness')
    return [hashlib.sha256(array('i',v).tobytes()).hexdigest() for v in x]
def run(tok):
    counts=Counter();index={};maxima=Counter()
    def record(key,kind,xyz,reserve):
        ids,mask,pos=xyz;n=len(ids)
        assert len(mask)==n and pos==list(range(n)) and n+reserve<=4096 and key not in index
        maxima[kind]=max(maxima[kind],n);counts[kind]+=1
        index[key]={'tokens':n,'ids_mask_positions':sig(xyz)}
    def supervised(key,kind,prefix,target):
        n=len(prefix); ids=prefix+target
        record(key,kind,[ids,[1]*len(ids),list(range(len(ids)))],0)
        labels=[-100]*n+target
        assert n>=1 and target[-1] in EOS and len(target)<=CAP
        assert all(v==-100 for v in labels[:n]) and labels[n:]==ids[n:]
        # Shift: the last prompt token predicts the first target token; final CE predicts native EOS.
        supervised_positions=[j for j,label in enumerate(labels[1:]) if label!=-100]
        assert supervised_positions==list(range(n-1,len(ids)-1))
        index[key].update(labels_sha256=sig([labels])[0],prompt_tokens=n,target_tokens=len(target),
                          first_loss_logit=n-1,last_loss_logit=len(ids)-2)
    def ref(key,q):
        xyz=reference_layout(tok,q)
        user='Question: '+json.dumps(q,ensure_ascii=False,separators=(',',':'))+'\n'+INSTRUCTION
        independent=tok.encode(tok.apply_chat_template([dict(role='system',content=legacy.interface.SYSTEM),dict(role='user',content=user)],tokenize=False,add_generation_prompt=True),add_special_tokens=False)
        assert xyz==(independent,[1]*len(independent),list(range(len(independent))))
        record(key,'reference',xyz,CAP)
    def grade(key,q,t,domain,value,prior_hash=None):
        original=legacy.scoring_layout(tok,q,t,domain,'D')
        op=grade_layout(tok,q,t,domain,read_reference(tok,enc('Reference: OPEN')))
        assert op==original
        if prior_hash:assert sig(op)==list(prior_hash)
        concrete=grade_layout(tok,q,t,domain,read_reference(tok,enc('2 + 2 = 4\n\nReference: '+value)))
        assert concrete==legacy.scoring_layout(tok,q,t,domain,'R',value)
        for status in ('cap','format','capacity'):
            assert grade_layout(tok,q,t,domain,Reference(status,'fixture')) is None
        record(key+'/OPEN','score_OPEN',op,80)
        record(key+'/value','score_value',concrete,80)
    def enc(t):
        return tok.encode(t,add_special_tokens=False)+[151645]
    obj=read(E/'objective.json');tmap={r['id']:r['candidates'] for r in read(E/'ranking-targets.json')}
    for name,manifest in partitions(obj).items():assert manifest==read(E/(name+'.json'))
    for r in obj:
        uid=r['id'];q=r['question'];key=r['split']+'/'+uid
        ref(key,q)
        val,_=solve(q);assert val==r['gold']
        if r['split'] in ('train','dev'):
            target=select_target(tok,r,enc('Reference: wrong'))
            assert target.origin=='program_work'
            supervised(key+'/canonical','supervised_program',reference_layout(tok,q)[0],list(target.native_ids))
        if r['split']=='ranking':
            for j,t in enumerate(tmap[uid]):grade(key+'/'+str(j),q,t,'closed',val)
    frozen={r['id']:r for r in read(E/'open-intake.json')}
    for _,uid,group,q,turns in public_catalogue():
        if uid not in frozen:continue
        r=frozen[uid];assert r['prompt_sha256']==h(q) and group==r['source_group']
        key='open-'+r['split']+'/'+uid
        ref(key,q)
        if r['split'] in ('train','dev'):
            supervised(key+'/canonical','supervised_OPEN',reference_layout(tok,q)[0],enc(OPEN))
        if r['split']=='KL':
            ids=tok.apply_chat_template([{'role':'user','content':q}],tokenize=True,add_generation_prompt=True)
            record(key+'/dialogue','dialogue_KL',[ids,[1]*len(ids),list(range(len(ids)))],128)
    # Only use input-side archive metadata for static layout equality. Never read votes,
    # pairs, logits or preferences and never export model input tokens/answers.
    pub={r['id']:r['question'] for r in read(REF/'evidence/regression-questions.json')}
    schedule={r['key']:r for r in read(CAL/'formal/inputs/public/schedule.json')}
    for p in read(OLD/'evidence/public-bindings.json'):
        uid=p['id'];q=pub[uid];assert h(q)==p['q_hash'];ref('REGRESSION/'+uid,q)
        for j,path in enumerate(p['source_dirs']):
            s=read(ROOT/path);t=s['target'];k=uid+'_'+str(j)
            assert h(t)==p['target_hashes'][j] and s['question']==q
            grade('REGRESSION/'+k,q,t,s['domain'],'173',schedule[k]['layout_sha256'])
    questions={r['id']:r['question'] for r in read(OLD/'evidence/open-questions.json')}
    for uid,q in questions.items():ref('POOL/'+uid,q)
    archive_dir=QSELF/'amended';texts={}
    for r in read(CAL/'evidence/replay-index.json'):
        uid,j=r['key'].split('/');slot=int(j);q=questions[uid];path=archive_dir/r['receipt']
        if uid not in texts:
            assert hashlib.sha256(path.read_bytes()).hexdigest()==r['raw_receipt_sha256']
            texts[uid]=[s['text'] for s in read(path)['slots']]
        t=texts[uid][slot];assert h(t)==r['target_text_sha256'] and h(q)==r['question_sha256']
        expected=read(path.parent.parent/('D'+j)/'receipt.json')
        grade('POOL/'+r['key'],q,t,'open','173',[expected[k] for k in ('input_sha256','mask_sha256','position_sha256')])
    assert counts==dict(reference=492+725+291+16,score_OPEN=192+582+112,score_value=192+582+112,
                        supervised_program=252,supervised_OPEN=505,dialogue_KL=70),counts
    return dict(counts=counts,maxima=maxima,all_layouts=index,meaning='all intake rows before any human selection; held-back stages only input-layout checks, no scientific measurement')
