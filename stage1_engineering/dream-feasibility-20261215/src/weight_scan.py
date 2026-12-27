"""Read four frozen Llama chains in lockstep. Only numeric summaries leave RAM."""
import hashlib,json,math,os,sys,time,datetime,struct,itertools,contextlib
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
import torch
assert os.environ.get('CUDA_VISIBLE_DEVICES')=='' and sys.byteorder=='little'
torch.set_num_threads(2); torch.set_num_interop_threads(1);torch.set_grad_enabled(False)
R=Path(__file__).resolve().parents[1]
B=R.parent/'judge-stage1-20261119/rebuild';D=B/'run'
def get(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,t):
 u=p.with_suffix('.tmp');u.write_text(json.dumps(t,sort_keys=True,allow_nan=False,indent=1)+'\n');u.replace(p)
def clock():return datetime.datetime.now(datetime.timezone.utc).isoformat()
arms=['M0','Mf0','M1','Mf1'];names=['F0','H','F1']
paths=[D/'models'/a for a in arms]
sources=[get(p/'.done.json') for p in paths]
rid=(B/'run-id.txt').read_text().strip()
assert rid=='tsr-stage1-a800-rebuild-20261119T095410Z' and all(z['run_id']==rid for z in sources)
meta=dict(id=rid,code=sha(Path(__file__)),start=clock(),steps={a:t['global_step'] for a,t in zip(arms,sources)},runtime=torch.__version__,shards={},cpu_threads=torch.get_num_threads(),config={},summary_only=True)
for a,src,p in zip(arms,sources,paths):
 cfg=p/'config.json';file=D/'configs'/(a+'.yaml')
 assert sha(cfg)==src['files']['config.json']
 c=get(cfg);assert c['torch_dtype']=='bfloat16' and c['num_hidden_layers']==32
 if a!='M0':
  path=paths[2 if a=='Mf1' else 0]
  assert 'model_name_or_path: '+str(path)+'\n' in file.read_text() and c['_name_or_path']==str(path)
 meta['config'][a]={'parent':c['_name_or_path'],'config_sha':sha(cfg),'yaml':sha(file),'receipt':sha(p/'.done.json')}
def dot(l,r):return torch.dot(l,r).item()
def nz(v):return int(torch.count_nonzero(v))
def zero(x):return x==0
def calc(v):
 m0,t0,m1,t1=v
 f0=t0-m0;h=m1-m0;f=t1-m1
 d={'F0':f0,'H':h,'F1':f}
 result=dict(n=f.numel())
 for s,q in d.items():result[s+'_ss']=dot(q,q);result[s+'_nnz']=nz(q)
 for i,j in itertools.combinations(names,2):
  x,y=d[i],d[j];name=i+'_'+j
  z=x*y
  result[name+'_dot']=dot(x,y);result[name+'_same']=nz(z>0);result[name+'_both']=nz(z)
 # Accumulation in fp64 from exact BF16 values, forecast in fp32 then restored to BF16 by round-to-nearest-even
 base=m1.float();diff=f.float()
 for alpha in (1.15,1.3,1.5,2.,2.5,3.):
  q=(base+alpha*diff).bfloat16().double()-m1
  name='x'+str(alpha)
  result[name+'_ss']=dot(q,q);result[name+'_dot']=dot(f,q);result[name+'_move']=nz(q-f)
 q=(t1.float()+.3*h.float()).bfloat16().double()-t1
 result['hist03_ss']=dot(q,q);result['hist03_dot']=dot(q,h);result['hist03_move']=nz(q)
 assert all(math.isfinite(x) for x in result.values())
 return result
def fetch(arg):
 f,h,n=arg; buf=bytearray(n);assert f.readinto(buf)==n;h.update(buf)
 return torch.frombuffer(buf,dtype=torch.bfloat16).double()
def head(f,h):
 a=f.read(8);b=f.read(struct.unpack('<Q',a)[0]); h.update(a+b)
 x=json.loads(b);x.pop('__metadata__',None)
 return sorted(x.items(),key=lambda a:a[1]['data_offsets'][0])
def summarize(v):
 def div(x,y):return x/y if y else None
 r={'n':v['n'],'directions':{},'cosine':{},'bf16':{}}
 for n in names:
  r['directions'][n]=dict(nnz=v[n+'_nnz'],norm=math.sqrt(v[n+'_ss']),fraction=div(v[n+'_nnz'],v['n']))
 for i,j in itertools.combinations(names,2):
  n=i+'_'+j;c=div(v[n+'_dot'],math.sqrt(v[i+'_ss']*v[j+'_ss']));b=v[n+'_both']
  r['cosine'][n]=dict(cos=c,scale=div(v[n+'_dot'],v[i+'_ss']),explained_best_scalar=c*c if c!=None else None,overlap=b,overlap_target_frac=div(b,v[j+'_nnz']),same_sign_overlap=div(v[n+'_same'],b))
 for k in ['x1.15','x1.3','x1.5','x2.0','x2.5','x3.0','hist03']:
  t='H' if k=='hist03' else 'F1'
  r['bf16'][k]=dict(changes=v[k+'_move'],changes_of_original_step=div(v[k+'_move'],v[t+'_nnz']),norm_ratio=div(math.sqrt(v[k+'_ss']),math.sqrt(v[t+'_ss'])),projection_ratio=div(v[k+'_dot'],v[t+'_ss']),cos=div(v[k+'_dot'],math.sqrt(v[t+'_ss']*v[k+'_ss'])))
 return r
def main():
 start=time.monotonic()
 stats={};blocks={};total=Counter()
 with ThreadPoolExecutor(max_workers=4) as pool:
  for part in range(1,5):
   fbase=f'model-{part:05}-of-00004.safetensors'
   with contextlib.ExitStack() as ctx:
    fs=[ctx.enter_context((d/fbase).open('rb')) for d in paths]
    digs=[hashlib.sha256() for _ in arms]
    heads=[head(*pair) for pair in zip(fs,digs)]
    assert all(h==heads[0] for h in heads)
    offset=0
    for name,v in heads[0]:
     a,b=v['data_offsets'];assert a==offset and v['dtype']=='BF16' and b-a==2*math.prod(v['shape'])
     assert name not in stats
     acc=Counter()
     while offset<b:
      n=min(b-offset,2*(1<<21))
      tensors=list(pool.map(fetch,[(f,h,n) for f,h in zip(fs,digs)]))
      acc.update(calc(tensors));offset+=n
     total.update(acc);stats[name]=dict(acc)
     layer=name.split('.')[2] if name.startswith('model.layers.') else name
     blocks.setdefault(layer,Counter()).update(acc)
     if len(stats)%5==0 or name.endswith('embed_tokens.weight'):
      put(R/'checks/progress.json',dict(time=clock(),part=part,tensors=len(stats),n=total['n'],seconds=time.monotonic()-start))
    for f,h,m,s in zip(fs,digs,arms,sources):
     assert not f.read(1) and h.hexdigest()==s['files'][fbase],(m,fbase)
     meta['shards'][m+'/'+fbase]=h.hexdigest()
    print(part,len(stats),total['n'],round(time.monotonic()-start,2),flush=True)
 assert len(stats)==291 and len(blocks)==35 and len(meta['shards'])==16
 meta.update(seconds=time.monotonic()-start,end=clock())
 put(R/'checks/tensors.json',stats)
 put(R/'geometry.json',dict(meta=meta,total=summarize(total),layers={k:summarize(v) for k,v in blocks.items()},reread_hash=sha(R/'checks/tensors.json')))
if __name__=='__main__':main()
