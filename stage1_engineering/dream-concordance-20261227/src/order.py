"""All six rankings, with and without an independent threshold. No text or parameters."""
from pathlib import Path
import collections,sys,os,hashlib,itertools,json
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
os.umask(0o077)
R=Path(__file__).resolve().parents[1]
Q=R.parent/'dream-query-20261222';A=R.parent.parent/'analysis'/R.name
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def store(p,x):
 p=R/p
 blob=(json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=1)+'\n').encode()
 if p.exists():assert p.read_bytes()==blob
 else:
  assert not(R/'SHA256SUMS').exists()
  with p.open('xb')as fp:fp.write(blob)
 return sha(p)
edge=('HR','BR','BH');orders=[''.join(v)for v in itertools.permutations('HBR')]
def winner(e,d,level):
 v=d[e];assert len(v)==2 and all(t in (-2,-1,0,1,2,None)for t in v)
 if all((t or 0)>=level for t in v):return e[0]
 if all((t or 0)<=-level for t in v):return e[1]
 return '?'
def calc(z,level):
 code={e:winner(e,z['edges'],level)for e in edge}
 pos=z['accept'];assert set(pos.values())<={'Y','N','U'}
 valid={o:sum(all(t=='U'or ((p<q)==(t=='Y'))for p,c in enumerate(o)for t in [pos[c]])for q in range(4))for o in orders}
 def bad(o,e):
  return code[e]!='?'and o.index(code[e])!=min(o.index(a)for a in e)
 def allranks(mode,skip=None):
  return [o for o in orders if (mode=='other'or valid[o])and(mode=='single'or all(not bad(o,e)for e in edge if skip!=e))]
 tables={}
 for mode in ('other','plus','single'):
  ranks=allranks(mode)
  dropped=[sum(bad(o,e)for e in edge)for o in orders if mode=='other'or valid[o]]
  predictions={}
  for e in edge:
   t=allranks(mode,e)
   opts={min(e,key=o.index)for o in t}
   predictions[e]=next(iter(opts))if len(opts)==1 else ('?'if opts else '!')
  tables[mode]=dict(n=len(ranks),fit=len(ranks)>0,feasible_cut_count=sum(valid[o]for o in ranks)if mode!='other' else None,
                    missing=min(dropped)if mode!='single'else 0,infer=predictions)
 unknown=[e for e in edge if code[e]=='?']
 complete=[]
 for replacement in itertools.product(*unknown):
  assignment=code|dict(zip(unknown,replacement))
  t=[o for o in orders if all(min(e,key=o.index)==a for e,a in assignment.items())]
  complete.append((bool(t),any(valid[o]for o in t)))
 return dict(singles=pos,winners=code,known=3-len(unknown),ways=2**len(unknown),strict_complete=sum(e for e,c in complete),joint_complete=sum(c for e,c in complete),tests=tables)
def aggregate(x):
 sets=collections.defaultdict(dict)
 for typ in ('other','single','plus'):
  def hist(fun):return dict(sorted(collections.Counter(fun(r)for r in x.values()).items()))
  n=sum(y['known'] for y in x.values())
  out=dict(n=len(x),known=n,
   ranks=hist(lambda r:r['tests'][typ]['n']),min_bad=hist(lambda r:r['tests'][typ]['missing']),
   violations=sum(r['tests'][typ]['missing']for r in x.values()),unresolved=sum(not r['tests'][typ]['fit']for r in x.values()),
   n_strict=sum(r['known']==3 for r in x.values()),
   complete_unfit=sum(r['known']==3 and not r['tests'][typ]['fit']for r in x.values()))
  for e in edge:
   grid={a:{b:0 for b in e+'?!'}for a in e+'?'}
   add=0;wrong=0;extra=0
   for r in x.values():
    s=r['tests']['single']['infer'][e]
    z=r['tests'][typ]['infer'][e]
    a=r['winners'][e]
    grid[a][z]+=1
    if s=='?'and z in e and a in e:
     add+=a==z;wrong+=a!=z
     extra+=a==z=='R'
   sets[typ][e]=dict(grid=grid,additional_over_single=dict(true=add,false=wrong,recovered_R=extra))
  cols=collections.Counter()
  for i,r in x.items():
   states=[r['tests'][typ]['infer'][e]for e in ('HR','BR')if r['winners'][e]=='R']
   if not states:continue
   cols['sources']+=1;cols['decisions']+=len(states)
   cols['any_recovered']+=('R'in states);cols['all_recovered']+=all(k=='R'for k in states)
   cols['none_recovered']+=('R'not in states);cols['any_opposing']+=any(k in ['H','B']for k in states)
   cols['other_edge_false_alerts_within_reverse_sources']+=sum(r['winners'][e]==e[0] and r['tests'][typ]['infer'][e]=='R'for e in ('HR','BR'))
  out['reverse_source']=cols
  if typ!='single':
   k='strict_complete'if typ=='other'else 'joint_complete'
   out['conflict_range']=[sum(r[k]==0 for r in x.values()),sum(r[k]<r['ways'] for r in x.values())]
  sets[typ]['all']=out
  sets[typ]['all']['known_per_topic']=hist(lambda r:r['known'])
 return sets
def main():
 file=Q/'checks/anchor-rows.json'
 assert sha(Q/'SHA256SUMS')=='ed8aec6fd34c1ffd91f7154177b601eb90d47a89b4b45df5917486cbbd779825'
 assert (sha(file)+'  ./checks/anchor-rows.json')in (Q/'SHA256SUMS').read_text().splitlines()
 assert sha(A/'DECISION.md')=='22723939919bc8ab84ff9bb8c114ad68f0b3ff3981dda664db11720b6619259f'
 baseline=json.loads(file.read_bytes())
 records={k:v for k,v in baseline.items()if v['edges']['HR']is not None and v['edges']['BR']is not None}
 assert len(records)==139 and len(baseline)==140
 summary={}
 for mode,level in [('dual',1),('strong',2)]:
  individual={i:calc(e,level)for i,e in records.items()}
  summary[mode]=aggregate(individual)
  summary[mode]['rows']=store('checks/'+mode+'.json',individual)
  for t in ['other','plus','single']:
   agg=summary[mode][t]['all'];print(mode,t,agg['known'],agg['n_strict'],agg['ranks'],agg['min_bad'],agg.get('conflict_range'),agg['reverse_source'])
   if mode=='dual':
    for e in edge:print(e, [''.join([z,str(list(m.values()))]) for z,m in summary[mode][t][e]['grid'].items()])
 print(store('summary.json',dict(analysis=summary,inputs=sha(file),code=sha(Path(__file__)),protocol=sha(A/'DECISION.md'),n=139,api=0,gpu=0,new_inference=0)))
if __name__=='__main__':main()
