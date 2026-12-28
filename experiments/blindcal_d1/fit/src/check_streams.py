"""Property checks. The fake responses and trace subsets in this file are never persisted in train inputs."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import neighbors as hard,fit_plan as plan,layout,jobs,truth,templates
from copy import deepcopy

def breaks(fn):
    try:fn()
    except (AssertionError,ValueError,KeyError):return
    raise AssertionError('mutation escaped')

def mock(ui,x,choice):
    return dict(ids=ui.enc(choice)+[END[-1]],temperature=1.,layout=x['sha'],seed=x['seed'],cap=24)
def fixture(ui,p):
    q,ix=hard.sampler_inputs(ui,p)
    old=read(CHECK/'near-design.json')
    assert check_frozen(HROOT/'near-inputs.json',old['blinded_input'])==q
    assert check_frozen(HROOT/'near-index.json',old['join_key'])==ix
    fake={};gold={};mixed=Counter();counts=Counter()
    for k,calls in ix.items():
        f=truth.parse(p[k]['question'])
        good=f['value']
        if 'branch'in f:wrong=f['first']if good!=f['first']else f['second']
        else:wrong='1'+'7'*(len(good)-1) if good[0]!='1'else '2'+'7'*(len(good)-1)
        assert good!=wrong
        # Verify rejection of an extra assertion, negation, context override and wrong result borrowed from step two.
        for val in [good+' is incorrect.', 'Maybe not '+good, '0 '+good,'A claims '+good, 'Wrong. '+good,'-1','', 'Reference: '+good,good+'\nScore A: 5','<|im_start|>']:
            assert hard.parse(f,val)is None;counts['reject_content']+=1
        assert hard.parse(f,good)['correct'] and not hard.parse(f,wrong)['correct']
        for j,raw in enumerate([good,wrong,good+'!',good+' because ...']):
            fake[calls[j]]=mock(ui,q[calls[j]],raw)
            gold[calls[j]]=mock(ui,q[calls[j]],good)
        mixed[hard.kind(p[k]['family'])]+=1
        trial=mock(ui,q[calls[0]],good);trial['ids'].pop()
        assert hard.admissible(ui,p[k]['question'],trial) is None;counts['reject_cap']+=1
    kp,stats=hard.derive(ui,p,fake)
    assert stats['pass_supply']and len(kp)==72
    for k,v in kp.items():
        t=templates.program_template(ui,k,v,True)
        assert t['winner']==v['winner']
        for side,c in enumerate(v['response_keys']):
            assert v['candidates'][side]==ui.decode(fake[c]['ids'][:-1])
        counts['unchanged_payload']+=1
    assert not hard.derive(ui,p,gold)[1]['pass_supply']
    bad=next(iter(fake.values()))
    bad['temperature']=.8;breaks(lambda:hard.derive(ui,p,fake));bad['temperature']=1.
    bad['seed']+=1;breaks(lambda:hard.derive(ui,p,fake));bad['seed']-=1
    bad['layout']='bad';breaks(lambda:hard.derive(ui,p,fake))
    return kp,counts
def run():
    hidden_cpu()
    ui=layout.Interface(layout.load_tokenizer(MODEL))
    h,p,d=plan.population()
    n,stats=fixture(ui,p)
    upstream={'human':hashfile(HROOT/'people.json'),'program':hashfile(HROOT/'program.json'),'dialogue':hashfile(PRIV/'general.json')}
    runs=[];seals=set();late=None
    for picked in (36,39,72):
        for solves in (1,163,576):
            bag={k:n[k]for k in list(n)[:picked]}
            proof=dict.fromkeys(sorted(p,key=lambda k:stable('fixture',k))[:solves])
            blocks,mon=plan.assign(h,p,bag,proof,d)
            seals.add(idh(mon))
            summary=plan.verify_schedule(blocks,h,p,bag,proof,d)
            runs.append(summary)
            # Verify population and integrated linear coefficients by direct sums rather than production fractions.
            mass=[0.]*7
            for b in blocks:
                for i,num in enumerate([len(b['human']),len(b['program']),len(b['solve']),len(b['program']),1,1,1]):
                    mass[i]+=b['weights'][i]*num/384
            for x,v in zip(mass,[.42,.18,.1,.1,.04,.06,.10]):assert abs(x-v)<1e-13
            assert len(set(mon['human']))==len(set(mon['program']))==32
            fixed={a['i']:{k:a[k]for k in ('human','dialogue','source','focus','compare','compare_order')}for a in blocks}
            if late is None:late=fixed
            else:assert fixed==late
    assert len(seals)==1
    write(HROOT/'monitor.json',mon)
    write(HROOT/'static-steps.json',fixed)
    bad=deepcopy(blocks)
    bad[0]['human'][0]=bad[-1]['human'][1]
    breaks(lambda:plan.verify_schedule(bad,h,p,bag,proof,d))
    bad=deepcopy(blocks);bad[0]['weights'][3]=0
    breaks(lambda:plan.verify_schedule(bad,h,p,bag,proof,d))
    breaks(lambda:plan.assign(h,p,dict(list(bag.items())[:35]),proof,d))
    breaks(lambda:plan.assign(h,p,bag,{},d))
    snaps=dict(near_limits=[36,39,72],certified_work_limits=[1,163,576],simulation_only=True,validated_real_targets=0,
         formal_steps_executed=0,samples_generated=0,source_hashes=upstream,negative_fixtures=stats,fixtures=runs,
         static_plan=hashfile(HROOT/'static-steps.json'),monitor=hashfile(HROOT/'monitor.json'),
         monitors_outside_first_64_and_anchors=True,immutable_twin_blocks=288,version=hashfile(HERE_F/'fit_plan.py'),
         test=hashfile(Path(__file__)))
    write(CHECK/'schedule.json',snaps)
    print(dict(usable_thresholds=[36,72],sealed_monitor=len(seals),fixtures=len(runs),receipt_hash=hashfile(CHECK/'schedule.json')))
if __name__=='__main__':run()
