"""Post-hoc union across the audited eligible pool. Double approval only, no new judgment."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
r=read(R/'rows.json');T=E/'future-tie-audit-20261215';O=T/'options';L=E/'future-below-max-20261215'
p=read(T/'rows.json');q=read(O/'rows.json');u=read(L/'rows.json')
accepted=set(r)-set(read(R/'checks/restricted.json'))
mat={};focus={};rolled=collections.Counter();cases={};cells=collections.Counter()
for i in sorted(accepted,key=int):
 tag=r[i]['previous'];old={a:int(p[i]['D2' if a=='B' else 'D1']=='YY') for a in 'BC'}
 assert tag==''.join('Y' if old[a] else 'N' for a in 'CB')
 alt=any(m=='YY' for m in q.get(i,{}).get('marks',{}).values())
 below=any(m=='YY' for m in u.get(i,{}).get('marks',{}).values())
 known=any(old.values()) or alt or below
 group='selected' if any(old.values()) else 'alt_max' if alt else 'alt_lower' if below else 'all_failed' if r[i]['hard'] else 'unclear'
 new={a:int(r[i][a]['qualified']) for a in 'ABC'}
 if sum(old.values())==1:
  g='B' if old['B'] else 'C';b='C' if g=='B' else 'B'
  cells['good_bad='+str(new[g])+str(new[b])]+=1
  rolled.update(dict(different=1,good=new[g],bad=new[b],direct=new['A']))
 if new['C'] and not new['A']:rolled.update(dict(added_C=1,added_C_already_selected=int(any(old.values())),added_C_had_M1=old['C'],added_C_other=int(alt or below)))
 if not any(old.values()) and any(new.values()):focus[i]=dict(via=''.join(a for a in new if new[a]),alternative=group)
 rolled.update(dict(previous=int(known),all_new=int(any(new.values())),had_both=int(known and any(new.values())),untouched=int(known and not any(new.values())),genuinely_added=int(not known and any(new.values()))))
 cases[i]=dict(group=group,known=known,passed=new)
 z=mat.setdefault(group,collections.Counter());z.update(dict(n=1,any_new=int(any(new.values())),**new))
for i in accepted:
 if cases[i]['group']=='selected':assert p[i]['pair']!='NN'
 elif cases[i]['group']=='alt_max':assert q[i]['group'] in ['one','multiple']
 elif cases[i]['group']=='alt_lower':assert u[i]['status']=='recovered'
 elif cases[i]['group']=='unclear':assert q[i]['group']=='uncertain' or u[i]['status']=='undecided'
 else:assert q[i]['group']=='all_N' and u[i]['status'] in ['no_other','all_failed']
example={a:len(next(x['text'] for x in read(receipt('base'))['rows'] if x['id']=='489' and x['slot']==a).split()) for a in 'ABC'}
assert '489' in accepted and '90 words' in read(R/'private/frame.json')['489']['q']
z=dict(label='exploratory, pool of examined eligible answers only',by_history=mat,totals=rolled,same_question_good_bad=cells,rescues_over_selected_failures=focus,word_counts_489=example,per_id=cases,pins={str(f.relative_to(P)):hfile(f) for f in [T/'rows.json',O/'rows.json',L/'rows.json',R/'rows.json',Path(__file__)]})
write(R/'checks/coverage.json',z);print({k:v for k,v in z.items() if k not in ['per_id','pins']})
