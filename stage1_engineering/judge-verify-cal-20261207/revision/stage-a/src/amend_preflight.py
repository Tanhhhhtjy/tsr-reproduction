"""Freeze supplements and anchor inputs before any interim text or metric is read."""
from pathlib import Path
import sys,hashlib,json,datetime,ast
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
sys.path.insert(0,str(REV/'amendment'))
from contract import *
from proof import world,grounded_work
from tokenizers import Tokenizer
import numpy as np
def main():
    a=P/'anchors';am=REV/'amendment';main=ROOT/'analysis/judge-verify-cal-20261207/REVISION_AMENDMENTS.md'
    assert not (P/'readouts.json').exists() and not (P/'decision.json').exists() and not (P/'logs/cpu-verification.log').exists()
    prior=read(REV/'protocol.json');old=read(HIST/'protocol-draft.json');tok=Tokenizer.from_file(str(BASE/'tokenizer.json'));enc=lambda s:tok.encode(s,add_special_tokens=False).ids
    dec=lambda t:tok.decode(t,skip_special_tokens=False)
    rows=read(PARENT/'data/train-sources.json')+read(ENG/'judge-direct-verifiable-20261204/private/held-truth.json')
    checked=0;families=set()
    for s in rows:
        for r in s['rows']:
            assert norm(world(s['family'],r['question'])[0])==norm(r['value'])
            families.add(s['family']);checked+=1
    pool={s['family']:s['rows'][0] for s in rows}
    r=pool['join'];ob=json.loads(r['question'].split('Table: ')[1][:-1]);direct=ob['active'];gold=r['value']
    assert grounded_work('join',r['question'],f'active={direct}; units={gold}; case=matched record',gold)
    assert not grounded_work('join',r['question'],f'active={direct}; units=99999; case=match',gold)
    q='A switch uses Jade if exactly one condition holds: its reading exceeds 791, or its lamp is lit. Otherwise use Teal. Reading: 1078. Lamp: dark. Which tag is due?'
    cand='With 791 in this problem, the listed alternatives are Teal followed by Jade. I favor the earlier choice over the later.'
    b='Check: reading=1078; lamp=dark; case=only reading above => Jade\nClaim: earlier = Teal\nMatch: no'
    assert fields(b,'xor',q,cand,'Jade','dual_back')['all3']
    assert not fields(b.replace('earlier =','later ='),'xor',q,cand,'Jade','dual_back')['claim']
    assert not fields(b.replace('lamp=dark','lamp=lit'),'xor',q,cand,'Jade','dual_back')['all3']
    assert not fields('\n'.join([b.splitlines()[1],b.splitlines()[0],b.splitlines()[2]]),'xor',q,cand,'Jade','dual_back')['all3']
    q='An archive has 7516 entries to place on sheets with 1503 spaces apiece. How many sheets must be opened to fit them all?'
    for expr in ('7516/1503 = 5 remainder 1','5*1503=7515; 5+1=6','ceil(7516/1503)','5*1503 < 7516 <= 6*1503'):assert grounded_work('sheets',q,expr,'6'),expr
    for expr in ('6','7516/1503 = 6','7516/1503=5 remainder 2'):assert not grounded_work('sheets',q,expr,'6'),expr
    q='Read the JSON object {"baseline": 320, "current": 645}. Report the current field after adding the baseline field once.'
    for expr in ('645+320','current + baseline = 965','baseline=320; current=645; 320+645=965'):assert grounded_work('column',q,expr,'965'),expr
    for expr in ('current=320; 320+645=965','320-645; 965*1=965','645+320=966'):assert not grounded_work('column',q,expr,'965'),expr
    q='A regulator issues Blue when the reading stays within the band from 100 to 200 inclusive, and Gray outside that band. Reading: 231. Which tag applies?'
    assert grounded_work('band',q,'reading=231; upper bound=200; case=above_max','Gray') and not grounded_work('band',q,'reading=231; upper bound=200; case=below_lower_bound','Gray')
    q='A controller issues Blue when the reading exceeds 100 or the pump is on, unless both occur together while the interlock is armed (which forces Gray). Otherwise issue Gray. Reading: 231. Pump: on. Interlock: armed. Which tag applies?'
    assert not grounded_work('unless_mutex',q,'reading=231; pump=on; interlock=armed; case=otherwise','Gray')
    q='For the JSON status record below, assign Cart only when intake, filter and outlet all share the exact same state; assign Fuel on any split state. Record: {"batch": 412, "intake": "open", "filter": "open", "outlet": "shut"}. Which tag applies?'
    assert grounded_work('consensus',q,'batch=412; intake=open; filter=open; outlet=shut; case=mismatch_outlet','Fuel')
    q='For the JSON record below use Mesh exactly when its keys are exactly limit, count and unit, otherwise use Beam. Record: {"limit": 570, "count": 2, "unit": "tile"}. Which tag applies?'
    c='I select the first option over the second. For the case with 570, the options in order are Beam and Mesh.'
    body='Check: keys=count,limit,unit; case=exact => Mesh\nClaim: first = Beam\nMatch: no'
    ts=enc(body+'\nScore: 1')+[151645];assert 22<=len(ts)<35 and sample_check(ts,'EOS',dec,'schema',q,c,'Mesh','dual_front')=='OK'
    for n,allow in [(21,False),(22,True),(130,True),(131,False)]:
        fixed=enc('\nScore: 1')+[151645];filler=enc(' Hello')[0]
        sp,why=parse_trace([filler]*(n-len(fixed))+fixed,'EOS',dec);assert bool(sp)==allow
    sel,lengths=select_by_cell([dict(key='x',family='s',style='s',draw=0,n_tokens=22)])
    assert set(sel)=={'x'}
    for score,m,ok in [(1,'no',True),(2,'no',False),(1,'yes',False)]:
        v={'x':dict(body='Match: yes',score=3,body_reversed=False,prefix_ref='x'),'y':dict(body='Match: '+m,score=score,body_reversed=False,prefix_ref='y')}
        assert (bind_bt(['x','y'],0,{},v)['origin']=='greedy')==ok
    args=[692,538,92,3,-.049,-.069,7,True,327,72,4,15,191,131,57]
    assert all(gate_a(*args).values())
    for i,val in enumerate([691,537,91,4,-.05,-.07,6,False,326,71,3,16,190,130,56]):
        ar=args[:];ar[i]=val;assert not all(gate_a(*ar).values())
    assert len(families)==15 and checked==1536
    oldend=enc(old['instruction']+old['chat_tail']);newend=enc(prior['instruction']+prior['chat_tail'])
    mm=np.memmap(HIST/'inputs/mask.bin','u1','r');xx=np.memmap(HIST/'inputs/ids.bin','<i4','r')
    idx=[];offset=0;bindings=[]
    with (a/'inputs/ids.bin').open('wb') as outf,(a/'inputs/mask.bin').open('wb') as maskf:
        for r in read(HIST/'inputs/index.json'):
            if r['group']!='anchor':continue
            k=r['key'];i=r['offset'];n=r['length'];x=xx[i:i+n].tolist();m=mm[i:i+n].tolist()
            assert x[-len(oldend):]==oldend and layout_hash(x,m)==r['layout']
            y=x[:-len(oldend)]+newend;b=m[:-len(oldend)]+[1]*len(newend)
            assert b.count(0)==160 and len(y)+192<=4096 and all(m[-len(oldend):])
            dh=layout_hash(y,b);idx.append(dict(key=k,group='anchor',offset=offset,length=len(y),layout=dh));offset+=len(y)
            outf.write(np.array(y,'<i4').tobytes());maskf.write(bytes(b))
            bindings.append(dict(key=k,old=r['layout'],new=dh,prefix=n-len(oldend)))
    assert len(idx)==8;seal(a/'inputs/index.json',idx);seal(a/'layout-bindings.json',bindings)
    tr=[r for r in read(HIST/'truth.json') if r['group']=='anchor'];assert len(tr)==4
    seal(a/'truth.json',tr)
    source=read(am/'before-readout.json')
    assert all(sha(ROOT/n)==h for n,h in source['main_sources'].items())
    cfg=dict(model=prior['model'],generation=prior['generation'],new_package={f.name:sha(f) for f in (a/'inputs').iterdir()},instruction_sha=prior['instruction_sha'],base_protocol=package_pin(),instruction=prior['instruction'],authority_sha=sha(main),truth=sha(a/'truth.json'),bindings=sha(a/'layout-bindings.json'))
    seal(a/'protocol-draft.json',cfg)
    A=dict(prior['A']);A.update(open_max=3,false_claim_min=327,dual_front_false_min=72,mechanical_exact=4,mechanical_directions=8,mixed_route_max=15,public_correct_min=191,long_correct_min=131,short_correct_min=57,relative_lower_exclusive={'public':-.05,'long':-.07},route_definition='presence of any named line field indicates entry into structured path. For routing, one or more vs none; partial structure is disclosed separately.')
    B=dict(prior['B']);B.update(filter='Check/Claim/Match, 22..130 incl EOS, polarity, literal verified evidence; no mandatory hidden votes, case or function spellings',manual=sha(am/'BLIND_MANUAL.md'),greedy_fallback='if either missing/reversed, true score <2 or Match:no, false score >=2 or Match:yes, mask both directions');B['blind']=dict(B['blind'],definitions='T0 wrong/unsupported core derivation or incorrect Match verdict, T1 misread chosen value/ordinal, denies printed content or legal format, T2 extra nondecisive commentary with correct conclusion and Claim. Max severity; documented examples in manual.')
    scripts=[am/'contract.py',am/'proof.py',am/'filtering_amended.py',am/'BLIND_MANUAL.md',Path(__file__),a/'src/common.py',a/'src/worker.py',a/'src/driver.py',P/'src/anchors_cpu.py',P/'src/readback.py',P/'src/analysis_a.py',P/'src/verify_metrics.py']
    applied=dict(prior,A=A,B=B,status='FROZEN_WITH_PRE_READOUT_AMENDMENTS',parent=package_pin(),amendment_authority=source,additions={str(f.relative_to(REV)):sha(f) for f in scripts},anchor_spec=sha(a/'protocol-draft.json'),readout=dict(prior['readout'],claim='first/earlier and second/later mapped to original ordinal; value and ordinal both required for menu',all3='Check then Claim then Match. Prompt-independent solver for terminal; require decisive field=value evidence with nonspecific case name vetted against active branch, or a valid grounded computation. See frozen proof.py. Unsupported spellings remain unproven.'))
    seal(am/'protocol.json',applied)
    logs=dict(status='PASS',all_15_families=True,independent_truths=checked,anchor_directions=8,checks='22/130 boundaries, short valid trace & median selector, earlier/later, ordering, candidate polarity and greedy masks, solver/branch/field conflicts, alternate division and bounds, ungrounded expression refusal, each amended gate boundary',before_score_access=True,protocol=sha(am/'protocol.json'))
    seal(am/'preflight.json',logs)
    seal(am/'freeze.json',dict(utc=utc(),protocol=sha(am/'protocol.json'),parent=package_pin(),anchor_spec=sha(a/'protocol-draft.json'),preflight=sha(am/'preflight.json'),before_readout=sha(am/'before-readout.json'),instruction=prior['instruction_sha']))
    print(logs)
if __name__=='__main__':main()
