"""One optimizer lineage for direct human and program BT plus the two raw-base KLs."""
import sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from kernel import *
from checkpoint_io import validated_checkpoint,save_optimizer_rng,restore_optimizer_rng
assert stage in ('smoke','restore','fit')
official=stage=='fit'
dest=F/('checkpoints' if official else 'smoke')
out=F/'steps' if official else F/'smoke'/('steps-'+stage)
out.mkdir(exist_ok=True);rows=read(F/'teacher/index.json')
assert rows['protocol']==PIN and rows['init']==init and rows['device']==uuid
teachers={}
for a in rows['rows']:
    kind,key=a['binding']['kind'],a['binding']['id'];fp=anchor_file(kind,key)
    assert a['binding']==anchor_binding(kind,key) and a['equal'] and a['KL']==0 and sha(fp)==a['sha256']
    teachers[kind,key]=fp
assert len(teachers)==48
opt=torch.optim.AdamW(list(params.values()),lr=5e-5,betas=(.9,.999),eps=1e-8,weight_decay=.01)
def utility(v):return torch.dot(v[15:21].double().softmax(-1),torch.arange(6,device='cuda',dtype=torch.float64))
def pair(slot,kind='human',remat=False):
    if kind=='human':
        w=slot['winner_slot'];keys=[f"{slot['position']:04}-{j}" for j in range(2)]
        c=float(Fraction(3,5)*Fraction(*slot['weight'])/4)
    else:
        w=slot['winner_slot'];keys=slot['keys'];c=coefs['program']
    def pull(k):return proj(layout(k,kind),1)[0]
    if remat:
        with torch.no_grad():
            raw=[pull(k) for k in keys];u=[utility(v) for v in raw];gap=u[w]-u[1-w];loss=nnf.softplus(-gap);deriv=-c*torch.sigmoid(-gap)
        for j,k in enumerate(keys):
            v=pull(k);assert torch.equal(v,raw[j]);(utility(v)*(deriv if j==w else -deriv)).backward()
    else:
        raw=[pull(k) for k in keys];u=[utility(v) for v in raw];gap=u[w]-u[1-w];loss=nnf.softplus(-gap);(c*loss).backward()
    assert torch.isfinite(loss) and loss.item()>0
    vectors=[v.detach().cpu().contiguous() for v in raw]
    return dict(kind=kind,keys=keys,winner=w,coefficient=c,loss=loss.item(),term=c*loss.item(),u=[i.item() for i in u]),vectors
def cache(kind,key):return load_file(str(teachers[kind,key]),device='cuda:0')['logits']
def stream(kind,key,initial=False):
    t=time.monotonic();y=kl_read(kind,key);teacher=cache(kind,key);v=self_kl(y,teacher)
    if initial:assert torch.equal(y.detach(),teacher) and v.item()==0
    (v*coefs[kind]).backward();raw=v.item();assert math.isfinite(raw) and raw>=-1e-12
    y=y.detach().contiguous().cpu()
    return dict(id=key,kind=kind,loss=raw,coefficient=coefs[kind],term=raw*coefs[kind],rows=len(y),seconds=time.monotonic()-t),y
def block(b,folder,update=True,details=False,initial=False):
    folder.mkdir(exist_ok=True);start=time.monotonic();opt.zero_grad(set_to_none=True);terms=[];vectors={};timing={}
    for j,s in enumerate(b['human']):
        if not s['mask']:
            terms.append(dict(kind='human',position=s['position'],row=s['row'],mask=0,forwards=0,term=0.));continue
        r,vs=pair(s);terms.append(dict(**r,position=s['position'],row=s['row'],mask=1))
        for i,v in enumerate(vs):vectors[f'human_{j}_{i}']=v
    timing['human']=time.monotonic()-start;t=time.monotonic()
    if b['program']:
        r,vs=pair(pairs[b['program']],'program');terms.append(dict(**r,id=b['program']))
        for i,v in enumerate(vs):vectors[f'program_{i}']=v
    timing['program']=time.monotonic()-t
    kind,key=b['kl'];kl,y=stream(kind,key,initial=initial);terms.append(kl);vectors['kl_live']=y;timing[kind]=kl['seconds']
    t=time.monotonic();norm=float(torch.nn.utils.clip_grad_norm_(list(params.values()),1,error_if_nonfinite=True))
    assert norm>0 and all(v.grad is None and v._version==ver for v,ver in frozen)
    grad=sig((n,v.grad) for n,v in params.items()) if details or official else None
    if update:opt.step()
    torch.cuda.synchronize()
    path=folder/'logits.safetensors';tmp=path.with_suffix('.tmp');save_file(vectors,str(tmp));tmp.replace(path)
    value=math.fsum(x['term'] for x in terms)
    result=dict(step=b['step'],terms=terms,raw_sha256=sha(path),timing=timing,update_and_io=time.monotonic()-t,
                loss=value,preclip=norm,grad=grad,updated=update,elapsed=time.monotonic()-start,lease=os.environ['RUN_LEASE'],protocol=PIN)
    write(folder/'receipt.json',result);return result
def opt_sha():return sig((n+'/'+k,v) for n,param in params.items() for k,v in opt.state[param].items() if torch.is_tensor(v))
def rng_sha():
    ns=np.random.get_state();h=hashlib.sha256()
    h.update(repr(random.getstate()).encode());h.update(repr((ns[0],*ns[2:])).encode());h.update(ns[1].tobytes())
    for v in [torch.get_rng_state(),*torch.cuda.get_rng_state_all()]:h.update(v.cpu().numpy().tobytes())
    return h.hexdigest()
binding=dict(protocol=PIN,inputs=sha(F/'checks/fit-inputs.json'),schedule=bind['schedule'],teacher=sha(F/'teacher/index.json'),initial=init,uuid=uuid)
def cursor(i):
    if i==len(blocks):return None
    return hashlib.sha256(json.dumps(blocks[i],sort_keys=True,separators=(',',':')).encode()).hexdigest()
def commit(i):
    target=dest/f'{i:04}';tmp=dest/f'.pending-{i:04}-{time.time_ns()}';tmp.mkdir()
    model.save_pretrained(str(tmp/'adapter'),safe_serialization=True,save_embedding_layers=False)
    save_optimizer_rng(tmp/'state.pt',i,cursor(i),opt,torch.cuda)
    c=dict(step=i,next_block=cursor(i),binding=binding,param_sha=sig(params.items()),opt_sha=opt_sha(),rng_sha=rng_sha(),
           files={str(f.relative_to(tmp)):sha(f) for f in sorted(tmp.rglob('*')) if f.is_file()})
    write(tmp/'commit.json',c)
    if target.exists():
        assert read(target/'commit.json')['param_sha']==c['param_sha'] and read(target/'commit.json')['opt_sha']==c['opt_sha'] and read(target/'commit.json')['rng_sha']==c['rng_sha']
        import shutil;shutil.rmtree(tmp)
    else:tmp.rename(target)
    return c
def restore(i):
    cp=dest/f'{i:04}';c=validated_checkpoint(cp,binding)
    assert c['next_block']==cursor(i)
    set_peft_model_state_dict(model,load_file(str(cp/'adapter/adapter_model.safetensors')))
    restore_optimizer_rng(cp/'state.pt',i,cursor(i),opt,torch.cuda)
    assert c['opt_sha']==opt_sha() and c['param_sha']==sig(params.items()) and c['rng_sha']==rng_sha()
def comparison(r):
    return dict(step=r['step'],loss=r['loss'],preclip=r['preclip'],grad=r['grad'],params=sig(params.items()),optimizer=opt_sha(),rng=rng_sha(),cursor=cursor(r['step']),raw_tensor_values=sig(load_file(str(out/f"{r['step']:04}"/'logits.safetensors')).items()))
def smoke():
    errors={};nonzero={}
    for kind,s in [('human',plan['shortest_human']),('program',pairs[plan['shortest_program']])]:
        opt.zero_grad(set_to_none=True);first,_=pair(s,kind)
        gradients={n:v.grad.detach().cpu().clone() for n,v in params.items()}
        nonzero[kind]=any(g.count_nonzero().item()>0 for n,g in gradients.items() if 'lora_B' in n)
        opt.zero_grad(set_to_none=True);second,_=pair(s,kind,True)
        den=sum(g.double().square().sum().item() for g in gradients.values())
        err=sum((gradients[n].double()-v.grad.cpu().double()).square().sum().item() for n,v in params.items())
        errors[kind]=math.sqrt(err/den);assert nonzero[kind] and errors[kind]<=1e-5 and first==second
    for kind,group in [('dialogue',dialogue),('score',score)]:
        t=cache(kind,sorted(group)[0])[:3].float();x=t.clone();x[:,::7]+=.125;x.requires_grad_(True)
        dense=(t.double().softmax(-1)*(t.double().log_softmax(-1)-x.double().log_softmax(-1))).sum()/len(x)
        raw=self_kl(x,t,1);assert dense.item()>0 and raw.item()>0
        a=torch.autograd.grad(dense,x)[0];b=torch.autograd.grad(raw,x)[0]
        errors[kind]=float((a-b).norm()/a.norm());assert errors[kind]<=1e-5
    write(F/'smoke/gradients.json',dict(relative_L2=errors,nonzero_B=nonzero))
    opt.zero_grad(set_to_none=True);utility(proj(layout(plan['longest_key']),1)[0]).backward()
    for kind,s in [('human',plan['longest_human']),('program',pairs[plan['longest_program']])]:
        opt.zero_grad(set_to_none=True);pair(s,kind)
    for kind,group in [('dialogue',dialogue),('score',score)]:
        k=max(group,key=lambda k:len(group[k]['prefix'])+len(group[k]['target']) if kind=='dialogue' else len(group[k]['xyz'][0]))
        opt.zero_grad(set_to_none=True);stream(kind,k,initial=True)
    # Whole-block quartiles, masks and each KL identity measured for the wall forecast.
    witnesses=set(plan['quartiles']+plan['masked_blocks'])
    for kl_kind in ('dialogue','score'):
        witnesses.add(next(b['step'] for b in blocks if b['program'] and b['kl'][0]==kl_kind))
    for i in sorted(witnesses):
        heartbeat(stage,action='real timing / gradient witness',step=i)
        block(blocks[i-1],out/f'w{i:04}',False,initial=True)
    for i in (1,2):
        r=block(blocks[i-1],out/f'{i:04}',True,details=True,initial=i==1)
        if i==1:
            t=time.monotonic();commit(i);write(F/'smoke/checkpoint-time.json',dict(seconds=time.monotonic()-t))
    write(F/'smoke/continuous.json',comparison(r))
    peak=torch.cuda.max_memory_reserved();total=torch.cuda.get_device_properties(0).total_memory
    write(F/'smoke/peak.json',dict(reserved=peak,allocated=torch.cuda.max_memory_allocated(),headroom=total-peak,total=total))
    assert total-peak>=2**30
def fit():
    permit=read(F/'checks/fit-admission.json');assert permit['route']=='ONE_FIT' and permit['binding']==binding
    ids=sorted(int(x.name) for x in dest.iterdir() if x.name.isdigit() and (x/'commit.json').exists())
    first=max(ids,default=0)
    if first:restore(first)
    seal(dest/'fit-origin.json',dict(protocol=PIN,binding=binding,init=init,seed=seed,sole_lineage='DirectVerifiable-Cal'))
    for b in blocks[first:]:
        i=b['step'];folder=out/f'{i:04}';prior=read(folder/'receipt.json') if (folder/'receipt.json').exists() else None
        if prior:folder=out/f"replay-{os.environ['RUN_LEASE']}-{i:04}"
        r=block(b,folder,True,initial=i==1)
        if prior:
            assert (prior['loss'],prior['preclip'],prior['grad'])==(r['loss'],r['preclip'],r['grad'])
            ref=load_file(str(out/f'{i:04}'/'logits.safetensors'));cur=load_file(str(folder/'logits.safetensors'))
            assert ref.keys()==cur.keys() and all(torch.equal(ref[k],cur[k]) for k in ref)
        if i==1 or i%64==0 or i==1277:commit(i)
        heartbeat(stage,action='formal fit',step=i,total=1277)
if stage=='smoke':smoke()
elif stage=='restore':
    restore(1);r=block(blocks[1],out/'0002',True,details=True);c=comparison(r)
    write(F/'smoke/restored.json',c);assert c==read(F/'smoke/continuous.json')
else:fit()
