"""Read only numeric, previously sealed completions. No inference or autograd."""
from pathlib import Path
import os,sys,math,json,hashlib,collections
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
import numpy as np
os.umask(0o077)
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
D=E/'dream-pair-shift-20261216';B=E/'dream-label-cost-20261227'
orig={D:'e40a6bd14c5ac2a4af9aab48a761de586820811b38e2407bff57dced2033f7e2',B:'438446610c1be02ddcef5f0335bf9546d44d85bfaaa714f71e7d9441f56d3a77'}
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads((R/p).read_bytes())
def put(p,d):
 p=R/p
 assert p.resolve().is_relative_to(R)
 buf=(json.dumps(d,sort_keys=True,indent=1,ensure_ascii=False,allow_nan=False)+'\n').encode()
 if p.exists():assert p.read_bytes()==buf,p
 else:
  assert not(R/'SHA256SUMS').exists()
  with p.open('xb')as f:f.write(buf)
 return digest(p)
refs={};idx={};plans='a13249be5dbddebdb88e0ee4215200337ad0aa7bb81503e9cec8ebb70a79d63f'
def bind(p,h):
 assert digest(p)==h,p
 refs[str(p.relative_to(P))]=h
def load(d,k,raw=False):
 if d not in idx:
  t=d/'SHA256SUMS';bind(t,orig[d]);idx[d]={str(Path(v[66:])):v[:64]for v in t.read_text().splitlines()}
 p=d/k;bind(p,idx[d][k]);return p if raw else read(p)
bind(A/'DECISION.md',plans)
def cut(seq):
 assert seq[:5]==[27,91,78191,91,397]
 assert seq[-3:]==[128001,198,128001]and len(seq)>8
 # First EOS in this completion, not in the user's or system message.
 return seq.index(128001)+1
def main():
 tech=load(B,'checks/source-locations.json')
 for p,hash0 in tech['previous'].items():bind(P/p,hash0)
 assert load(D,'protocol.json')['beta']==.1
 rows=load(D,'inputs/layouts.json');link=load(D,'inputs/mapping.json')
 assert len({tuple(t['prefix'])for t in rows.values()})==len(rows)==139
 assert link.keys()==rows.keys() and tech['candidates']==278
 sealed=load(D,'checks/read-seal.json')
 models=['M1','Mf1'];numbers={};counts=collections.Counter()
 for m in models:
  packet=load(D,'raw/'+m+'.json');assert sealed[m]==idx[D]['raw/'+m+'.json']
  for z in packet['rows']:
   sid=z['id']
   f=load(D,'raw/'+m+'/'+sid+'.npz',True)
   assert z['archive']==idx[D][str(f.relative_to(D))]
   with np.load(f,allow_pickle=False)as fd:lp=fd['log'].astype('d')
   assert lp.shape==(z['scored'],4)and (lp[:,2]<=0).all()
   start=0
   for origrow,p in zip(z['answers'],rows[sid]['candidates'],strict=True):
    k=p['answer'];n=len(p['suffix']);table=lp[start:start+n]
    assert (sid,m,k)not in numbers and origrow['answer']==k and n==origrow['n']
    assert abs(math.fsum(table[:,2])-origrow['logp'])<1e-9
    numbers[sid,m,k]=table
    start+=n;counts['target_logp_positions']+=n
   assert start==len(lp)
 out={};prefix=[];drift=[];fork_err=[]
 for i,row in rows.items():
  rec=link[i]
  inp={cand['answer']:cand['suffix']for cand in row['candidates']}
  h,r=rec['H'],rec['R'];seq=[inp[h],inp[r]]
  end=list(map(cut,seq));assert all(k==len(z)-2 for k,z in zip(end,seq))
  d=len(os.path.commonprefix(seq));prefix.append(d)
  assert 5<=d<min(end) and seq[0][d]!=seq[1][d]
  counts['prompt_has_EOS']+=int(128001 in row['prefix'])
  counts['at_least_1024_in_body']+=sum(k-6>=1024 for k in end)
  counts['earliest_different_token_is_end']+=int(128001 in [p[d]for p in seq])
  tails={};fines={}
  for m in models:
   pair=[numbers[i,m,k]for k in [h,r]]
   before,after=pair
   drift.append(float(np.max(abs(before[:d]-after[:d]))))
   fork_err.append(float(np.max(abs(before[d,[1,3]]-after[d,[1,3]]))))
   # prefix-indexed word scores. First different target cancels its normalization term.
   live=1+math.fsum(-math.expm1(lp)for arr,pos in zip(pair,end)for lp in arr[d+1:pos,2])
   extra=math.fsum(-math.expm1(lp)for arr,pos in zip(pair,end)for lp in arr[pos:,2])
   fines[m]=dict(active_units=live,extra_units=extra)
   tails[m]=[[float(x)for x in arr[pos:,2]]for arr,pos in zip(pair,end)]
  # Two possible conditional distributions at each history; all choices agree up to the EOS boundary when early=M1.
  panels={}
  for j,pre in enumerate(models):
   for k,post in enumerate(models):
    scores=[]
    for ans,stop in zip([h,r],end):
     active=numbers[i,pre,ans][:stop,2];postend=numbers[i,post,ans][stop:,2]
     baseline=numbers[i,'M1',ans][:,2]
     changed=np.r_[active,postend]-baseline
     if j==0:assert np.all(changed[:stop]==0)
     if k==0:assert np.all(changed[stop:]==0)
     scores.append(math.fsum(changed))
    panels[['base','tail','live','full'][j*2+k]]=.1*(scores[0]-scores[1])
  endpiece=(tails['Mf1'][0][1]-tails['M1'][0][1])-(tails['Mf1'][1][1]-tails['M1'][1][1])
  panels.update(last=.1*endpiece,nl=panels['tail']-.1*endpiece)
  assert panels['base']==0 and abs(panels['full']-panels['live']-panels['tail'])<1e-10
  out[i]=dict(origin=rec['source'],bounds=end,split=d,m=panels,units=fines,tail_logp=tails,distinct=not rec['early'],complete=not rec['early'] and max(rec['H_length'],rec['R_length'])<=2500 and not rec['prompt_cut']and not rec['answer_cut'])
 counts['differing_same_prefix']=sum(v!=0 for v in drift)
 counts['different_normalizer_at_branch']=sum(v!=0 for v in fork_err)
 assert len(numbers)==556 and counts['target_logp_positions']==142482
 rec=dict(quantities=dict(counts),fork_first=min(prefix),fork_last=max(prefix),common_rows_max_error=max(drift),fork_max_error=max(fork_err),margins=put('inputs/four-policies.json',out),inputs=put('checks/raw-hashes.json',refs),protocol=plans,script=digest(Path(__file__)),model_runs=0)
 put('checks/inputs.json',rec);print(rec)
if __name__=='__main__':main()
