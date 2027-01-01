"""No model weights, accelerator or evaluation output accessed."""
from pathlib import Path
import sys,unittest,types,math,random
sys.path.insert(0,str(Path(__file__).resolve().parent))
from pins import *
cpu();guard()
import torch
torch.set_num_threads(1)
import dpo,scoring as sc,recount as alt,rule,gates,intervals
import numpy as np
sys.path.insert(0,str(PP))
import pairprobe as pp
w={}
class Check(unittest.TestCase):
 def test_separation(self):
  lock=read(K/'training-lock.json')
  self.assertEqual(len(lock['visibility']),4)
  self.assertEqual(len(lock['blocked_sentinels']),8)
  self.assertGreaterEqual(lock['landlock_abi'],1)
  self.assertEqual(set(lock['visibility']),set(lock['inputs']))
  for f in [RAW_META,K/'composition.json']:
   with self.assertRaises(PermissionError):f.open()
  self.assertEqual(lock['selection']['witness'],WITNESS)
 def test_tail(self):
  label=lambda q,a:rule.proxy(q,rule.tags(a))
  self.assertFalse(label('Advice','Result.\n\nRemember to check.'))
  self.assertFalse(label('Summarize this','Body\n\nIn summary, OK'))
  self.assertFalse(label('Ordinary query','Text. Always do it.'))
  self.assertFalse(label('Ordinary query','```\n\nRemember to'))
  self.assertEqual(label('Compute the result','3 years.\n\nConfidence: 100%'),{'conf_head'})
  self.assertEqual(label('Compute','Result.\n\nNote: '+'a'*234),{'note_head'})
  self.assertFalse(label('Compute','Result.\n\nNote: '+'a'*235))
 def test_gates(self):
  act=lambda d:gates.verdict(d,complete=True,n_by_seed={i:[459,541,600]for i in [42,43]})
  self.assertEqual(gates.thresholds(),gates.TARGET)
  self.assertTrue(all(act(gates.TARGET)['gates']))
  for k,v in gates.TARGET.items():
   self.assertFalse(all(act({**gates.TARGET,k:v+(1 if k=='over'else -1)})['gates']))
  with self.assertRaises(AssertionError):gates.verdict(gates.TARGET,n_by_seed={},complete=False)
 def test_reuse(self):
  z=read(K/'reuse.json')
  self.assertEqual(sum(r['n']for r in z['checks'].values()),4800)
  self.assertEqual([z['judges'][j]['doubled']for j in ['J-Raw','J-PairCal']],[1185,1229])
 def test_masks_real(self):
  total=0
  for a,n in [(5,338)]:
   z=list(rows(F/f'tokens-{a}.jsonl'));self.assertEqual(len(z),n)
   for i in range(0,n,2):
    x,v,l=dpo.pack(z[i:i+2])
    for j in range(len(x)):
     p=z[i+j//2];ans=p[['positive','negative'][j%2]]
     self.assertEqual(x[j][l[j]].tolist(),ans)
     self.assertEqual(x[j][v[j]&~l[j]].tolist(),p['prompt'])
     self.assertFalse((l[j]&~v[j]).any())
     self.assertEqual(ans.count(128001),1);total+=1
  self.assertEqual(total,676);w['sequences']=total
 def test_dpo(self):
  torch.manual_seed(42)
  z=[dict(prompt=[7,8,3],positive=[6,1,8],negative=[4,8]),dict(prompt=[7,8,6,7],positive=[6,8],negative=[2,1,2,6,8])]
  data=dpo.pack(z,pad=8);x,v,l=data
  class Inner(torch.nn.Module):
   def __init__(self):super().__init__();self.table=torch.nn.Embedding(9,7)
   def forward(self,input_ids,**kw):return types.SimpleNamespace(last_hidden_state=self.table(input_ids))
  m=types.SimpleNamespace(model=Inner(),lm_head=torch.nn.Linear(7,9))
  o=m.lm_head(m.model(x).last_hidden_state);o.retain_grad()
  logp=dpo.from_logits(o,data);t=dpo.from_hidden(m,data)
  manual=torch.stack([sum([o[i,j-1,x[i,j]]-o[i,j-1].logsumexp(0)for j in range(1,x.shape[1])if l[i,j]])for i in range(4)])
  torch.testing.assert_close(logp,manual);torch.testing.assert_close(logp,t)
  with torch.no_grad():reference=dpo.from_hidden(m,data)
  v1,d=dpo.loss(t,reference);dpo.initial_check(v1.mean().item())
  self.assertTrue((d==0).all());w['cpu_fixture_step1']=v1.mean().item()
  g=torch.autograd.grad(dpo.loss(logp,logp.detach())[0].mean(),o)[0]
  self.assertTrue((g[:,:-1][~l[:,1:]]==0).all());self.assertTrue((g[:,-1]==0).all())
  self.assertTrue((g[:,:-1][l[:,1:]].abs().sum(-1)>0).all())
  self.assertLess(dpo.loss(t+torch.tensor([.5,-.5,2.,-2.]),reference)[0].max().item(),math.log(2))
  with self.assertRaises(AssertionError):dpo.initial_check(math.log(2)+.001)
  with self.assertRaises(AssertionError):dpo.pack([{**z[0],'positive':[1,8,2]}],pad=8)
  with self.assertRaises(AssertionError):dpo.pack(z,pad=8,cap=8)
 def test_schedule(self):
  updates=0;init={}
  for a in (5,):
   s=read(F/f'schedule-{a}.json');z=list(rows(F/f'tokens-{a}.jsonl'))
   for seed in [42,43]:
    plan=s[str(seed)];grp=[sum(o,[])for o in plan];self.assertEqual(grp,dpo.groups(len(z),seed))
    self.assertEqual(sorted(sum(grp,[])),list(range(len(z))))
    updates+=len(grp)
    slices=[dpo.pack([z[i]for i in h])for h in plan[0]]
    # Uniform-logit CPU reference on all actual first-batch answer masks, no model call.
    ans=torch.cat([m[2].sum(1).float() for m in slices])*(-math.log(128256))
    val=dpo.loss(ans,ans.clone())[0].mean().item();dpo.initial_check(val);init[f'C{a}s{seed}']=val
    tail=plan[-1];self.assertAlmostEqual(sum(len(u)/len(grp[-1])for u in tail),1)
  self.assertEqual(updates,86);w.update(steps=updates,first_masks_equal_logp_fixture=init)
 def test_inputs(self):
  a=read(K/'lengths.json');self.assertEqual(sum(t['sequences'] for t in a['training'].values()),676)
  for block in a['evaluation']['overlap'].values():
   self.assertEqual(sorted(block['within'].values()),[338,459,541,600,768]);self.assertFalse(any(block['cross'].values()))
  self.assertEqual((len(MATCHES),len(set(MATCHES)),len(MODELS)),(4,4,2))
  self.assertEqual(len(list(rows(F/'eval.jsonl'))),1600)
 def test_judge(self):
  self.assertEqual(file(PP/'pairprobe.py'),'a2d76fd6b45901789618f2a19a03822dee5214f0ddf87fed4d02a07b5567a989')
  q='Give a short example.';a='Two.';b='This is another answer.'
  ab=pp.layout(q,a,b);ba=pp.layout(q,b,a)
  self.assertEqual(ab[2],ba[2]);self.assertEqual(ab[3][0][1:],(0,128));self.assertEqual(ab[3][-1][-1],1056)
  for j in [1,2]:
   u,n,width=ab[3][j];v,m,other=ba[3][3-j]
   self.assertEqual((u,width),ab[3][j][::2]);self.assertEqual(ab[0][u:u+n],ba[0][v:v+m])
   self.assertFalse(any(ab[1][u+n:u+width]))
  t=pp.encode('Judgment.\nScore A: 5\nScore B: 1')+[151645]
  self.assertEqual([t[x]for x in pp.read_marks(t)],[20,16]);self.assertIsNone(pp.read_marks(pp.encode('Score A: 5')))
  self.assertIsNone(pp.read_marks(pp.encode('Score B: 5\nScore A: 1')))
  logits=np.arange(21,dtype='f8');u,_=pp.read_row(logits,20,3)
  self.assertAlmostEqual(sc.expected(logits[-6:]),u);self.assertAlmostEqual(alt.utility(logits[-6:]),u)
  self.assertEqual(pp.gap([5,1],[1,4])[0],sc.pair_gap([5,1],[1,4]))
 def test_lengths(self):
  out=[dict(text=k,stop=s)for k,s in [('', 'EOS'),('  ','EOS'),('a'*2500,'EOS'),('测'*2501,'EOS'),('123','CAP'),('good','EOS')]]
  for i,x in enumerate(out):
   self.assertEqual(sc.compliant(x['text'],x['stop']),i in (2,5))
   for y in out:
    for f,r in [([5,0],[1,4]),([3,4],[1,2]),(None,[1,2])]:
     z=sc.direction(x,y,f,r);alt.same(z,alt.route(x,y,f,r))
     yx=sc.direction(y,x,r,f)
     for k in ['raw','cap','delta','chars']:self.assertEqual(z[k],-yx[k])
  alt.same(sc.volumes(out),alt.volumes(out))
  self.assertEqual(sc.direction(out[2],out[3],[1,5],[5,0])['cap'],1)
  self.assertEqual(sc.direction(out[3],out[4],[1,5],[5,0])['cap'],0)
 def test_stats(self):
  rng=np.random.default_rng(7153);ser=[]
  for seed in [42,43]:
   z=[]
   for k in range(459):
    x=int(rng.integers(-1000,1001));d=float(rng.normal())+x/800
    z.append(dict(raw=int(d>0)*2-1,cap=int(rng.integers(-1,2)),delta=d,chars=x,score_valid=True,identical=False))
   ser.append(z);alt.same(sc.point(z),alt.gls(z))
  for v in [ser[:1],ser]:
   stats=intervals.paired_stats(v);alt.same(stats,intervals.independently_sample(v))
   reduced={k:{a:b for a,b in z.items() if a!='lower95'} for k,z in stats.items()}
   alt.same(reduced,sc.paired_stats(v));alt.same(reduced,alt.independently_sample(v))
   w[f'bootstrap_s{len(v)}']=stats
  for x in [0,8]:
   v=[[dict(t,chars=x) for t in ser[0][:8]]];alt.same(sc.point(v[0]),alt.gls(v[0]))
   alt.same(sc.paired_stats(v,100),alt.independently_sample(v,100))
  z=[dict(ser[0][0],chars=i,delta=.5+.01*i)for i in range(-3,7)]
  self.assertAlmostEqual(sc.point(z)['equal_length_intercept'],.5)
  self.assertAlmostEqual(sc.point([dict(t,delta=t['delta']-.5) for t in z])['residual'],0)
 def test_math(self):
  for s,g,want in [('Thus the answer is 1,000.','#### 1000',True),('#### -2','#### -2',True),('#### 5','#### 4',False),('not enough data','#### 1',False),('#### 1/2','#### 0.5',True)]:
   self.assertEqual(sc.gsm_eval(s,g)['exact'],want)
if __name__=='__main__':
 run=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Check))
 assert run.wasSuccessful() and not torch.cuda.is_initialized()
 dump(K/'cpu.json',dict(tests=run.testsRun,all_pass=True,gpu_initialized=False,notes='synthetic CPU forward/masks only; real first optimizer batch must pass separately for each run',**w))
