"""PairCal's model-independent runtime. Model execution supplied only by a future accepted launcher."""
from pc import *
from panels import pair,sign
import torch,re
sys.path.insert(0,str(S/'src'))
from core import gradient_review,tensor_hash
sys.path.insert(0,str(S/'numerical-run/src'))
from frozen_kl import self_kl
def full_kl(current,teacher):
    hard(current.ndim==2 and current.shape[-1]==152064)
    return self_kl(current,teacher,chunk=2)
from pc_checkpoint import commit,restore
from drift import edit_ratio
from isolation import confine
from torch.nn.functional import softplus
ORDERS=('AB','BA')
MASS=dict(human=F(11,20),program=F(1,5),open_kl=F(1,10),program_kl=F(1,20),dialogue=F(1,10))
from qualitative import veto

def parse(ids,stop):
    eos=(151643,151645)
    hard(0<len(ids)<=224 and not any(i in eos for i in ids[:-1]))
    hard((stop=='EOS' and ids[-1] in eos) or (stop=='CAP' and len(ids)==224 and ids[-1] not in eos))
    k=pp.read_marks(ids)
    if k is None:return None
    a,b=k
    dec=lambda s:pp.tokenizer().decode(s,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    pre=dec(ids[:a]);text=pre[:pre.rindex('Score A:')]
    end=max(i for i in range(a+1) if text.startswith(dec(ids[:i])))
    hard(end<a<b and ids[a] in pp.DIGITS and ids[b] in pp.DIGITS)
    return dict(at=[a,b],body=end if text.strip() else 0)

def bound_row(binding,ids,stop,two):
    hard(set(binding)=={'pair','order','physical_sha','tokenizer','base','protocol','batch','runtime','capacity','stage'})
    hard(binding['order'] in ORDERS and binding['batch']==1 and binding['stage'] in ('cache','evaluation'))
    hard(binding['capacity']==(8192 if binding['stage']=='cache' else 4096))
    coords=parse(ids,stop)
    hard((coords is not None)==(two is not None))
    rowhash=None;decoded=None
    if coords:
        hard(tuple(two.shape)==(2,152064) and torch.isfinite(two).all().item())
        rowhash=tensor_hash(two);decoded=[]
        for v,i in zip(two,coords['at']):
            x=v.detach().cpu().double().numpy()
            u,z=pp.read_row(x,ids[i],3)
            decoded.append(dict(u3=u,u1=pp.read_row(x,ids[i],1)[0],Z=z))
    rec=dict(binding=binding,ids=ids,stop=stop,coords=coords,score_sha=rowhash,values=decoded)
    return dict(data=rec,sha256=hashobj(rec))

def identical(cache,online,expected,two):
    c=cache['data']
    if bound_row(expected,c['ids'],c['stop'],two)!=cache or online!=cache:
        raise ValueError('binding, token tape, coordinates or native row mismatch')
    return True

def teacher_input(inputs,rec,stream='BT'):
    x,m,p=inputs
    hard(layout_binding(x,m,p)==rec['binding']['physical_sha'])
    hard(rec['coords']==parse(rec['ids'],rec['stop']) and rec['coords'])
    a,b=rec['coords']['at'];n=len(x)
    if stream=='BT':end=b;rows=[n+a-1,n+b-1]
    elif stream in ('open_kl','program_kl'):
        end=rec['coords']['body']-1
        hard(end>=0)
        rows=list(range(n-1,n+end))
    else:raise ValueError('unknown loss')
    hard(n+end<=rec['binding']['capacity'])
    return (x+rec['ids'][:end],m+[1]*end,list(range(n+end))),rows

def teacher_project(model,inputs,coords,device):
    # Body KL or BOTH BT rows in one causal pass. Return only logits predicting the requested tokens.
    x,m,p=inputs
    hard(coords and coords[-1]==len(x)-1 and len(m)==len(p)==len(x))
    tensor=lambda t:torch.tensor(t,dtype=torch.long,device=device)[None]
    y=model(input_ids=tensor(x),attention_mask=tensor(m),position_ids=tensor(p),use_cache=False,num_logits_to_keep=len(x)-coords[0]).logits[0]
    return y[[i-coords[0] for i in coords]]

def utility(x):
    hard(x.shape==(2,152064) and torch.isfinite(x).all().item())
    return (x[:,15:21].double()/3).softmax(-1)@torch.arange(6,dtype=torch.float64,device=x.device)

def order_loss(logits,winner,order):
    hard(winner in (0,1) and order in ORDERS)
    w=winner^int(order=='BA');u=utility(logits)
    return softplus(u[1-w]-u[w])

def describe(rec):
    co=rec['coords']
    if not co:return None
    s=pp.tokenizer().decode(rec['ids'][:co['body']],skip_special_tokens=False,clean_up_tokenization_spaces=False)
    return dict(digits=[rec['ids'][i]-15 for i in co['at']],u=[m['u3'] for m in rec['values']],body=s)
def eligibility(kind,winner,ab,ba,gold=None,foil=None):
    hard(kind in ('human','program') and winner in (0,1))
    if ab is None or ba is None:return ['MASK_FORMAT']
    result=pair(ab['u'],ba['u'])
    if kind=='human':return []
    hard(gold is not None and foil is not None)
    errors=[]
    for i,(order,r) in enumerate(zip(ORDERS,[ab,ba])):
        w=winner^i;dg=r['digits']
        hard(len(dg)==2 and all(type(d) is int and 0<=d<=5 for d in dg))
        if dg[w]<dg[1-w]:errors.append(order+'/inverted_digit')
        errors.extend(order+'/'+err for err in veto(r['body'],w,gold,foil))
    if (1-2*winner)*result['delta']<=0:errors.append('nonpositive_signed_delta')
    return errors

def mini_slots(h):
    keys=sorted(h,key=int)
    return [keys[i:i+2] for i in range(0,128,2)],keys[128:160]
def micro_terms(step,h):
    # The disposable pre-cache update is human only. 2 pairs per step, no double weight.
    hard(1<=step<=64)
    pairids=mini_slots(h)[0][step-1]
    return [(k,o,h[k]['winner_slot'],MASS['human']*F(*h[k]['weight'])/4) for k in pairids for o in ORDERS]
def program_anchors(eligible,ps,drift):
    # 24 complete views, unique sources, round-robin by family x style; pass both orders.
    tab=defaultdict(list)
    banned={ps[k]['source'] for k in drift['program']}
    for k in sorted(eligible,key=lambda x:hh(('PairCal/KL/view/'+x).encode())):
        p=ps[k];tab[p['family'],p['style']].append(k)
    picked=[]
    cells=sorted(tab,key=lambda c:hh(('PairCal/KL/cell/'+'/'.join(c)).encode()))
    for depth in range(max(map(len,tab.values()),default=0)):
        for cell in cells:
            if depth>=len(tab[cell]):continue
            k=tab[cell][depth];src=ps[k]['source']
            if src not in banned:
                picked.append(k);banned.add(src)
                if len(picked)==24:return [v+'/'+o for v in picked for o in ORDERS]
    raise ValueError('not enough distinct eligible program KL views')

def info():
    blocks=read(SAFE/'schedule-mask.json')
    pairs={p['id']:p for p in read(W/'train-pairs.json')}
    h={f"{r['position']:04d}":r for b in blocks for r in b['human'] if r['safety_allowed']}
    anchors=[f"{r['position']:04d}"+'/'+o for r in read(SUP/'open-kl-anchors.json')['rows'] for o in ORDERS]
    wit=read(SUP/'witnesses.json')
    fixed={kind:[r['pair'] for r in wit['matched_pairs'][kind]] for kind in ('human','program')}
    drift={kind:[r['id'] for r in wit['drift'][kind]] for kind in ('human','program')}
    hard(len(h)==4773 and len(pairs)==1152 and len(set(anchors))==96)
    hard(set(h)|set(pairs)==set(read(D/'inputs/train-layouts.json')))
    hard(all(v.split('/')[0] in h for v in anchors))
    return blocks,h,pairs,anchors,fixed,drift,wit['gradient_steps']

def decisions_by_order(records,expected_bindings):
    blocks,h,pr,anchors,matched,drift,_=info()
    hard(set(records)==set(expected_bindings)=={(k,o) for k in (*h,*pr) for o in ORDERS})
    decisions={}
    sources={s['source']:s['rows'] for s in read(W/'train-sources.json')}
    for kind,table in [('human',h),('program',pr)]:
        for k,v in table.items():
            sides=[]
            for o in ORDERS:
                r=records[k,o];row=r['data'];bind=row['binding']
                hard(hashobj(row)==r['sha256'] and bind==expected_bindings[k,o])
                hard((bind['pair'],bind['order'],bind['stage'])==(k,o,'cache'))
                hard(row['coords']==parse(row['ids'],row['stop']))
                hard((row['coords'] is None)==(row['values'] is None))
                sides.append(describe(row))
            extra=[]
            if kind=='program':
                byvar={r['variant']:r for r in sources[v['source']]}
                i=v['variant'];hard(byvar[i]['slot']==v['winner_slot'])
                extra=[byvar[i]['value'],byvar[1-i]['value']]
            decisions[k]=eligibility(kind,v['winner_slot'],*sides,*extra)
    for key in set(anchors)|{p+'/'+o for group in (matched,drift) for ps in group.values() for p in ps for o in ORDERS}:
        c=records[tuple(key.split('/'))]['data']['coords']
        hard(c and c['body']>0,'D0 required anchor or witness missing')
    return decisions

def make_plan(active_h,active_p):
    blocks,h,ps,anchors,_,drift,_=info()
    hard(4535<=len(active_h)<=4773 and active_h<=h.keys(),'human coverage')
    hard(0<len(active_p)<=1152 and active_p<=ps.keys(),'program coverage')
    hard(len(blocks)==1277)
    dialog=read(DIALOG)
    hard(len(dialog)==24 and all(r['target'] and r['eos']==(r['target'][-1] in (151645,151643)) and (r['eos'] or len(r['target'])==384) for r in dialog.values()))
    extra=program_anchors(active_p,ps,drift)
    schedule=[];i=j=0;seen=[];hs=[];kl=Counter()
    sources=sorted({v['source'] for v in ps.values()},key=lambda x:hh(('VerifyCal/V2/order/'+x).encode()))
    order={(2*j+1)*1277//(2*576):s for j,s in enumerate(sources)}
    hard(len(order)==576)
    for t,b in enumerate(blocks):
        hard(b['step']==t+1 and b['human_divisor']==4 and b['source']==order.get(t))
        terms=[]
        for x in b['human']:
            key=f"{x['position']:04d}";hs.append(x['position'])
            if key in active_h:
                hard(x['safety_allowed'])
                terms.append(dict(kind='human',key=key,weight=x['weight'],winner=x['winner_slot']))
        views=[r['view'] for r in b['program']]
        hard((not views and not b['source']) or (len(views)==2 and {ps[k]['variant'] for k in views}=={0,1} and all(ps[k]['source']==b['source'] for k in views)))
        seen+=views
        for key in views:
            if key in active_p:terms.append(dict(kind='program',key=key,weight=[1,1],winner=ps[key]['winner_slot']))
        if t%2:
            hard(b['kl'][0]=='score')
            if ((t+1)//2)%3==0:
                anchor=['program_kl',extra[j%48]];j+=1
            else:
                anchor=['open_kl',anchors[i%96]];i+=1
        else:
            anchor=b['kl'];hard(anchor[0]=='dialogue' and anchor[1] in dialog)
        kl[anchor[0]]+=1
        schedule.append(dict(step=t+1,terms=terms,anchor=anchor))
    hard(set(seen)==ps.keys() and len(seen)==1152 and hs==list(range(5108)) and kl=={'dialogue':639,'open_kl':426,'program_kl':212})
    coef=dict(human=MASS['human']/8,program=MASS['program']*1277/(2*len(active_p)),open_kl=MASS['open_kl']*1277/426,program_kl=MASS['program_kl']*1277/212,dialogue=MASS['dialogue']*1277/639)
    return schedule,coef

def terms(block,co):
    for u in block['terms']:
        for order in ORDERS:
            yield u['kind'],u['key'],order,u['winner'],co[u['kind']]*F(*u['weight'])
    yield (block['anchor'][0],block['anchor'][1],None,None,co[block['anchor'][0]])

def losses(block,co,score_forward,kl_forward):
    for kind,key,order,w,c in terms(block,co):
        if order is not None:
            val=order_loss(score_forward(key,order),w,order)
        else:val=full_kl(*kl_forward(kind,key))
        yield kind,float(c)*val

def schedule_audit():
    _,h,p,anchors,f,d,steps=info()
    sched,co=make_plan(set(h),set(p))
    sums=Counter();counts=Counter()
    for b in sched:
        for kind,k,o,w,c in terms(b,co):
            sums[kind]+=c;counts[kind]+=1
    hard(counts==dict(human=9546,program=2304,open_kl=426,program_kl=212,dialogue=639))
    hard(all(sums[k]/1277==MASS[k] for k in ('program','open_kl','program_kl','dialogue')))
    hard(sums['human']/1277==sum((F(*a['weight']) for a in h.values()),F(0))*MASS['human']/5108)
    hard(len(steps)==32 and len(set(steps))==32)
    hard(all(len(v)==16 and set(v)<=(set(h) if k=='human' else set(p)) for x in (f,d) for k,v in x.items()))
    # Do not freeze hypothetical all-eligible program anchors as actual teachers.
    for b in sched:
        if b['anchor'][0]=='program_kl':b['anchor'][1]='PENDING_REAL_ELIGIBILITY'
    mini,hold=mini_slots(h)
    layout=read(D/'inputs/train-layouts.json')
    hard(len({layout[k]['question'] for k in sum(mini,[])+hold})==160)
    sources={s['source']:s['rows'] for s in read(W/'train-sources.json')}
    hard(len(sources)==576)
    for key,row in p.items():
        byvar={r['variant']:r for r in sources[row['source']]}
        hard(set(byvar)=={0,1} and byvar[row['variant']]['slot']==row['winner_slot'])
        hard(byvar[0]['value']!=byvar[1]['value'])
    write('inputs/closed-loop.json',dict(steps=mini,probe=hold,reuse_raw_only=True,distinct_questions=160))
    write('inputs/schedule-ceiling.json',sched)
    write('inputs/anchors-witness.json',dict(open_kl=anchors,dialogue=sorted(read(DIALOG)),drift=d,replay=f,gradient_steps=steps))
    write('checks/schedule.json',dict(meaning='All safety-admitted entries valid fixture. Post-cache keep set and denominator are unknown.',counts=counts,coefficients_at_full_eligibility={k:str(v) for k,v in co.items()},integrated_over_steps={k:float(v/1277) for k,v in sums.items()},masked_at_source=335,steps=1277,source_steps=576,sha=hashobj(sched)))
if __name__=='__main__':schedule_audit()

def restrict_stage(allowed,canaries):
    for p in map(Path,allowed):
        if p.resolve() in {D,E,R,*R.parents} or p.resolve().is_relative_to(D/'inputs'):
            raise PermissionError('require role-specific read-only view')
    return confine(allowed,canaries)

def guarded_receipts(package,records):
    """Fail closed if receipts came from another input universe even if the batch looks valid."""
    hard(package['stage']=='cache' and package['protocol'] and package['runtime'])
    layout=read(D/'inputs/train-layouts.json')
    hard(file(D/'inputs/train-layouts.json')==package['training_manifest'])
    expected={}
    for key,r in layout.items():
        for i,o in enumerate(ORDERS):
            expected[key,o]=dict(pair=key,order=o,physical_sha=r['layout'][i],tokenizer=package['tokenizer'],base=package['base'],protocol=package['protocol'],batch=1,runtime=package['runtime'],capacity=8192,stage='cache')
    dec=decisions_by_order(records,expected)
    good=lambda kind:{k for k,v in dec.items() if not v and layout[k]['kind']==kind}
    return dec,make_plan(good('human'),good('program'))


