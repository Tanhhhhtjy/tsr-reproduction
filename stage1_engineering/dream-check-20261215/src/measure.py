"""After all seals. Reconstruct same-topic matched estimates and descriptive paths."""
from pathlib import Path
import sys,collections,statistics,re,difflib
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
from screen import marks,failed
from pairs import paired
C=R/'cap'
def keyed(f):return {x['id']+x['slot']:x for x in read(f)['rows']}
def score(t,s):
 return t['finish']=='stop' and bool(t['text'].strip()) and len(t['text'])<=2500 and s=='YY'
def joined():
 veto,tests=marks('audit');vt,ans=marks('review')
 v=read(C/'private/results.json')
 byhash={ref:ans[j] for j,ref in read(R/'private/review-maps.json')['refs'].items()}
 shared={j:byhash[v] for j,v in read(C/'checks/shared.json').items()}
 notes=keyed(receipt('notes'));base=keyed(receipt('answers'));extra=keyed(C/'raw/answers.json')
 prior=read(D/'rows.json');coverage=read(D/'checks/coverage.json')['per_id'];f=read(R/'inputs/frame.json')
 assert set(extra)=={j for j in base if failed(notes[j])} and set(extra)==set(shared)|set(v['marks']) and not set(shared)&set(v['marks'])
 rows={}
 for i in f:
  prev=prior[i]
  assert not prev['withdrawn']
  z=rows[i]=dict(archive_good=prev['previous'][0]=='Y',both_bad=prev['previous']=='NN',prior_pair=prev['previous'],known=coverage[i]['known'],hard=prev['hard'],all14=prev['all14'],direct=prev['A']['qualified'],read_draft=prev['C']['qualified'],first_veto=i in veto)
  if z['first_veto']:continue
  z['main_veto']=i in vt
  z['extra_veto']=i in v['veto'] or i in vt
  for a in 'QH':
   k=i+a;note=notes[k];tag=tests[k];txt=note['text']
   suffix=extra.get(k,base[k]);sec=v['marks'].get(k,shared.get(k,ans[k]))
   assert 'X' not in tag and (('X' not in sec) or z['extra_veto'])
   units=lambda s:re.findall(r"[A-Za-z0-9]+",s.casefold())
   near=difflib.SequenceMatcher(None,units(txt),units(f[i]['draft']),autojunk=False).find_longest_match()
   u=z[a]=dict(check=tag,check_tokens=len(note['token_ids']),fallback=failed(note),draft_overlap_words=near.size,visible_hit=tag=='TT',useful=all(c in 'TV' for c in tag),with_wrong='W' in tag,transmitted_hit=not failed(note) and tag=='TT')
   for name,x,b in [('original',base[k],ans[k]),('supplement',suffix,sec)]:
    u[name]=dict(text_hash=x['output_hash'],votes=b,approved=score(x,b),stop=x['finish']=='stop',over=len(x['text'])>2500,chars=len(x['text']),tokens=len(x['token_ids']),prompt=len(x['prompt_ids']),copy=x['text'].strip()==f[i]['draft'].strip())
  z['same_input']=base[i+'Q']['prompt_ids']==base[i+'H']['prompt_ids']
  z['same_out']=base[i+'Q']['text'].strip()==base[i+'H']['text'].strip()
 write(R/'rows.json',rows)
 return rows
def group(xs,name):
 n=len(xs)
 def compare(fn):
  y=[int(fn(z['H']))-int(fn(z['Q'])) for z in xs]
  return paired(n,y.count(1),y.count(-1))
 def ok(x):return x[name]['approved']
 def hit(x):return x['transmitted_hit'] if name=='original' else x['visible_hit']
 out=dict(n=n,diff=compare(ok),hit_diff=compare(hit),visible_diff=compare(lambda x:x['visible_hit']),A=sum(x['direct'] for x in xs),C=sum(x['read_draft'] for x in xs))
 for a in 'QH':
  ls=[x[a] for x in xs];final=[x[name] for x in ls]
  n_hit=sum(map(hit,ls));succ=sum(map(ok,ls))
  both=sum(ok(x) and hit(x) for x in ls)
  out[a]=dict(qualified=succ,hits=n_hit,hit_pass=both,hit_failed=n_hit-both,nohit_pass=succ-both,all_visible_hits=sum(x['visible_hit'] for x in ls),discarded_main=sum(x['fallback'] for x in ls),useful_visible=sum(x['useful'] for x in ls),wrong_flag=sum(x['with_wrong'] for x in ls),visible_check_ratings=collections.Counter(x['check'] for x in ls),answer_ratings=collections.Counter(x['votes'] for x in final),over=sum(x['over'] for x in final),capped=sum(not x['stop'] for x in final),exact_copy=sum(x['copy'] for x in final),overlap_at_least_8=sum(x['draft_overlap_words']>=8 for x in ls),total_answer_tokens=sum(x['tokens'] for x in final),total_input_tokens=sum(x['prompt'] for x in final),mean_chars=statistics.mean(x['chars'] for x in final) if n else None)
 out['sensitivity']={}
 for label,fn in dict(left=lambda x:x[name]['votes'][0]=='Y' and not x[name]['over'] and x[name]['stop'],right=lambda x:x[name]['votes'][1]=='Y' and not x[name]['over'] and x[name]['stop'],relax_char_limit=lambda x:x[name]['votes']=='YY' and x[name]['stop'],either_rater=lambda x:'Y' in x[name]['votes'] and x[name]['stop'] and not x[name]['over'],definite_check_hit_any=lambda x:'T' in x['check'] and 'W' not in x['check']).items():
  out['sensitivity'][label]=compare(fn)['net']
 out['union']=sum(any(ok(x[a]) for a in 'QH') for x in xs)
 out['new_to_archive']=sum(any(ok(x[a]) for a in 'QH') and not x['known'] for x in xs)
 out['pass_transitions']=collections.Counter(''.join(a if ok(x[a]) else '-' for a in 'QH') for x in xs)
 return out
def tables(name,rows):
 usable={i:y for i,y in rows.items() if not y['first_veto'] and not y['main_veto' if name=='original' else 'extra_veto']}
 s=list(usable.values());assert s
 d={'all':group(s,name)}
 for label,fn in dict(bad=lambda x:not x['archive_good'],good=lambda x:x['archive_good'],both_bad=lambda x:x['both_bad'],hard=lambda x:x['hard'],all14=lambda x:x['all14'],unconfirmed=lambda x:not x['known'] and not x['hard'],no_long_overlap=lambda x:all(x[a]['draft_overlap_words']<8 for a in 'QH')).items():
  d[label]=group([x for x in s if fn(x)],name)
 out=d['all']['diff'];mechanism=d['bad']['hit_diff']
 strong=out['bootstrap95_pp'][0]>0 and mechanism['bootstrap95_pp'][0]>0 and d['bad']['diff']['net']>0
 return dict(withdrawn=sorted(set(rows)-set(usable)),groups=d,check_net=mechanism['net'],final_net=out['net'],both_signal=strong,history_only_hits=[i for i,x in usable.items() if not x['archive_good'] and x['H']['visible_hit'] and not x['Q']['visible_hit']],new_to_archive=[i for i,x in usable.items() if not x['known'] and any(x[a][name]['approved'] for a in 'QH')])
def main():
 rows=joined();main=tables('original',rows);cap=tables('supplement',rows)
 ledger=[read(d/'resource-ledger.json') for d in (R,C)]
 pack=[read(d/'checks'/(k+'-pack.json')) for d,k in [(R,'audit'),(R,'review'),(C,'review')]]
 costs=dict(gpu_seconds=sum(l['seconds'] for l in ledger),leases=[x for l in ledger for x in l['leases']],training=0,api=0,reviewers=12,ballots=sum(p['reviews_expected'] for p in pack),panels=[p['reviews_expected'] for p in pack],generations=sum(p['tasks'] for p in pack))
 write(R/'checks/combined-ledger.json',costs)
 out=dict(original=main,supplement=cap,original_instrument=dict(matched_inputs=sum(y.get('same_input',False) for y in rows.values()),matched_answers=sum(y.get('same_out',False) for y in rows.values()),joint_identical=sum(y.get('same_input',False) and y['same_out'] for y in rows.values())),protocol=hfile(R/'protocol.json'),protocol_cap=hfile(C/'protocol.json'),rows=hfile(R/'rows.json'),cost=costs,main_interpretation='Limited exposure, no promotion',supplement_interpretation='Exploratory only, decided after observing stopping behavior before any second pass',review_independence='same-family',scope='development only')
 write(R/'summary.json',out);print(out['original_instrument'],costs['gpu_seconds'],costs['ballots'])
 for part,t in [('main',main),('cap',cap)]:
  for k,d in t['groups'].items():print(part,k,d['n'],'hits,allhits,qualified',[tuple(d[a][z] for z in ['hits','all_visible_hits','qualified']) for a in 'QH'],'diff',d['diff']['net'])
if __name__=='__main__':main()
