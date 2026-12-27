"""Verify all earlier source identities and membership bounds independently using original model-free files."""
from pathlib import Path
import os,sys,hashlib,json,ast,re,collections,itertools,math,statistics
import numpy as np,torch,pyarrow as pa,pyarrow.compute as pc
from scipy.stats import spearmanr
from accelerate.data_loader import prepare_data_loader
from torch.utils.data import DataLoader
assert sys.flags.isolated and __debug__ and os.environ['CUDA_VISIBLE_DEVICES']==''
R=Path(__file__).resolve().parents[1];E=R.parent;C=R/'checks';P=E.parent;B=E/'judge-stage1-20261119/rebuild/run'
ht=lambda d:hashlib.sha256(d if isinstance(d,bytes)else d.encode()).hexdigest()
read=lambda p:json.loads(p.read_bytes());saved=lambda p:read(C/(p+'.json'))
Z=saved('earlier');k0=saved('earlier-rows');sets=saved('shared');u=saved('prior-order-evidence');table=saved('prior-order')
idx={}
for x in [Z,u,sets]:
    for f,k in x['pins'].items():
        if f not in idx:assert ht((P/f).read_bytes())==k
        assert idx.setdefault(f,k)==k
assert ht((C/'earlier-rows.json').read_bytes())==Z['raw_rows']and ht((C/'prior-order.json').read_bytes())==u['rows']
steps={};arch_states=0
for tag,r in Z['arms'].items():
    t=read(B/f'models/{tag}/trainer_state.json')['log_history'];s=read(B/f'models/{tag}/.done.json')['global_step']
    lc=(B/f'logs/{tag}.log').read_bytes()
    ids=[ast.literal_eval(a) for a in re.findall(r"\{'loss': .*?\}",lc.decode(errors='ignore'))]
    assert len(ids)==s
    steps[tag]=[int(d['rewards/accuracies']*4) for d in ids];arch_states+=s
    stop=[0,s//3,2*s//3,s];pre=r['thirds'];c=[*zip(stop,stop[1:]),(0,s),(1,s)]
    for (x,y),name in zip(c,[*pre,r['all'],r['without_first']],strict=True):
        at=t[x:y];k=steps[tag][x:y]
        assert name['positive']==sum(k) and name['local']==4*len(k)
        assert name['both_down_r_more']==sum(v['rewards/rejected']<v['rewards/chosen']<0 for v in at)
        assert name['both_down']==sum(max(v['rewards/rejected'],v['rewards/chosen'])<0 for v in at)
        assert name['all_four']==k.count(4)
        for s1,s2 in [('h','rewards/chosen'),('r','rewards/rejected'),('margin','rewards/margins'),('loss','loss')]:
            assert abs(statistics.mean(i[s2]for i in at)-name['means'][s1])<1e-12
    assert steps[tag]==[r['k']for r in k0[tag]]
def options(r):
    out=[]
    for a,text,num in zip(r['judgments'],r['responses'],r['scores'],strict=True):
        s=re.findall(r'(?i)\bscore:\s*(\S+)',a[0])if type(a)==list and len(a)==1 else []
        if len(s)!=1:continue
        v=s[0].strip('*' + chr(96)).rstrip('.,;')
        if re.fullmatch(r'[+-]?(\d+(\.\d*)?|\.\d+)',v) and 0<=float(v)<=5:
            assert float(v)==num
            out.append((num,text))
    return out
def choose(h,f=None):
    if not h:return None
    src='Mi';k=h
    if f and max(z[0]for z in f)>=max(z[0]for z in h):src='Mf';k=f
    hi=max(z[0]for z in k);lo=min(z[0]for z in h)
    if hi<=lo:return None
    for score,txt in k:
        if score==hi and len(txt)<=2500:
            for v,t in h:
                if v==lo and t.strip()!=txt.strip():return (ht(txt),ht(t),src,score,v)
    return None
src,fu=[read(B/f'data/iter0/0_{name}_judgement.json')for name in ['chosen','future']]
actual=collections.defaultdict(dict)
for i,(c,d) in enumerate(zip(src,fu,strict=True)):
    assert c['prompt']==d['prompt']
    a,b=options(c),options(d)
    for label,z in [('Mf0',choose(a)),('M1',choose(a,b))]:
        if z:actual[label][i]=(ht(c['prompt']),*z)
del src,fu
def validate_positions(k):
    x=table[k];n=len(x);length=n//32;short=n//8
    replicas=[]
    for rank in range(8):
        ld=prepare_data_loader(DataLoader(range(n),batch_size=1,drop_last=True,shuffle=True,num_workers=0),
            num_processes=8,process_index=rank,use_seedable_sampler=True,data_seed=42,put_on_device=False,split_batches=False)
        ld.set_epoch(0);replicas.append([int(t.item())for t in ld])
    assert all(len(v)==short for v in replicas)
    z=np.asarray(replicas).T.ravel()
    assert z.tolist()==[a['processed']for a in x[:len(z)]]
    folder=Z['arms'][k]['data']
    lookup=[P/f for f in u['pins']if f.endswith('dataset_info.json')and '/rank-0/'in f and str(B/'data'/folder/'train.json')in read(P/f)['download_checksums']]
    assert len(lookup)==(2 if k=='Mf0'else 1)
    for path in lookup:
        pos=None;ids=None
        for s in sorted(p for p in idx if p.startswith(str(path.parent.relative_to(P)))and p.endswith('.arrow')):
            with pa.ipc.open_stream(str(P/s))as stream:b=stream.read_all()
            if 'indices'in b.column_names and b['indices'][0].as_py()!=0:pos=b['indices'].to_numpy()
            if 'prompt_input_ids'in b.column_names:
                ids=np.column_stack([pc.list_value_length(b[q+'_input_ids']).to_numpy()for q in ['prompt','chosen','rejected']])
        assert pos is not None and ids is not None
        ordered=list(actual[k].items())
        assert len(ordered)==n
        for t,item in enumerate(x):
            id0=item['processed'];p=int(pos[id0]);oi,entry=ordered[p]
            assert item['i']==oi and item['j']==p and item['position']==t and tuple(item[y]for y in ['q','H','R','source','score','low'])==entry
            assert ids[id0].tolist()==item['lengths']
            assert item['step']==(t//32+1 if t<length*32 else None)and item['rank']==(t%8 if t<length*32 else None)
    observed=read(B/f'models/{k}/trainer_state.json')['log_history']
    seen=set()
    for start in range(0,n,32):
        lots=x[start:start+32]
        assert all((a['q']not in seen)==a['fresh']for a in lots)
        seen.update(s['q']for s in lots)
    for ix,key in enumerate(['chosen','rejected'],1):
        yy=[-v['logps/'+key] for v in observed[:length]]
        vl=np.array([a['lengths'][ix]for a in x[:length*32]]).reshape(length,4,8).sum(1)
        coeff=float(spearmanr(yy,vl[:,0]).statistic);d=u['arms'][k]['alignment'][key]
        assert abs(coeff-d['rho'])<1e-12 and coeff>d['best_other'][0]
    return {i['i']:i for i in x}
f=validate_positions('Mf0');d=validate_positions('M1')
def prove(k,tab,ids,ans):
    loc=[[i for i,a in tab.items()if a['step']==step and a['rank']==0]for step in range(1,len(steps[k])+1)]
    lo=hi=cnt=0
    for per,b in zip(steps[k],loc,strict=True):
        assert len(b)==4
        valid=[len(set(v)&ids)for v in itertools.combinations(b,per)]
        lo+=min(valid);hi+=max(valid);cnt+=len(set(b)&ids)
    assert [cnt,lo,hi]==[ans[c]for c in ['n','lower','upper']]
    return lo,hi
match={i for i in d if i in f and d[i]['rank']==0==f[i]['rank'] and d[i]['R']==f[i]['R']}
assert match==set(sets['paired']['paired']['ids'])
for tag,cv in sets['paired'].items():
    valid=lambda i:dict(paired=True,current=d[i]['source']=='Mi',same=d[i]['H']==f[i]['H'],
        future_tie=d[i]['source']=='Mf'and d[i]['score']==f[i]['score'],future_higher=d[i]['score']>f[i]['score'],
        fresh=d[i]['fresh']and f[i]['fresh'],later=f[i]['step']>=44 and d[i]['step']>=49,
        both_later_fresh=d[i]['fresh']and f[i]['fresh']and f[i]['step']>=44 and d[i]['step']>=49)[tag]
    ids={i for i in match if valid(i)}
    assert ids==set(cv['ids'])
    a,b=prove('Mf0',f,ids,cv['early']);c,e=prove('M1',d,ids,cv['late']);assert [c-b,e-a]==cv['net']
for k,tab in [('Mf0',f),('M1',d)]:
    ids=set(f)&set(d);cm={i for i in ids if d[i]['R']==f[i]['R']}
    tests=dict(common=ids,common_R=cm,same_text={i for i in cm if f[i]['H']==d[i]['H']},current={i for i in cm if d[i]['source']=='Mi'},
       tie={i for i in cm if d[i]['source']=='Mf'and f[i]['score']==d[i]['score']},up={i for i in cm if d[i]['score']>f[i]['score']},fresh_prompt={i for i in tab if tab[i]['fresh']},
       own_source_Mi={i for i in tab if tab[i]['source']=='Mi'},own_source_Mf={i for i in tab if tab[i]['source']=='Mf'},all=set(tab))
    if k=='M1':
        tests.update(own_input_seen_by_Mf0={i for i in ids if f[i]['step']},own_input_dropped_from_Mf0={i for i in ids if not f[i]['step']},own_input_absent_from_Mf0=set(d)-ids)
    else:tests.update(not_admitted_M1=set(f)-ids)
    assert tests.keys()==sets['marginal'][k].keys()
    for tag,g in tests.items():prove(k,tab,g,sets['marginal'][k][tag])
tai={x['i']for x in saved('schedule')if x['step']is None}
msg=read(E/'dream-transfer-20261216/inputs/mapping.json')
sr=json.loads((E/'dream-bridge-20261221/checks/cross-rows.json').read_bytes())
p=E/'dream-bridge-20261221'; assert ht((p/'SHA256SUMS').read_bytes())=='ef6d3f17f1651c55ac807b175703b5823278a1a392018566fd18c9f202ecaccf'
assert ht((p/'checks/cross-rows.json').read_bytes())==next(x.split()[0]for x in (p/'SHA256SUMS').read_text().splitlines()if x.endswith('/checks/cross-rows.json'))
resolved=[int(i) for i in msg if int(i)in tai and msg[i]['panel']=='old']
assert len(resolved)==2 and all(sr[i]['D1']['H'] in str(msg[str(i)]) and sr[i]['D1']['R'] not in str(msg[str(i)]) for i in resolved)
assert not list((E/'dream-transfer-20261216/raw').glob('Mf1*'))
result=dict(checked_steps=arch_states,archives=len(idx),matched=sorted(match),orders_earlier=len(f)+len(d),arms=3,passed=True,
     subgroup_sets=sum(len(z)for z in sets['marginal'].values())+2*len(sets['paired']),hypotheses_per_step=16,
     dropped_transfer_H_only=resolved,script=ht(Path(__file__).read_bytes()),gpu=False)
assert not torch.cuda.is_initialized()
fpath=C/'independent-prior.json';b=(json.dumps(result,sort_keys=True,indent=1)+'\n').encode()
if not fpath.exists():fpath.write_bytes(b)
assert fpath.read_bytes()==b
print(result)
