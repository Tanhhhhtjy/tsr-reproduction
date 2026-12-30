"""CPU-only numeric and physical fixtures, no model or real panel inference."""
import sys,ast,json,re,math,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import jobs,layout,templates,coordinates,truth,program,fit_plan,natural_cache,joint,engine3,gates,torch,check_train,operation
from contextlib import nullcontext
from types import SimpleNamespace
from collections import defaultdict
from itertools import product
def data(ui):
    h,p,d=fit_plan.population()
    near=read(COLD/'near-kept.json')
    registry=read(D/'PERMANENT_EXCLUSIONS.json')
    prev=read(D.parent/'d4/PERMANENT_EXCLUSIONS.json')
    assert len(registry['normalized_text_sha256'])==1487
    assert set(prev['normalized_text_sha256'])<set(registry['normalized_text_sha256'])
    for name in ('people','reserves','monitor','near-kept','reused-extractions'):
        assert hashfile(COLD/(name+'.json'))==hashfile(F/'v4r/private'/(name+'.json'))
    for name in ('witness-human','discard-human','general','dialogue-rows'):
        assert hashfile(PRIV/(name+'.json'))==hashfile(D.parent/('d2' if name.endswith('human') else 'd4')/'private'/(name+'.json'))
    old=read(F/'private/program.json')
    assert all(old[k]==p[k]for k in old)
    q=read(COLD/'quorum4.json')
    assert {**old,**q}==p and len(old)==576 and len(q)==48 and not set(old)&set(q)
    assert Counter(v['family']for v in p.values())=={k:48 for k in OLD+PROXY+('quorum4',)}
    assert not {th(program.norm(t))for v in [*p.values(),*near.values()] for t in [v['question'],*v['candidates']]}&set(registry['normalized_text_sha256'])
    w,m,y,pc=jobs.corpus()
    for src in (w,y,p):
        for v in src.values():
            assert truth.parse(v['question'])['value']==v['gold']
            assert [truth.claim(v['question'],u)[1]for u in v['candidates']]==v['claims']
    switches=Counter()
    for src in (q,w,y):
        q4=defaultdict(list)
        for v in src.values():
            if v['family']!='quorum4':continue
            words=v['question']
            a,z,b,c,u,r,t,s=re.fullmatch(r'A control board gives tag (\w+) when at least three of its four checks pass, otherwise tag (\w+)\. The checks are a pressure above (\d+), an active relay, a sealed hatch, and a sensor above (\d+)\. Pressure: (\d+)\. Relay: (active|idle)\. Hatch: (sealed|open)\. Sensor: (\d+)\. Which tag applies\?',words).groups()
            bits=[int(u)>int(b),r=='active',t=='sealed',int(s)>int(c)]
            assert (a if sum(bits)>2 else z)==v['gold']
            q4[v['source']].append(bits)
        for left,right in q4.values():
            assert sorted([sum(left),sum(right)])==[2,3]
            axis,=[i for i,(x,y)in enumerate(zip(left,right))if x!=y]
            switches[axis]+=1
    assert len(switches)==4
    b,mon=fit_plan.assign(h,p,near,p,d)
    raw=fit_plan.interleave({v['source']for v in p.values()},384,'roots')
    change=[i for i,(a,r) in enumerate(zip(raw,b),1)if a!=([r['source']] if r['source']else [])]
    assert len(change)==2 and change[0]<=64<change[1]
    assert all(v['source']not in {p[k]['source']for k in mon['program']}for v in b[:64])
    assert 384==len(b)and sum(bool(v['program'])for v in b)==312 and sum(len(v['program'])for v in b)==650
    return dict(prior_normalized=1103,permanent=1487,v4r_identical_human=True,parents=288,extra=24,training=312,events=650,quota=1536,
        openings=384,nonprogram_steps=72,schedule_delta=change,delta_reason='Preserve first 64 step isolation of fixed 32+32 monitor by whole-root swap only.',changed_quorum_coordinates=switches)
def physical(ui):
    w,h,pg,hp=jobs.corpus()
    y0=layout.note(ui,ui.enc('Focus: NEVER TRANSFER THIS CANARY')+[151645])
    ns={k:y0 for k in [*w,*h,*hp]}
    y1=layout.note(ui,ui.enc('invalid note')+[151645])
    a=jobs.reviews(ui,ns,{},True)
    assert len([item for g in a for item in g[0].values()])==320
    def build(row,block):return jobs.paired(ui,'x','test',B,row['question'],row['candidates'],block)
    for k,r in {**h,**hp}.items():
        pair=build(r,y0)
        assert pair==build(r,y1)
        for _,s in pair:
            pos,n,width=s['slots'][0]
            assert n==0 and width==128 and sum(s['mask'][pos:pos+128])==0
            assert s['ids'][pos:pos+128]==[151643]*128 and s['ref_digest']==idh([])
            assert 'NEVER TRANSFER' not in ui.decode(s['ids'])
    for r in list(pg.values())+list(w.values()):
        rec=templates.program_template(ui,'q',r)
        for s in rec['orders']:
            x=ui.decode([v for v,n in zip(s['ids'],s['mask'])if n])
            seq=['<|im_start|>user\nAuthoritative Reference:', '\nExtracted Claim A:', '\nExtracted Claim B:', '\nTie-break context ONLY', '\nQuestion: ', '\nResponse A: ', '\nResponse B: ']
            pos=[x.index(v)for v in seq]
            assert pos==sorted(pos)
        pack,xy,gold,spans,win=joint.digit_pack(rec,'cpu',[15,20])
        assert xy.shape==(2,len(gold)+4)
        assert gold.tolist()==sum([t['body']for t in rec['orders']],[])
        assert all(ui.decode(x['body']).endswith('.\n')and 'Score'not in ui.decode(x['body']) for x in rec['orders'])
        for y in rec['extract']:
            _,st,tgt=joint.seq_pack(y,'cpu')
            assert st==len(y['ids'])-1 and tgt.tolist()==y['target']
    xx=pair[0][1]
    for lines,score in product([1,3,4,5],range(6)):
        text=('One difference.\n'*lines)+'Score A: '+str(score)+'\nScore B: 3'
        item=dict(ids=ui.enc(text)+[151645])
        for reader in [natural_cache.one,templates.human_tape]:
            tape,reason=reader(ui,xx,item)
            assert (reason=='ok')==(lines<=4),reason
            if tape:
                x=joint.compare_target(tape)
                assert ui.decode(x)==text.split('Score A: ')[0]+'Score A: '
                assert tape['suffix'][len(x)]==15+score and x==tape['suffix'][:tape['coords'][0]]
                u=joint.seq_pack({**tape,'target':x},'cpu')
                assert u[2].tolist()==x and u[0]['input_ids'][0].tolist()==tape['ids']+x[:-1]
    return dict(objective_dual_tapes=384,open_dual_tapes=128,compare_digit_exclusion_fixtures=48,
                compare_CE_ends_before_marker=True,top_table=True,focus_injection=0,physical_hidden=128,expanded_post=320)
def numeric():
    torch.manual_seed(812)
    gap={}
    for x in [-5.,-2.,0.,1.,3.,4.5,5.]:
        u=torch.tensor([[x,0.],[0.,x]],requires_grad=True,dtype=torch.float64)
        loss,terms=joint.pair_terms(u,0,False)
        loss.backward()
        dx=2*float(u.grad[0,0])
        assert abs(dx+1/(1+math.exp(x)))<1e-11 and dx<0
        gap[str(x)]=dx
    for flag,w in product((False,True),(0,1)):
        u=torch.tensor([[4.2,.1],[3.,1.1]],requires_grad=True,dtype=torch.float64)
        assert torch.autograd.gradcheck(lambda z:joint.pair_terms(z,w,flag)[0],(u,))
        l,t=joint.pair_terms(u,w,flag)
        assert abs(float(l.detach())-check_train.pred(t.tolist()+u.flatten().tolist(),w,flag))<1e-11
    currents=[]
    for count in (1,2,7,9):
        teacher=torch.randn(count,152064,dtype=torch.float64)
        x=teacher.clone().requires_grad_()
        y=joint.self_kl(x,teacher,chunk=3)
        y.backward()
        assert y.item()==0. and torch.count_nonzero(x.grad).item()==0
        z=(teacher+0.1*torch.randn_like(teacher)).requires_grad_()
        g=joint.self_kl(z,teacher);g.backward()
        assert g.item()>0 and torch.allclose(z.grad,(z.detach().softmax(-1)-teacher.softmax(-1))/count,atol=1e-14)
        currents.append(y.item())
    assert check_train.MASS==(44,16,6,3,7,4,10,10)
    return dict(bt_clear_pair_gradient=gap,finite_difference_tests=4,synthetic_initial_kl=currents,full_vocab=152064,real_gpu_kl='not measured')
def main():
    hidden_cpu();ui=jobs.interface()
    assert not torch.cuda.is_initialized()
    # Verify the original numeric 44-gate table statically, including every alias and strict inequality.
    def plan(file):
        tree=ast.parse(file.read_text())
        data=next(v.value for v in tree.body if isinstance(v,ast.Assign)and v.targets[0].id=='PANEL_PLAN')
        algorithm=next(v for v in tree.body if isinstance(v,ast.FunctionDef)and v.name=='card')
        return ast.literal_eval(data),ast.dump(algorithm)
    gate=V5/'analysis/gatecard.py';base=F/'v4r/analysis/gatecard.py'
    assert plan(gate)==plan(base)
    write(CHECK/'thresholds.json',dict(thresholds=plan(gate)[0],gates=44,identical_algorithm=True,prior=hashfile(base),code=hashfile(gate)))
    rec=dict(data=data(ui),physical=physical(ui),numeric=numeric(),io=operation.dirs())
    assert len(rec['io'])==20 and not torch.cuda.is_initialized()
    write(CHECK/'v5.json',rec);print(compact(rec))
if __name__=='__main__':main()
