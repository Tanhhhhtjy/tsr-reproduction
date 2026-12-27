"""Post hoc. Allow any U vote to resolve either way, keeping IDs and existing comparisons fixed."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
C=get('checks/selection.json');data=get('checks/selection-rows.json');U=C['unit']
z=get('checks/recovered.json');archives=get('checks/linked.json')
assert get('checks/choice-audit.json')['verified']
rows={}
for i,q in data.items():
 r=archives[i];v=z[i]
 labels={k:h['single']for k,h in r['d'].items()}
 yes=set(v['Y']);no=set(v['N'])
 first=set(q['w']['fixed']['both_uniform'])
 free=sorted((first|{'R'})-(yes|no))
 vals={}
 for m,x in q['w'].items():
  res={}
  for task in ('support','reverse'):
   a,b=('Y','N') if task=='support'else ('N','Y')
   for policy,base in [('mix_first','H_first'),('mix_uniform','H_first'),('both_uniform','H_first'),('both_first','H_first'),('mix_first',None)]:
    coeff={k:x[policy].get(k,0)-(x[base].get(k,0)if base else 0) for k in first}
    link=lambda k:k+'>R' if task=='support'else 'R>'+k
    simple=[0,0]
    if labels['R']!=a:
     for k,c in coeff.items():
      h=link(k)
      if labels[k]==b:continue
      if h in v['wins'] and labels[k]==a:simple[0]+=c;simple[1]+=c
      elif h in v['wins']or h not in v['measured']:simple[0]+=min(0,c);simple[1]+=max(0,c)
     if labels['R']=='U':simple=[min(0,simple[0]),max(0,simple[1])]
    low=U;high=-U
    for assign in itertools.product('YN',repeat=len(free)):
     c=labels|dict(zip(free,assign));delta=0;dlo=dhi=0
     if c['R']==b:
      for k,p in coeff.items():
       if c[k]!=a:continue
       votes=r['votes'].get(link(k))
       if votes is None:dlo+=min(0,p);dhi+=max(0,p)
       elif None not in votes and min(votes)>0:delta+=p
     low=min(low,delta+dlo);high=max(high,delta+dhi)
    assert [low,high]==simple
    res[task+' '+policy+(' minus '+base if base else '')]=simple
  vals[m]=res
 rows[i]=vals
out={}
for g in ('all','overlap_removed','M0','Mi'):
 keys=[i for i,t in archives.items()if g=='all'or (g=='overlap_removed'and t['keep'])or g==t['origin']]
 out[g]={m:{k:[sum(rows[i][m][k][t]for i in keys)/U for t in (0,1)]for k in v}for m,v in vals.items()}
save('checks/choice-sensitivity.json',dict(verified=True,unit=U,cases=out,rows=rows,selection_sha=sha(R/'checks/selection-rows.json')))
for k,r in out['all'].items():print(k,{a:list(map(lambda x:round(x,4),b))for a,b in r.items()if 'mix_first' in a})

