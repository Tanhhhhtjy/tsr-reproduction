"""Bind the evidence note to published receipts. No models or unsealing."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from source import *
from fractions import Fraction
from math import comb
def pv(lo,hi):
 return min(Fraction(1),Fraction(2*sum(comb(lo+hi,i) for i in range(min(lo,hi)+1)),2**(lo+hi)))
def obj(p):return json.loads((HERE/p).read_bytes())
for n in list(SUM)[2:]:
 old(n,'REPORT.md')
 old(n,'checks/independent.json')
j=peer('mix-bounds.json')['results']
k=j['total'];rows=j['bygroup'];head={g:k[g]for g in ('n','S_H','S_B','S14','cover14','unread')}
assert head==dict(n=459,S_H=178,S_B=190,S14=194,cover14=334,unread=2650)
assert [rows[x]['n']for x in ('both','B_only','H_only','neither')]==[267,23,44,125]
head.update(H_available=rows['both']['n']+rows['H_only']['n'],T_available=rows['both']['n']+rows['B_only']['n'],
 T_only_selected=rows['B_only']['S14'],H_only_lost=rows['H_only']['S_H']-rows['H_only']['S14'])
assert [head[k]for k in ('H_available','T_available','T_only_selected','H_only_lost')]==[311,290,5,10]
a=old('polarity','summary.json')
assert a['route']=='STOP_CONTROL_CONTENT' and a['real_C']==a['all_2735']=='NOT_RUN'
nf=sum(x['format']['P']for x in a['panels'].values())
bad=sum(x['totals']['bad_ok' if p=='A'else 'bad']for p,x in a['panels'].items())
assert nf==288==sum(x['format']['valid']for x in a['panels'].values())and bad==0
b=old('multiplicity','checks/results.json')
m={g:dict(roots=x['overall']['n'],last=x['overall']['last'],multiple=x['overall']['hard']['multiple'],assumption=x['stress']['1.0']['multi_ci'])for g,x in b.items()}
assert [m[x]['roots'] for x in ('H','T')]==[head['H_available']-k['S_H'],head['T_available']-k['S_B']]==[133,100]
assert [(m[x]['last'],m[x]['assumption'])for x in ('H','T')]==[(14,[21,104]),(7,[23,90])]
c=old('fallback','checks/stats.json')
f={}
for name,x in c.items():
 gain=Fraction(x['gain']['expected']);loss=Fraction(x['loss']['expected'])
 assert gain-loss==Fraction(x['blind_net'])
 f[name]=dict(n=x['n'],gain=float(gain),loss=float(loss),change=float(gain-loss),potential=x['gain']['at_least_one'])
assert c['H140']['gain']['at_least_one']==33 and c['H140']['blind_net']=='11/15'
d=old('crossover','summary.json')
l=old('crossover','checks/limits.json')['counts']['math']
assert d['route']=='STOP_RELATIVE_CONTENT' and d['gates']['readable']
dt={name:{a:val[a] for a in ('n','joint','singles','readable','up','up_no_joint','role')}for name,val in d['groups'].items()}
assert [dt[v]['joint'] for v in ('rule','math')]==[29,3]
assert dt['math']['role']['A']+dt['math']['role']['B']==28 and [l['monotone_cap'],l['uniform_cap']]==[16,7]
e=old('coverage','summary.json')['scenario']['coded']
mi=e['MI_C']
levels=old('coverage','checks/depth.json')['coded']['MI_C']
q=old('coverage','checks/chain.json')
assert [x['n'] for x in levels]==[22,35,40,41,44,47]
assert e['MI']['n']==19 and e['C']['n']==len(q['queue'])==28
assert mi['need_favorable']==38 and mi['need_any']==39 and mi['min_depth']==3
near=q['by_rule']['R']['scenarios']['MI_all']['need_from_stopped']
assert near['already']==35 and near['min_add']==3 and q['by_rule']['R']['n']==16
for s in levels:
 z=s['both']['T'];assert abs(float(pv(z['l'],z['w']))-z['p'])<1e-12
 assert z['w']-z['l']==s['n_total']-head['S14']
u=old('coupling','summary.json')
total=u['groups']['all'];cc=total['choice']
assert total['topics']==k['n']and u['units']==2450
assert cc['diff']==[-3341,2015] and cc['any_I']==[-10295,11355]
assert total['supply']['diff']==[-17530,98570] and total['affected_by_no5']==101
assert total['supply']['I']==[round(i*u['units'])for i in k['C']]
assert total['choice5']['I']==[round(i*u['units'])for i in k['select']]
assert u['groups']['B_only']['choice']['diff']==[0,0]
summary6=dict(topics=total['topics'],fixed_max=total['topics']-total['affected_by_no5'],m=2450,
   choice=cc['diff'],choice_arbitrary=cc['any_I'],supply=total['supply']['diff'])
after=obj('checks/stance.json')
ind=obj('checks/independent.json')
assert ind['ok'] and ind['analysis']==h((HERE/'checks/stance.json').read_bytes())
public=[]
for row in after['rows']:
 key=row['root_sha'];i=row['issue'];bind=ind['reconstructed'][str(i)]
 assert key in q['queue'] and len(q['queue'][key])==bind['whole_vote_codes'].index('Y')
 if row['clear']:
  j=bind['whole_vote_codes'].index('Y')
  public.append(dict(issue=i,sequence=[[x['code'],x['grade']] for x in row['items'][:j+1]],start_plus=bind['direction_codes'].index('+'),accepted=j,reason_sequence=q['queue'][key]))
assert [x['issue'] for x in public if x['start_plus']<x['accepted']]==[66,100,160]
assert after['stats']['clear']['stops']['affirmative']=={'N':3,'Y':3}
assert after['stats']['clear_without_previews']['triples']==[100]
assert after['stats']['all13']['codes']['+']==dict(Y=0,N=9,U=2,**{'?':26})
A=old('polarity','resource-ledger.json');B=old('crossover','resource-ledger.json')
assert not any((A['gpu_card_seconds'],B['gpu_seconds'],A['api_usd'],B['api_calls'],A['training_steps'],B['training_steps'],A['new_text_completions'],B['model_output_tokens'],A['new_review_votes'],B['new_review_votes']))
resource=dict(new_first_rows=A['totals']['full_rows']+B['new_rows'],tech=A['totals']['direct_positions']+B['technical_rows'],reused_first_rows=B['historical_rows'],cpu_elapsed_s=A['wall_s']+B['wall_seconds'],cpu_core_s=A['cpu_seconds']+B['cpu_seconds'],gpu_s=0,new_answers=0,external_api=0,training=0,new_votes=0,scope='model workers only; offline archive handling excluded')
assert resource['new_first_rows']==832 and resource['tech']==6
z=dict(old_development=head,absolute=dict(route=a['route'],passed=nf,wrong_stopped=bad),multiplicity=m,conditional_change=f,relative=dict(route=d['route'],outcomes=dt,math_caps=[l['monotone_cap'],l['uniform_cap']]),scope_ceiling=dict(available=mi['n'],min_favorable=mi['need_favorable'],min_every=mi['need_any'],max_by_seek=[s['n']for s in levels],relative_p=[s['both']['T']['p']for s in levels],repeat_only=near['already']),coupling=summary6,stance=after['stats'],six=public,resources=resource,decision='KEEP_PRIOR_STOPS_DESIGN_REVIEW_ONLY',signed_inputs=seen)
print(store('summary.json',z),resource)
