from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from bindings import *
import importlib.metadata as md
import base64,yaml
import pyarrow as pa
def metadata():
 versions={}
 freeze=bind(ARCH/'provenance/pip-freeze.txt').read_text().splitlines()
 for pkg in ['trl','accelerate','torch','transformers']:
  v=md.version(pkg)
  original=[r for r in freeze if r.startswith(pkg+'==')]
  assert len(original)==1 and v.split('+')[0]==original[0].split('==')[-1].split('+')[0]
  versions[pkg]=[v,original[0].split('==')[-1]]
 assert versions['trl']==['0.12.2']*2
 for pkg,p in [('trl',TR),('accelerate',L/'accelerate/data_loader.py')]:
  y=md.distribution(pkg);t=next(f for f in y.files if str(f)==str(p.relative_to(L)))
  assert t.hash.mode=='sha256'and t.hash.value==base64.urlsafe_b64encode(bytes.fromhex(h(bind(p)))).decode().rstrip('=')
  assert y.locate_file(t).resolve()==p
 for x in [ARCH/'source_snapshot/patches/0001-dpo-prepend-bos.patch',T/'src/frozen/third_party/TSR/alignment-handbook/scripts/run_dpo.py',MERGE/'alignment-handbook/src/alignment/dpo_trainer.py']:
  src=bind(x).read_text()
  assert 'tokenize_row' in src and 'concatenated_forward'not in src
 src=TR.read_text()
 for segment in ['first_empty_col = torch.nonzero(empty_cols)[0].item() if empty_cols.any() else attention_mask.size(1) + 1','loss_mask = loss_mask[:, : first_empty_col - 1]','ref_model_output = self.concatenated_forward(self.ref_model, batch)','model_output = self.concatenated_forward(model, batch)','all_logps = per_token_logps.sum(-1)']:
  assert segment in src
 settings={}
 for phase in ['Mf0','M1','Mf1']:
  c={}
  for key,w,expected,accum in [('original',ARCH,4,1),('rebuilt',T/'run',1,4)]:
   cfg=yaml.safe_load(bind(w/'configs'/(phase+'.yaml')).read_text())
   a=w/('training' if key=='original'else 'models')/phase/'trainer_state.json'
   m=read(bind(a))
   assert cfg['per_device_train_batch_size']==m['train_batch_size']==expected and cfg['gradient_accumulation_steps']==accum
   assert expected*8*accum==32 and cfg['dataloader_drop_last']and cfg['seed']==cfg['data_seed']==42
   assert cfg['max_length']==2048 and cfg['max_prompt_length']==512 and cfg['beta']==.1
   assert not cfg.get('precompute_ref_log_probs',False)
   assert m['global_step']==m['max_steps']
   c[key]=dict(micro=expected,accum=accum,total=32,steps=m['global_step'])
  settings[phase]=c
 return versions,settings
def main():
 fp=valid()
 versions,settings=metadata()
 cols=fp['projected_columns']
 assert cols==['prompt_input_ids','chosen_input_ids','rejected_input_ids']
 scope=tables();traces={};measure=monitored()
 for phase,whole in scope.items():
  name=fp['archives'][phase];p=bind(P/name,fp['input_hashes'][name])
  incl=pa.ipc.IpcReadOptions(included_fields=[3,4,5])
  with pa.ipc.open_stream(str(p),options=incl)as rdr:
   data=rdr.read_all()
  assert data.column_names==cols and len(whole)==len(data)
  assert sorted(x['processed']for x in whole)==list(range(len(whole)))
  n=len(data)//32*32
  assert settings[phase]['rebuilt']['steps']==n//32
  vals=[]
  for j,x in enumerate(whole):
   assert x['position']==j
   if j>=n:assert x['step'] is None;continue
   assert x['step']==j//32+1 and x['rank']==j%8
   a=x['processed'];sz=[len(data[k][a])for k in cols]
   assert min(sz)>0 and sz[0]+max(sz[1:])<=2048
   if phase=='Mf1':
    assert sz[1:]==[x['H_tokens'],x['R_tokens']]
    if str(x['i'])in measure:
     assert measure[str(x['i'])]['bounds']==[y-2 for y in sz[1:]]
   else:assert sz==x['lengths']
   for k in cols[1:]:
    seq=data[k][a].values
    assert seq.slice(len(seq)-3).to_pylist()==[128001,198,128001]
    assert seq.slice(0,5).to_pylist()==[27,91,78191,91,397]
    assert seq.to_pylist().index(128001)==len(seq)-3
   vals.append(sz)
  assert len(vals)==fp['subsets'][phase]['steps']['pairs']
  assert sum(h+r for p,h,r in vals)==fp['subsets'][phase]['steps']['scored']
  traces[phase]=vals
 t=out('checks/lengths.json',traces)
 assert disjoint()
 print(out('checks/inputs.json',dict(rows=t,bindings=pins,versions=versions,configs=settings,program=h(Path(__file__)),helper=h(R/'src/bindings.py'))))
 print(settings,versions)
if __name__=='__main__':main()
