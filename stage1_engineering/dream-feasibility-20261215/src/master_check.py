"""Fixed, paired precision control internal to the public reconstruction. No torch.load, pickle execution, optimizer write, or inference."""
import hashlib,json,zipfile,struct,pickletools,contextlib,math,statistics
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1]
D=R.parent/'judge-stage1-20261119/rebuild/run/models'
arms=['M0','Mf0','M1','Mf1']
modes=['export','master']
def get(p):return json.loads(p.read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def b16(a):
 u=np.asarray(a,dtype='<f4').view('<u4')
 return ((u+np.uint32(32767)+((u>>16)&1))&np.uint32(0xffff0000)).view('<f4')
def at(f,o,n):
 f.seek(o);b=f.read(n);assert len(b)==n
 return b
def zpart(path,ctx):
 f=ctx.enter_context(path.open('rb'))
 with zipfile.ZipFile(f) as z:
  root=z.infolist()[0].filename.split('/')[0]+'/'
  assert z.read(root+'byteorder')==b'little'
  ops=[t for op,t,n in pickletools.genops(z.read(root+'data.pkl')) if op.name in ('BINUNICODE','SHORT_BINUNICODE')]
  assert ops[ops.index('fp32_flat_groups')+1]=='6'
  part=z.getinfo(root+'data/6');assert part.compress_type==0
  header=at(f,part.header_offset,30)
  assert header[:4]==b'PK\x03\x04'
  start=part.header_offset+30+sum(struct.unpack('<HH',header[-4:]))
  return f,start,part.file_size
def safepart(path,ctx):
 f=ctx.enter_context(path.open('rb'))
 n=struct.unpack('<Q',f.read(8))[0];data=json.loads(f.read(n));data.pop('__metadata__',None)
 return f,8+n,data
def add(stats,x):
 keys=['F0','H','F1']
 for i,s in enumerate(keys):
  stats[s]=stats.get(s,0.)+float(x[i]@x[i])
  for j,t in enumerate(keys[:i]):
   k=t+'_'+s;stats[k]=stats.get(k,0.)+float(x[j]@x[i])
def cos(z):return {s:z[s]/math.sqrt(z[a]*z[b]) for s in ('F0_H','F0_F1','H_F1') for a,b in [s.split('_')]}
def main():
 manifests={a:get(D/a/'.done.json')['files'] for a in arms}
 details=[];offset=0;tot={m:{} for m in modes};perlayer={};checksums={a:hashlib.sha256() for a in arms}
 with contextlib.ExitStack() as ctx:
  sf={a:{i:safepart(D/a/f'model-{i:05d}-of-00004.safetensors',ctx) for i in range(1,5)} for a in arms}
  coords={name:(i,head) for i,(_,_,d) in sf['M1'].items() for name,head in d.items()}
  flat={}
  for a in arms[1:]:
   for rank in range(8):
    p,=(D/a).glob(f'checkpoint-*/global_step*/bf16_zero_pp_rank_{rank}_mp_rank_00_optim_states.pt')
    assert str(p.relative_to(D/a)) in manifests[a]
    flat[a,rank]=zpart(p,ctx)
  order=['model.embed_tokens.weight']+[f'model.layers.{i}.{s}_proj.weight' for i in range(32) for s in ['self_attn.q','self_attn.k','self_attn.v','self_attn.o','mlp.gate','mlp.up','mlp.down']]+['lm_head.weight']
  assert set(order)=={k for k,(_,v) in coords.items() if len(v['shape'])==2}
  n=0
  for name in order:
   i,head=coords[name];L=math.prod(head['shape'])
   assert L%1024==0
   if 'layers.' not in name:
    offset+=L//8;continue
   layer=name.split('.')[2];acc=perlayer.setdefault(layer,{m:{} for m in modes})
   count=L//1024
   block=int(sha(('20261215|'+name).encode()),16)%1024
   rank,local=divmod(block,128);e=start=block*count
   bf=[];ma=[]
   for a in arms:
    f,h,z=sf[a][i];assert z[name]==head
    raw=at(f,h+head['data_offsets'][0]+2*start,2*count);checksums[a].update(raw)
    vec=(np.frombuffer(raw,dtype='<u2').astype('<u4')<<16).view('<f4')
    bf.append(vec.astype('d'))
    if a!='M0':
     fp,base,t=flat[a,rank]
     raw=at(fp,base+4*(offset+local*count),4*count);checksums[a].update(raw)
     master=np.frombuffer(raw,dtype='<f4')
     assert np.array_equal(b16(master),vec),(a,name,rank,np.count_nonzero(b16(master)!=vec))
     ma.append(master.astype('d'))
   for mode,(temp0,full1,temp1) in zip(modes,(bf[1:],ma)):
    x=[temp0-bf[0],full1-bf[0],temp1-bf[2]]
    add(tot[mode],x);add(acc[mode],x)
   details.append(dict(key=name,block=block,n=count,rank=rank))
   offset+=L//8;n+=count
  assert all(size==offset*4 for f,start,size in flat.values())
 cosines={k:{m:cos(z[m]) for m in modes} for k,z in perlayer.items()}
 doc=dict(hypothesis='Post-hoc precision control only. Parent is the bf16 checkpoint loaded by each DPO job. Compare three actual final fp32 master slices against those parents. No interpretation as quality.',selection='one SHA256(20261215|name) mod 1024 contiguous block of each of 224 attention and MLP matrices; excludes embed, head and norms. Member ranges only; no whole-optimizer hash assertion.',n=n,matrices=len(details),exact_roundtrip_checks=3*n,hashes={a:h.hexdigest() for a,h in checksums.items()},total={m:cos(tot[m]) for m in modes},by_layer=cosines,raw_sums=tot,coordinates=details,code_sha=sha(Path(__file__).read_bytes()))
 print(n,doc['total'])
 p=R/'checks/master.json'
 if p.exists():assert get(p)==doc
 else:p.write_text(json.dumps(doc,sort_keys=True,indent=1)+'\n')
if __name__=='__main__':main()

