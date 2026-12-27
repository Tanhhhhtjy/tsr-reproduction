"""Counterexample search using byte-identical archived inputs. No text or IDs leave the script."""
import sys,os,hashlib,json,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'src'))
from replay import A,pins,frozen,write,sha,extract_score,remove_invalid_candidates,select_first_distinct_pair
from lazy import solve,Row,Meta
def analysis(y):
 data=lambda k:json.loads(frozen('data/iter%d/%d_'%(y,y)+k+'_judgement.json'))
 table={'chosen':data('chosen')}
 if y:table['rejected']=data('rejected')
 table['future']=data('future')
 s=json.loads((R/'results.json').read_bytes())['stages'][y]
 witness=R/f'checks/iter{y}.json'
 assert sha(witness.read_bytes())==s['proof']
 numeric=json.loads(witness.read_bytes())
 # Raw strings are immutable. Tuples use Python exact equality, not hash equality alone.
 events=collections.defaultdict(list)
 for typ,bank in table.items():
  for i,d in enumerate(bank):
   for j,word in enumerate(d['responses']):
    score=extract_score(d['judgments'][j])[0]
    events[d['prompt'],word].append((typ,i//625,score))
 eq=[v for v in events.values()if any(k=='future'for k,sh,s in v)and len({(k,sh)for k,sh,s in v})>1]
 diff=sum(len(set(s for k,sh,s in v))>1 for v in eq)
 old=json.loads((R/'checks/workload.json').read_bytes())['per_iteration'][y]['duplicates']['future_different_calls']
 assert old['n']==len(eq)and old['distinct_score']==diff
 archive=collections.Counter();by_event=collections.Counter();flipped=set();slot=set();denom=set();cache=collections.Counter();cf=collections.Counter()
 for i,f in enumerate(table['future']):
  c=table['chosen'][i];p=table.get('rejected',table['chosen'])[i]
  assert c['prompt']==p['prompt']==f['prompt']
  alt=[];cached=[];actual=[];hits=0
  for j,raw in enumerate(f['responses']):
   key=f['prompt'],raw
   seen=[u for k,sh,u in events[key]if k!='future' or sh!=i//625]
   other=[u for k,sh,u in events[key]if k!='future']
   now=extract_score(f['judgments'][j])[0];actual.append(now)
   if seen:archive['with_other_call']+=1
   changed=set(seen)-{now}
   if changed:
    archive['alternative_values_known']+=1
    denom.add(i)
    archive['queried_by_lazy']+=int(j in numeric[i][-1]['lazy'][0])
    for v in changed:alt.append((j,v))
   cached.append(other[0]if other else now)
   if other:
    hits+=1
    cache['hits']+=1
    cache['diff']+=int(other[0]!=now)
  if not hits and not alt:continue
  cs=remove_invalid_candidates(c);rs=remove_invalid_candidates(p)
  cn,pn,fs,mf,origin,rc=numeric[i]
  old={j:u for j,u,*_ in fs}
  assert [old.get(j)for j in range(7)]==actual
  source={'Mi':c,'M0':p,'Mf':f}
  def side(m,k):return tuple(Row(k,j,Meta(sz,t),s)for j,s,sz,t in m)
  def outcome(values):
   fx=dict(responses=[z for z,g in zip(f['responses'],values)if g!=None],scores=[g for g in values if g!=None])
   result=select_first_distinct_pair(cs,rs,fx,max_chosen_characters=2500)
   slots=solve(side(cn,'Mi'),side(pn,'M0'),list(map(lambda x:Meta(*x),mf)),lambda j:values[j]).pair
   assert result['valid']==bool(slots)
   if not slots:return None,None
   names=[[z.source,z.index]for z in slots]
   txt=tuple(source[k]['responses'][j]for k,j in names)
   assert txt==(result['chosen']['text'],result['rejected']['text'])
   return names,txt
  pre,v=outcome(actual)
  assert pre==origin
  def compare(b):
   post,w=outcome(b)
   if w==v:return 'same'if post==pre else 'slot_only'
   if w is None:return 'dropped'
   if v is None:return 'added'
   return 'changed_text'
  for j,vv in alt:
   values=actual[:];values[j]=vv
   kind=compare(values);by_event[kind]+=1
   if kind!='same':slot.add(i)
   if kind not in ('same','slot_only'):
    flipped.add(i)
    cf['changes_from_queried' if j in rc['lazy'][0]else 'changes_from_skipped']+=1
    assert j in rc['lazy'][0]
  if hits:cache['rows_'+compare(cached)]+=1
 return dict(iteration=y,groups_with_future=len(eq),groups_disagree=diff,future_positions=archive,rows_with_choices=len(denom),single_substitutions=by_event,
    slots_can_change=len(slot),file_rows_can_change=len(flipped),one_change_origin=cf,incorrect_cross_source_cache=cache)
v=[analysis(i)for i in range(2)]
print(write('checks/duplicate.json',dict(script=sha(Path(__file__).read_bytes()),spec=sha((A/'STABILITY.md').read_bytes()),archive=pins,stages=v)))
print(v)
