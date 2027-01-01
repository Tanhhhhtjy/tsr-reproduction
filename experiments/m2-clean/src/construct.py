"""Landlock-isolated deterministic construction of C5 and the two complete training schedules."""
from pathlib import Path
import sys,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
from isolate import restrict
cpu()
DATA=F/'m1-visible.jsonl'
TRAIN=[F/s for s in ('arm-5.jsonl','slots-5.jsonl','tokens-5.jsonl','schedule-5.json')]
allowed=[DATA,F/'system.json',LM/'tokenizer.json',LM/'tokenizer_config.json']
abi=restrict([*allowed,HERE/'rule.py',HERE/'pins.py',HERE/'isolate.py',sys.prefix,'/usr/local/lib/python3.10','/usr/lib','/lib','/etc/ld.so.cache','/dev/null','/proc/self/status','/proc/self/stat',*TRAIN,K/'training-lock.json'])
deny=[]
# Each negative test checks the kernel's refusal. No external label is opened, even for a test.
for sentinel in [OLD/'inputs/slots-2.jsonl',OLD/'inputs/eval.jsonl',OLD/'results/gen/M1.jsonl',OLD/'results/gen/A2s42.jsonl',OLD/'results/judges/J-Raw.jsonl',OLD/'protocol.json',OLD/'inputs/routing.jsonl',POOL]:
    try:fd=os.open(sentinel,os.O_RDONLY)
    except PermissionError:deny.append(str(sentinel.relative_to(E)))
    else:os.close(fd);raise AssertionError('kernel read barrier failed')
guard(allow_meta=False)
opened=set()
def trace(event,args):
    if event!='open' or isinstance(args[0],int):return
    f=Path(os.fsdecode(args[0])).absolute()
    if not f.is_relative_to(P) or f.is_relative_to(Path(sys.prefix)):return
    if args[2] & (os.O_WRONLY|os.O_RDWR):
        assert f in {p.with_name('.'+p.name+'.'+str(os.getpid())) for p in [*TRAIN,K/'training-lock.json']},f
        return
    if f.is_relative_to(HERE)or f in TRAIN or f==K/'training-lock.json':return
    assert f in allowed,f
    opened.add(str(f))
sys.addaudithook(trace)
from rule import Edge,tags,proxy,solve
import tokenizers
assert all(os.getenv(k)=='1'for k in ['OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'])
assert file(DATA)=='a3d6e5bb8ded263102f0a0063031fff87a606c85afd9e276451fa2f0e827cd38'
tk=tokenizers.Tokenizer.from_file(str(pin(LM/'tokenizer.json')))
assert read(pin(LM/'tokenizer_config.json'))['eos_token']=='<|end_of_text|>'
system=read(pin(F/'system.json'))['system']
def enc(t):return tk.encode(t,add_special_tokens=False).ids
def reply(t):
    a=enc(t.strip());assert a and max(a)<128000
    return a+[128001]
def prompt(q):
    return [128000]+enc(f'<|system|>\n{system}<|end_of_text|>\n<|user|>\n{q}<|end_of_text|>\n<|assistant|>\n')
visible=list(rows(DATA))
assert len(visible)==len({r['uid']for r in visible})==768
xs=[];tally=collections.Counter()
for r in visible:
    assert set(r)=={'uid','pool','q','texts','slots','champ','edges'}
    u,p,q,t=r['uid'],r['pool'],r['q'],r['texts']
    assert len(t)==7 and len(r['champ'])<=1
    reps={}
    for i,c in enumerate(t):
        if c.strip() and len(c)<=2500:reps.setdefault(c,i)
    assert sorted(reps.values(),key=lambda i:th(f'{p}:{i}:{t[i]}'))==r['slots']
    h={i:frozenset(tags(t[i]))for i in reps.values()}
    lengths={i:len(reply(t[i]))for i in h}
    plen=len(prompt(q));seen=set()
    for e in r['edges']:
        tally['all']+=1
        i,j=e['i'],e['j'];ab,ba=e['ab'],e['ba']
        ij=tuple(sorted((i,j)));assert i!=j and i in h and j in h and ij not in seen;seen.add(ij)
        assert e['key']==f'{p}.{i}.{j}'and e['side']in ('hi','lo','extra')
        if ab is None or ba is None or not ab*ba<0:continue
        d=(ab-ba)/2
        assert d==e['delta'] and e['order']=='same' and abs(d)<=5
        i,j=(i,j)if d>0 else(j,i)
        assert (e['side']=='extra' and e['winner']is None)or e['winner']==i
        if abs(d)<.3 or len(t[i])>2100 or not 1<=abs(len(t[i])-len(t[j]))<=250:continue
        if e['side']=='lo':continue
        x,y=proxy(q,h[i]),proxy(q,h[j])
        if x-y:continue
        step=str(e['wave'])+'_'+e['side']
        xs.append(Edge(e['key'],u,i,j,len(t[i]),len(t[j]),lengths[i],lengths[j],plen+max(lengths[i],lengths[j]),step,'same',abs(d),r['champ']==[i],False,h[i],h[j],x,y))
        tally[step]+=1
assert (tally['all'],len(xs),len(set(x.uid for x in xs)))==(6171,1003,474)
y,rec=solve(xs)
assert rec['witness']==WITNESS,('STOP_WITNESS',rec['witness'])
pick={x.uid:x for x in y}
raw=[];slot=[];tokens=[]
for r in visible:
    u,p,q,t=r['uid'],r['pool'],r['q'],r['texts']
    if u not in pick:continue
    e=pick[u];i,j=e.pos,e.neg
    assert t[i].strip()!=t[j].strip()
    raw.append(dict(uid=u,user=q,positive=t[i],negative=t[j]))
    slot.append(dict(uid=u,key=e.key,left=[p,i],right=[p,j],chars=[e.p,e.n],tokens=[e.tokp,e.tokn],hashes=[th(z)for z in (q,t[i],t[j])],margin=e.margin,stage=e.step,champion=e.champ,removed=sorted(e.proxy_n-e.proxy_p)))
    tokens.append(dict(uid=u,prompt=prompt(q),positive=reply(t[i]),negative=reply(t[j])))
def schedule(seed):
    indices=list(range(len(raw)));random.Random(seed).shuffle(indices)
    return [[indices[h:h+2]for h in range(i,min(i+8,len(indices)),2)]for i in range(0,len(indices),8)]
plans={str(s):schedule(s)for s in (42,43)}
for plan in plans.values():
    assert len(plan)==43 and [len(sum(g,[]))for g in plan]==[8]*42+[2]
    assert sorted(sum(sum(plan,[]),[]))==list(range(338))
assert len(raw)==len(slot)==len(tokens)==338
buffers=[''.join(js(a)+'\n'for a in vals).encode()for vals in (raw,slot,tokens)]
buffers.append((json.dumps(plans,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode())
for path,buf in zip(TRAIN,buffers):put(path,buf)
summary=dict(n=len(raw),by_qa=dict(collections.Counter(x.uid[:3]for x in y)),long=sum(e.d>0 for e in y),long_tokens=sum(e.dt>0 for e in y),char_sum=sum(e.d for e in y),token_sum=sum(e.dt for e in y),max_tokens=max(e.mx for e in y),champions=sum(e.champ for e in y),removed=sum(bool(e.proxy_n-e.proxy_p)for e in y),answers=sum(e.tokp+e.tokn for e in y),added=sum(bool(e.proxy_p-e.proxy_n)for e in y),over=sum(e.p>2100 for e in y))
lock=K/'training-lock.json'
doc=dict(training={str(p.relative_to(D)):hashlib.sha256(b).hexdigest()for p,b in zip(TRAIN,buffers)},stats={'5':summary},inputs={str(p):file(p)for p in allowed},landlock_abi=abi,blocked_sentinels=deny,visibility=sorted(opened),events=tally,selection=rec,unit_weight=True,source_order='question-file',tokenizers=tokenizers.__version__)
assert set(doc['inputs'])==opened
dump(lock,doc)
print('locked',rec['witness'],summary,flush=True)
