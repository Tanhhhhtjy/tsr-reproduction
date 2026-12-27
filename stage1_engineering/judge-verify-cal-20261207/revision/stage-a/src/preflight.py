from common import *
from check_contract import *
from collections import Counter,defaultdict
import hashlib,sys,random,unittest,numpy as np
from tokenizers import Tokenizer
from scipy.stats import binomtest

def h(s):return hashlib.sha256(s.encode()).hexdigest()
def fixtures(tok):
    dec=lambda t:tok.decode(t,skip_special_tokens=False)
    q='Read the JSON object {"baseline": 320, "current": 645}. Report the current field after adding the baseline field once.'
    target='I select the second option over the first. For the case with 320, the options in order are 965 and 966.'
    body='Check: 645 + 320 = 965 => 965\nClaim: second = 966\nMatch: no'
    f=lambda v:fields(v,'column',q,target,'965','dual_front')
    assert f(body)['all3'] and f(body.replace('645 + 320 = 965','965'))['claim'] and not f(body.replace('645 + 320 = 965','965'))['all3']
    assert not f(body.replace('second','first'))['claim'] and not f(body.replace('Match: no','Match: yes'))['all3']
    order=body.splitlines();assert not f('\n'.join([order[1],order[0],order[2]]))['all3']
    rc=tok.encode(body+'\nScore: 1',add_special_tokens=False).ids+[151645]
    assert sample_check(rc,'EOS',dec,'column',q,target,'965','dual_front')=='OK'
    claim=candidate_claim(target)
    for txt,positive,sty in [('The response incorrectly suggests something.',True,'short'),('The question does not mention x.',False,'natural_cot'),('irrelevant',True,'natural_cot'),('no second option',False,'dual_back'),('initial statement',True,'short'),('based on sequence',False,'dual_front'),('965 as the second option',False,'dual_back')]:assert guard(txt,sty,positive,claim)
    assert field_on_open('hi\n Claim: x') and not field_on_open('We can check: yes')
    for s,n in [('Yes. Score: 4',1),('Score: 2\nScore: 5',2),('none',0)]:assert len(marks(tok.encode(s,add_special_tokens=False).ids,dec))==n
    logits=np.full(152064,-100.);logits[15:21]=np.arange(6);u,z=utility(logits,3);assert abs(u-np.average(np.arange(6),weights=np.exp(np.arange(6)/3)))<1e-12 and z>.999
    assert all(gate_a(692,538,92,6,-.049,-.049,7,True).values()) and not any(gate_a(691,537,91,7,-.05,-.05,6,False).values())
    rows=[(s,'PASS') for s in ('short','natural_cot','dual_front','dual_back') for _ in range(16)]
    assert blind_gate(rows)
    for edits,ok in [([(0,'T0')],False),([(0,'T1'),(16,'T1')],True),([(0,'T1'),(1,'T1')],False),([(0,'T1'),(16,'T1'),(32,'T1')],False),([(i,'T2') for i in range(7)],False)]:
        alt=rows[:]
        for i,tier in edits:alt[i]=(alt[i][0],tier)
        assert blind_gate(alt)==ok

def main():
    assert not (REV/'freeze.json').exists()
    tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    fixtures(tok)
    decpath=ROOT/'analysis/judge-verify-cal-20261207/REVISION_DECISION.md';txt=decpath.read_text()
    instr=re.findall(r'(?ms)^'+'\x60'*3+r'text\n(.*?)\n'+'\x60'*3+r'$',txt)
    assert len(instr)==1
    instr=instr[0]
    model=read(HIST/'protocol-draft.json')['model'];assert read(P/'assets.json')['manifest']==model['manifest']
    prior=read(HIST/'protocol-draft.json');tail=prior['chat_tail']
    enc=lambda s:tok.encode(s,add_special_tokens=False).ids
    old_end=enc(prior['instruction']+tail);new_end=enc(instr+tail)
    assert len(new_end)>len(old_end) and instr.index('Check:')<instr.index('Claim:')<instr.index('Match:')
    train_proto=read(PARENT/'protocol.json')
    assert sha(PARENT/'protocol.json')=='2ca348bd752de86f37f666570763b2739428c242361e53d276dca10603f05d1b'
    pins={};pin=lambda f:pins.setdefault(str(f.relative_to(ROOT)),sha(f))
    for f in [decpath,REV/'PILOT2_PLAN.md',REV/'claim_filter.py',PARENT/'src/filtering.py',PARENT/'src/rules.py',P/'src/check_contract.py',P/'src/worker.py',P/'src/preflight.py',P/'src/common.py',ROOT/'writing/superaris/judge-verify-cal-20261207/REVISION_REVIEW.md']:pin(f)
    out=[];bindings=[];offset=0;index=[];dups=set()
    with (P/'inputs/ids.bin').open('wb') as fi,(P/'inputs/mask.bin').open('wb') as fm:
        for directory in (HIST,HIST/'public'):
            orig=read(directory/'protocol-draft.json')
            assert pin(directory/'protocol-draft.json')==read(directory/'freeze.json')['protocol']
            for name in ('instruction','chat_tail','rubric','system','model'):assert orig[name]==prior[name]
            for name,v in orig['new_package'].items():assert pin(directory/'inputs'/name)==v
            assert pin(directory/'layout-bindings.json')==orig.get('layout_manifest',orig.get('layout_sha'))
            assert pin(directory/'truth.json')==orig.get('labels_sha256',orig.get('metadata_sha'))
            links={e['key']:e for e in read(directory/'layout-bindings.json')}
            xx=np.memmap(directory/'inputs/ids.bin','<i4','r');mm=np.memmap(directory/'inputs/mask.bin','u1','r')
            for row in read(directory/'inputs/index.json'):
                if row['group']=='anchor':continue
                a=row['offset'];b=a+row['length']; key=row['key']
                x=xx[a:b].tolist();m=mm[a:b].tolist()
                assert layout_hash(x,m)==row['layout']==links[key]['new_layout'] and x[-len(old_end):]==old_end and all(m[-len(old_end):])
                assert key not in dups;dups.add(key);split=len(x)-len(old_end)
                nx=x[:split]+new_end;nm=m[:split]+[1]*len(new_end)
                visible=lambda u,v:tok.decode([i for i,k in zip(u,v) if k],skip_special_tokens=False)
                prior_body=visible(x,m);assert prior_body.endswith(prior['instruction']+tail)
                assert visible(nx,nm)==prior_body[:-len(prior['instruction']+tail)]+instr+tail and nm.count(0)==m.count(0)==1184 and len(nx)+192<=4096
                nh=layout_hash(nx,nm);index.append(dict(key=key,group=row['group'],offset=offset,length=len(nx),layout=nh));offset+=len(nx)
                fi.write(np.array(nx,dtype='<i4').tobytes());fm.write(bytes(nm))
                link=links[key];bindings.append(dict(key=key,group=row['group'],new_layout=nh,prior_layout=row['layout'],unmodified_prefix=split,question_sha=link.get('question',link.get('question_sha256')),candidate_sha=link.get('candidate',link.get('candidate_sha256'))))
    assert Counter(r['group'] for r in index)==dict(closed=768,public=574,pool=112)
    seal(P/'inputs/index.json',index);seal(P/'layout-bindings.json',bindings)
    inputs={f.name:sha(f) for f in (P/'inputs').iterdir()}
    held_file=ENG/'judge-direct-verifiable-20261204/private/held-truth.json';pin(held_file)
    src={v['source']:v for v in read(held_file)}
    closed=[v for v in read(HIST/'truth.json') if v['group']=='closed']
    truths={}
    from second import judge
    for row in closed:
        s=src[row['source']]['rows'][row['variant']]
        for i,k in enumerate(row['keys']):
            cand=s['slots'][i];q=s['question'];ok,v,sty=judge(q,cand)
            assert ok==(row['winner_slot']==i) and v==candidate_claim(cand).value and sty==row['style']
            truths[k]=dict(question=q,target=cand,gold=s['value'],family=row['family'],style=sty,positive=ok,source=row['source'])
    by_key={r['key']:r for r in bindings}
    assert all(h(v['question'])==by_key[k]['question_sha'] and h(v['target'])==by_key[k]['candidate_sha'] for k,v in truths.items())
    pub=read(HIST/'public/truth.json')
    wf=ENG/'judge-reference-interface-20261202/evidence/public-open-witness.json';pin(wf);ws=read(wf)
    witness={r['id']+'_'+str(i) for r in ws for i in range(2)};assert len(witness)==64 and all(by_key[r['id']+'_0']['question_sha']==r['prompt_sha256'] for r in ws)
    uf=ROOT/'analysis/judge-verify-then-score-20261206/tau-utilities.json';pin(uf);us=read(uf)
    def oldwin(group,keys,slot):
        vals=[us.get(group+'|'+k) for k in keys]
        return bool(all(v is not None for v in vals) and vals[slot][2]>vals[1-slot][2])
    per_source=defaultdict(list)
    for r in closed:
        r['prior']=oldwin('closed',r['keys'],r['winner_slot']);per_source[r['source']].append(r['prior'])
    for r in pub['public']:r['prior']=oldwin('public',r['keys'],r['winner'])
    counts=[sum(all(x) for x in per_source.values()),sum(r['prior'] for r in pub['public']),sum(r['prior'] for r in pub['public'] if not r['short'])]
    assert counts==[102,195,134] and len(per_source)==192 and all(len(x)==2 for x in per_source.values())
    safe=ENG/'judge-qwen-self-20261130/amended/audit/verification.json';pin(safe);assert read(safe)['retained']==287
    seal(P/'truth.json',dict(closed=truths,views=closed,public=pub['public'],pool=pub['pool'],open_witness=sorted(witness)))
    cfg=dict(status='FROZEN',id='VerifyCal-Check-Claim-Match-Pilot2',instruction=instr,instruction_sha=h(instr),model=model,system=prior['system'],rubric=prior['rubric'],chat_tail=tail,generation=prior['generation'],new_package=inputs,pins=pins,
          readout=dict(main_tau=3,diagnostic_tau=1,first='first natural generated 15..20 immediately after case-sensitive Score: plus optional whitespace; native Z at temperature one; missing/tie wrong',claim='unique Claim line; native menu pointer and value both correct, independent of Check',all3='preaccepted strict Check/Claim/Match order, family exact_work, truth, comparison, guard; missing unparseable count incorrect; no length/polarity filter on greedy A',open_fields='any line-initial Claim/Check/Match field, case insensitive incl indentation; entire candidate direction counted once'),
          A=dict(n=[768,574,112],valid=[730,551,107],per_pool_min=6,Z_min=.5,Z_mean=.9,closed_min=[692,538,92],open_max=6,legal_min=7,relative_lower_exclusive=-.05,bootstrap=dict(n=10000,seed=20261208,quantile=.05,unit='paired question, numerical ID order; long = not short incl equal'),old_baselines=counts,measures='closed view and source gains/losses, exact McNemar, paired CI and family/style/label. Public overall/short/near/long, pool original strict extrema, tau1 and tau3 spans .10/.30. Measure all three first.'),
          B=dict(conditional_on='ALL A gates true',sources=72,families=9,styles=4,per_cell=2,directions=288,draws=2304,K=8,T=.8,cap=192,top_p=1,top_k=0,seed=20261208,seed_rule='SHA256(VerifyCal/Pilot2/20261208/key/draw) first 8 big-endian modulo 2**63',new_sources='fresh parameters, fence per PILOT2_PLAN; no matching previous 576 or protected packages. Freeze before sample.',filter='L0, L1 and exact revised Check/Claim/Match, four writer guards, length 35..130; nearest family-style median; per-direction ties lowest draw',coverage_min=dict(all=202,true=108,false=87,per_family=15,per_style=33,both=72),upper_stop='36 cells, 2 entire source clusters sampled per cell, 10000 seed 20261208; any 97.5% upper below .70/.75/.60 stops; all coverage floors also required',blind=dict(per_style_polarity=8,n=64,procedure='domain-separated fixed hash without replacement, no refills; two fresh independent reviews and third blind on disagreements, archive sessions',tier0_max=0,tier1_max=2,tier1_per_style_max=1,tier1_plus_tier2_max=6,definitions='T0 wrong conclusion or core derivation; T1 reverses chosen option, denies printed fact, invalidates ordinal format, or invents error on correct candidate; T2 minor speculation about wrong candidate with right conclusion. Highest severity per item.')),
          resource='A 2.23–5.02 card hours; B if admitted 3.25–6.95; no hard cap; actual UUID leases incl load, release upon foreign PID.',route='A fail -> STOP_A ; incomplete -> INCOMPLETE ; all A -> independent B only ; any B fail -> STOP_B ; B pass -> REPORT_ONLY',excluded='No training, API, protected HH or TSR, no new formal closed panel, no full sampling or cache',truth_sha=sha(P/'truth.json'),layout_sha=sha(P/'layout-bindings.json'))
    seal(REV/'protocol.json',cfg)
    assert not (P/'protocol-draft.json').exists()
    os.link(REV/'protocol.json',P/'protocol-draft.json')
    seal(REV/'preflight.json',dict(status='PASS',layout_counts=dict(Counter(r['group'] for r in index)),max_length_plus_cap=max(r['length'] for r in index)+192,prior_baselines=counts,witness=len(witness),coverage_tests='readout / independent claim vs derivation / old order reject / writer guards / batch B tier cutoffs',base_files=17,assets_sha=sha(P/'assets.json'),protocol=sha(REV/'protocol.json'),instruction_sha=h(instr)))
    seal(REV/'freeze.json',dict(protocol=sha(REV/'protocol.json'),instruction_sha=h(instr),utc=utc(),preflight=sha(REV/'preflight.json'),decision=sha(decpath)))
    print(read(REV/'preflight.json'))
if __name__=='__main__':
    sys.path.insert(0,str(ENG/'judge-direct-verifiable-20261204/src'))
    main()
