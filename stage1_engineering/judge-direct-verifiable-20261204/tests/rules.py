"""Synthetic CPU tensors and receipt fixtures. No model is constructed or run."""
import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from study import *
from gates import *
from contract import *
from transformers import AutoTokenizer
import torch,numpy as np
def ensure_error(f):
    try:f()
    except (ValueError,AssertionError):return
    raise AssertionError('invalid input accepted')
def run():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    convert=lambda x:tok.encode(x,add_special_tokens=False)
    xyz=d_layout(tok,'A neutral question','A neutral answer')
    ids=convert('Score: 2\nScore: 5')+[151645]
    returned=natural_context(tok,xyz,ids)
    assert returned[0]==xyz[0]+convert('Score: ') and ids[len(convert('Score: '))]==17
    assert natural_context(tok,xyz,convert('No mark')+[151645]) is None
    assert natural_context(tok,xyz,convert('Score: 4')+[151645])==returned
    ensure_error(lambda:natural_context(tok,xyz,convert('Score: 4')))
    ensure_error(lambda:natural_context(tok,xyz,[151645,15,151645]))
    bs=read(HOME/'private/blocks.json');progs={r['id']:r for r in read(HOME/'private/train-pairs.json')}
    probe=next(x for x in bs if x['program'] and any(not h['mask'] for h in x['human']))
    used=[];pcalls=[];kcalls=[]
    def hv(i,j):
        used.append((i,j));return torch.zeros(152064,dtype=torch.float64)
    def pv(k):
        pcalls.append(k);return torch.zeros(152064,dtype=torch.float64)
    def kv(s,k):
        kcalls.append([s,k]);return torch.tensor(0.,dtype=torch.float64)
    probeloss=block_loss(probe,progs,hv,pv,kv)
    ratio=sum(Fraction(*h['weight']) for h in probe['human'] if h['mask'])*coefficient('human')/4+coefficient('program')
    assert abs(probeloss.item()-float(ratio)*np.log(2))<1e-14 and kcalls==[probe['kl']]
    assert set(used)=={(h['position'],j) for h in probe['human'] if h['mask'] for j in (0,1)} and set(pcalls)==set(progs[probe['program']]['keys'])
    digits=convert('0');assert digits==[15] and [convert(str(i)) for i in range(6)]==[[15+i] for i in range(6)]
    a=torch.zeros(152064,dtype=torch.float64,requires_grad=True);b=torch.zeros_like(a,requires_grad=True)
    loss=bt(a,b);ga,gb=torch.autograd.grad(loss,(a,b))
    assert torch.equal(ga,-gb) and ga[20]<0 and ga[15]>0 and ga.count_nonzero()==6 and loss.item()==np.log(2)
    zeros=torch.zeros_like(a);assert raw_kl(zeros,zeros.detach()).item()==0
    changed=zeros.clone();changed[24000]=3
    assert utility(changed)==utility(zeros) and raw_kl(changed,zeros).item()>0
    ng=torch.autograd.grad(bt(a,b)*0,(a,b));assert all(g.count_nonzero()==0 for g in ng)
    d=design.distribution(changed.numpy());assert abs(d[0]-utility(changed).item())<1e-15 and d[1]<.5
    assert pvalue(5,0)==Fraction(1,32) and holm_pair(Fraction(1,40),Fraction(1,20)) and not holm_pair(Fraction(1,32),Fraction(1,32))
    pairs=read(HOME/'private/held-pairs.json');sealed=sorted({r['source'] for r in pairs})
    def fake(fails):
        return {k:((5. if (j==r['winner_slot'])!=(r['source'] in fails) else 0.),1.) for r in pairs for j,k in enumerate(r['keys'])}
    live=fake(set());prior=fake(set(sealed[:40]));assert closed(pairs,prior,prior,live)[0]=='REGRESSION'
    assert closed(pairs,live,prior,live)[0]=='STOP_CLOSED'
    # Exercise each cutoff through the actual 384-pair scorer. Only one absolute
    # gate fails in each boundary-minus-one fixture; all its other gates pass.
    attrs={r['source']:(r['style'],r['label_type']) for r in pairs}
    def group(style,kind):
        return [k for k in sealed if attrs[k][0].startswith(style) and attrs[k][1]==kind]
    short_numeric=group('short','numeric')
    dual_numeric=group('dual','numeric')
    assert len(short_numeric)==24
    absolute_tests={'all':(168,short_numeric+dual_numeric[:1],24),
                    'dual':(84,dual_numeric,12),
                    'discrete':(84,group('short','discrete'),12),
                    'natural_cot':(42,group('natural_cot','numeric'),6)}
    boundary={}
    always_wrong=fake(set(sealed))
    for name,(minimum,ordered,misses) in absolute_tests.items():
        for extra in (0,1):
            expected='STOP_CLOSED' if extra else 'REGRESSION'
            result,metrics=closed(pairs,always_wrong,always_wrong,fake(set(ordered[:misses+extra])))
            assert result==expected and metrics['counts'][name]==minimum-extra
            assert all(metrics['counts'][k]>=t for k,(t,_,_) in absolute_tests.items() if k!=name)
        boundary[name]=[minimum,minimum-1]
    # Nonzero losses distinguish net gain from the count of newly correct sources.
    terminal=fake(set(sealed[:2]))
    for position,label in enumerate(('raw','cal')):
        for net in (22,21):
            baselines=[always_wrong,always_wrong]
            baselines[position]=fake(set(sealed[2:2+net+2]))
            result,metrics=closed(pairs,*baselines,terminal)
            crossing=metrics['paired_vs_raw_cal'][position]
            assert (crossing['gained'],crossing['lost'],crossing['net'])==(net+2,2,net)
            assert holm_pair(*(Fraction(z['p']) for z in metrics['paired_vs_raw_cal']))
            assert result==('REGRESSION' if net==22 else 'STOP_CLOSED')
        boundary['net_vs_'+label]=[22,21]
    bad=dict(live);bad[next(iter(bad))]=(2.,.49);assert closed(pairs,prior,prior,bad)[0]=='STOP_CLOSED_INSTRUMENT'
    bad.pop(next(iter(bad)));ensure_error(lambda:closed(pairs,prior,prior,bad))
    g=read(CAL/'formal/verification/public-pairs.json');bins=read(HOME/'private/public-strata.json')
    # Synthetic: force correct in all directions and test the full interval/strata implementation.
    full={r['id']+'_'+str(j):(4. if j==r['direct_winner'] else 0.,1.) for r in g for j in (0,1)}
    ok,m,bins_out=regression(g,full,bins);assert ok and m['strict']==287 and m['short']==115 and m['mechanical']==4
    assert sum(v['n'] for v in bins_out['cal']['strata'].values())==287
    for field,cut in [('mechanical',4),('strict',232),('short',65),('near',49),('long',146)]:
        assert public(dict(m,**{field:cut})) and not public(dict(m,**{field:cut-1}))
    assert not public(dict(m,base_lo=0)) and not public(dict(m,cal_lo=-.03))
    assert not public(dict(m,anchor_Z=[1.]*7+[None]))
    group=[(v/2,1.,str(v)) for v in range(7)]
    assert pool([group]*16) and not pool([[(1.,1.,str(i)) for i in range(7)]]*16)
    over=group[:6]+[(5.,1., 'x'*2501)];assert not pool([over]*16)
    ensure_error(lambda:pool([group]*15))
    assert route('D0',True,False,True)=='INCOMPLETE' and route('POOL',True,True,True)=='REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY'
    save(HOME/'checks/rules.json',dict(token_first_natural=True,digits=[15,16,17,18,19,20],labels_excluded_from_input=True,
         synthetic_full_vocab=152064,zero_copy_KL=0,positive_non_digit_KL=raw_kl(changed,zeros).item(),
         bt_grad_nonzero_digits=6,opposite_gradient=True,mask_zero=True,public_boundary_cases=True,
         source_unit_and_comparator_cases=True,closed_pass_and_first_fail=boundary,pool_cap_and_order_boundaries=True,model_runs=0))
    print('CPU tensor identities, strict thresholds, invalid packages and routes verified')
if __name__=='__main__':run()
