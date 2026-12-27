"""Read 128 old BF16 first-position tensors. Compare with both legal one-token values, not just the two probes."""
import sys,pathlib,struct,re,statistics
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
import numpy as np
from tokenizers import Tokenizer
Q=E/'dream-query-20261222'
orig[Q]='ed8aec6fd34c1ffd91f7154177b601eb90d47a89b4b45df5917486cbbd779825'
def run():
 protocol()
 assert read('checks/format-only.json')['allow_B']
 bind(A/'ARCHIVE_BRIDGE.md',sha(A/'ARCHIVE_BRIDGE.md'))
 check_assets()
 t=Tokenizer.from_file(str(M/'tokenizer.json'))
 sysmsg=read('inputs/definition.json')['system']
 seen=old(Q,'inputs/flips.json')
 seq=old(Q,'inputs/sequences.json')
 data=old(X,'inputs/questions.json')
 pair=old(X,'rows.json')
 assert set(data)==set(pair)==set(seen)and len(data)==64
 desc=read('checks/structure.json')['B']
 rows={};sampled=set()
 for name,stim in sorted(data.items()):
  w={}
  i0=int(not desc[name]['relevant_first'])
  for state in ['A','B']:
   q=stim['questions'][state];h=seen[name][state]
   u=h['A']['full']['uid']
   assert u==h['B']['full']['uid'] and u not in sampled;sampled.add(u)
   v=seq[u];n=v['n0']
   assert v['phase']=='control' and len(v['ids'])==n and v['pos']==list(range(n))
   assert t.decode(v['ids'],skip_special_tokens=False)==f'<|begin_of_text|><|system|>\n{sysmsg}<|end_of_text|>\n<|user|>\n{q}<|end_of_text|>\n<|assistant|>\n'
   raw=old(Q,'raw/'+u+'.npz',False);meta=old(Q,'raw/'+u+'.json')
   assert meta['uid']==u and digest(canon(v))==meta['pin'] and sha(raw)==meta['sha256'] and meta['n']==1
   for side in ['A','B']:
    idx=h[side]['full']['index'];value,=v['targets'][idx]
    assert t.decode([value],skip_special_tokens=False)==stim[side]
   with np.load(raw,allow_pickle=False)as f:
    assert f['mid'].shape==(128256,)and f['mid'].dtype==np.uint16
    logits=(f['mid'].astype(np.uint32)<<16).view(np.float32).astype(np.float64)
    assert all(float(f['log'][k,0,0])==logits[target[0]] for k,target in enumerate(v['targets']))
   assert np.isfinite(logits).all()
   best=int(logits.argmax())
   assert best>=0
   answer=t.decode([best],skip_special_tokens=False).strip()
   tied=int(np.count_nonzero(logits==logits[best]))>1
   lines=q.splitlines()[1:];fam=name.split('-')[0]
   if fam=='add':vls=list(map(lambda z:str(sum(map(int,z.split(' + ')))),lines))
   elif fam=='remain':vls=[str(int(y[2])-int(y[-1][:-1]))for y in (l.split()for l in lines)]
   elif fam=='update':vls=[l[-2]for l in lines]
   else:vls=[l.split()[1]for l in lines if int(l.split()[3])>=int(q.split()[2])]
   assert len(vls)==2 and vls[i0 if state=='A'else 1-i0]==stim[state] and len(set(vls))==2
   assert (stim['A']in vls)==(state=='A') and (stim['B']in vls)==(state=='B')
   legal=[]
   for ans in vls:
    token,=t.encode(ans,add_special_tokens=False).ids
    legal.append(token)
   ex=np.exp(logits-logits.max());p=ex/ex.sum()
   cls='tied'if tied else ('correct'if answer in vls else 'wrong_value'if re.fullmatch(r'[0-9]+'if fam in ('add','remain') else r'[A-Za-z]',answer)else 'other')
   picked=vls.index(answer)if cls=='correct'else None
   x=pair[name][state+'0'];m=x['margin']
   assert sum(x['raw'])==x['n']and m==x['n']/(6*131072)
   y=stim['A'];ab=logits[v['targets'][h['A']['full']['index']][0]]-logits[v['targets'][h['B']['full']['index']][0]]
   w[state]=dict(q_sha=digest(q),uid=u,top=best,positions=n,first_type=cls,exact_top=not tied and best in legal,hit=cls=='correct',
      solution_ids=legal,first_index=picked,relevant_index=i0,uses_relevant=picked==i0,uses_other=picked==1-i0,
      hit_listed=cls=='correct'and answer==stim[state],A_top=not tied and answer==y,
      mass_both=float(p[legal].sum()),mass_A_record=float(p[legal[i0]]),p_top=float(p[best]),
      menu_margin=m,menu_right=m>0 if state=='A'else m<0,raw_A_minus_B=float(ab))
  rows[name]=w
 out=summarize(rows)
 assert out['all']['pair_hits']==86 and out['all']['pair_both']==27
 print('frozen old read',save('checks/bridge.json',dict(archive=pins,src=sha(pathlib.Path(__file__)),rows=rows,stats=out)),out['all'])
def summarize(rows):
 def calc(names):
  sub=[rows[n]for n in names];flat=[x for w in sub for x in w.values()]
  def both(check):return sum(all(check(x)for x in w.values())for w in sub)
  return dict(n=len(sub),states=len(flat),first_types=dict(collections.Counter(x['first_type']for x in flat)),
    top_legal=sum(x['hit']for x in flat),exact_top_legal=sum(x['exact_top']for x in flat),
    top_one_listed=sum(x['hit_listed']for x in flat),top_alternative=sum(x['hit']and not x['hit_listed']for x in flat),
    top_relevant=sum(x['uses_relevant']for x in flat),top_first_record=sum(x['first_index']==0 for x in flat),
    both_legal=both(lambda x:x['hit']),both_listed=both(lambda x:x['hit_listed']),both_relevant=both(lambda x:x['uses_relevant']),both_irrelevant=both(lambda x:x['uses_other']),
    pair_hits=sum(x['menu_right']for x in flat),pair_both=both(lambda x:x['menu_right']),
    mass_mean=statistics.mean(x['mass_both']for x in flat),mass_median=statistics.median(x['mass_both']for x in flat))
 out={'all':calc(rows)}
 for g,fams in [('math',['add','remain']),('rule',['update','qualify'])]+[(k,[k])for k in ('add','remain','update','qualify')]:
  out[g]=calc([n for n in rows if n.split('-')[0] in fams])
 return out
if __name__=='__main__':run()
