"""Graph of the causal prefixes for the last *scored* symbol. No detokenization."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from archives import *
import numpy as np,pyarrow as pa,yaml
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
Z=128001;NL=198
def graph(records):
 rev=[(a,b)for a,b,p in records]
 edge=set(rev)
 sources,targets=map(set,zip(*edge));keys=sorted(sources|targets)
 ix={k:i for i,k in enumerate(keys)}
 n=len(keys)
 g=coo_matrix((np.ones(len(edge),dtype=np.int32),([ix[a]for a,b in edge],[ix[b]for a,b in edge])),shape=(n,n)).tocsr()
 k,comp=connected_components(g,directed=True,connection='strong')
 sizes=collections.Counter(comp)
 cyclic={(a,b)for a,b in edge if comp[ix[a]]==comp[ix[b]]}
 statements=collections.Counter(p for a,b,p in records)
 rec=dict(pairs=len(rev),arcs=len(edge),chosen_states=len(sources),rejected_states=len(targets),distinct_states=n,shared_roles=len(sources&targets),repeated_edges=len(rev)-len(edge),
      distinct_prompts=len(statements),prompts_repeated=sum(k>1 for k in statements.values()),largest_prompt_multiplicity=max(statements.values()),
      self_loops=sum(a==b for a,b in edge),cycle_components=sum(n>1 for n in sizes.values()),largest_component=max(sizes.values()),
      arcs_on_cycles=len(cyclic),rows_on_cycles=sum((a,b)in cyclic for a,b in rev),uniform_limit_possible=not cyclic)
 if not cyclic:
  # d(history) is the maximum number of arcs along a path from a source.
  seen=collections.Counter();pool=collections.deque(sources-targets);levels=collections.defaultdict(int)
  left=np.asarray(g.sum(axis=0),dtype=np.int64).flatten().tolist()
  while pool:
   v=pool.popleft();q=ix[v]
   assert left[q]==0 and v not in seen
   seen[v]=1
   for idx in g.indices[g.indptr[q]:g.indptr[q+1]]:
    w=keys[idx]
    levels[w]=max(levels[w],levels[v]+1)
    left[idx]-=1
    if not left[idx]:pool.append(w)
  assert len(seen)==len(keys) and sum(left)==0
  gaps=[levels[b]-levels[a]for a,b in rev]
  assert min(gaps)>=1
  rec.update(longest_path=max(levels.values()),edge_gaps=collections.Counter(gaps),
    changed_states=sum(i>0 for i in levels.values()),depths=collections.Counter(levels.values()))
  for t in [0,1,2,4,6]:
   sign=[k*t*math.log(2)for k in gaps];ls=[math.log1p(math.exp(-m))for m in sign]
   revls=[m+l for m,l in zip(sign,ls)]
   assert max(ls)<=math.log1p(2**(-t))+1.e-13
   rec.setdefault('examples',{})[t]=dict(margin_lower=t*math.log(2),mean_loss=math.fsum(ls)/len(ls),loss_upper=math.log1p(2**-t),increase_if_opposed=math.fsum(revls)/len(ls)-math.log(2),equal_offset=math.log(2))
 return rec
def main():
 table,order=intake()
 all0={};act={};lasts=collections.Counter();firsts=collections.Counter()
 prompts=set();states=set();contexts=set()
 for arm in ['Mf0','M1','Mf1']:
  cfg=yaml.safe_load((F/'configs'/(arm+'.yaml')).read_text())
  assert cfg['beta']==.1 and cfg['max_length']==2048 and cfg['dataloader_drop_last']
  hist=order[arm];keep={i['processed']for i in hist if i['step']is not None}
  assert len(keep)==len(hist)//32*32
  path=P/table['archives'][arm]
  opts=pa.ipc.IpcReadOptions(included_fields=[3,4,5])
  with pa.ipc.open_stream(str(path),options=opts)as reader:
   assert reader.schema.names==['prompt_input_ids','chosen_input_ids','rejected_input_ids']
   d=reader.read_all()
  x=[];y=[]
  assert d.num_rows==len(hist)
  for j in range(d.num_rows):
   seq=[np.asarray(c[j].as_py(),dtype='<i4')for c in d.columns]
   p=seq[0].tobytes();prompts.add(p)
   pair=[]
   for ans in seq[1:]:
    assert len(seq[0])+len(ans)<=2048
    assert ans[:5].tolist()==[27,91,78191,91,397]and ans[-3:].tolist()==[Z,NL,Z]
    assert not np.any(ans[:-3]==Z)
    pre=p+ans[:5].tobytes()
    assert not pre.endswith(np.asarray([Z],dtype='<i4').tobytes())
    assert not pre.endswith(np.asarray([Z,NL],dtype='<i4').tobytes())
    # No completed target prefix between prompt+1 and final site can end in (Z,NL).
    assert ans[0]!=NL and len(ans)>7
    state=p+ans[:-1].tobytes()
    states.add(state);pair.append(state)
    firsts[arm]+=1
    lasts[arm]+=int(ans[-1]==Z)
   s=pair[0],pair[1],p
   x.append(s)
   if j in keep:y.append(s)
  all0[arm]=x;act[arm]=y
 assert sum(lasts.values())==sum(firsts.values())==25630 and sum(map(len,act.values()))==12736
 both=dict(all=all0,active=act)
 ans={}
 for k,d in both.items():
  ans[k]={arm:graph(p)for arm,p in d.items()}
  ans[k]['combined']=graph(sum(d.values(),[]))
 boundary=dict(checked_start=len(prompts),states=len(states),collide_with_prompt=len(prompts&states),
     earliest_next_target_if_prompt_only=27,second_EOS=Z,takes_from=Z,adds_to=NL,assistant_tokens_checked=sum(firsts.values()),
     nonfinal_scored_positions_changed=0,pre_stop_path_affected=0)
 assert not prompts&states
 out=dict(inputs=put('checks/input.json',pins),groups=ans,integrity=boundary,source=sumfile(Path(__file__)),utility=sumfile(R/'src/archives.py'))
 print(put('checks/graphs.json',out))
 for k,g in ans.items():
  print(k,[(n,o['pairs'],o['arcs'],o['shared_roles'],o['arcs_on_cycles'],o.get('longest_path'),o.get('changed_states'))for n,o in g.items()])
 print(boundary)
if __name__=='__main__':main()
