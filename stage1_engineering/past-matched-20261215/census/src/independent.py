"""Rebuild from D2, seven-slot files and all 24 unmerged blind packets, without lookup of arm mappings."""
from pathlib import Path
from collections import Counter,defaultdict
import json,hashlib,os,sys
os.umask(0o077)
C=Path(__file__).resolve().parents[1];R=C.parent;P=R.parents[1]
fd=P/'tsr-collab-qst137-20261108/ours/x/pipeline_data/iter1'
get=lambda f:json.loads(f.read_bytes())
sha=lambda b:hashlib.sha256(b.encode() if type(b)==str else b).hexdigest()
pin=lambda p:sha(p.read_bytes())
def put(f,x):
 b=json.dumps(x,sort_keys=True,indent=1)+'\n'
 if f.exists():assert f.read_text()==b
 else:f.write_text(b)
def rebuild():
 data=get(P/'tsr-diag-20261109/out/ours_sample.json')
 d2=[json.loads(s) for s in (fd/'D2/train.json').read_text().splitlines() if s.strip()]
 hits={};tab={};exp={};meta=get(C/'checks/inventory.json')
 excluded=set(get(R/'results.json')['risk'])
 raw=[get(fd/('1_'+name+'_judgement.json')) for name in ['rejected','chosen','future']]
 for i in sorted(set(data['S300'])-set(data['S100'])):
  question=d2[i]['prompt'];q=sha(question)
  w=next(v['content'] for v in reversed(d2[i]['chosen']) if v['role']=='assistant')
  assert q not in hits
  hits[q]=(i,sha(w))
  ref=[r[i] for r in raw];assert all(z['prompt']==question for z in ref)
  complete=all(len(z['scores'])==len(z['responses'])==7 for z in ref)
  def read(occ):
   if not complete:return None
   targets=set(ref[n]['scores'][j] for n,j in occ)
   if len(targets)!=1:return None
   v=targets.pop()
   return v if isinstance(v,(float,int)) and 0<=v<=5 else None
  pg=read([(n,j) for n in (1,2) for j,t in enumerate(ref[n]['responses']) if t.strip()==w.strip()])
  groups=defaultdict(list)
  for n in [0,1]:
   for j,text in enumerate(ref[n]['responses']):
    if text.strip() and text.strip()!=w.strip() and abs(len(w)-len(text))<=100:
     groups[text.strip()].append((n,j))
  for norm,oc in groups.items():
   n,j=min(oc);txt=ref[n]['responses'][j]
   neg=read(oc);diff=pg-neg if pg is not None and neg is not None else None
   key=sha(str(i)+'::'+norm)
   if i not in excluded:
    elem=meta[str(i)]['candidates'][key]
    assert elem['occurrences']==[['ab'[idx],slot] for idx,slot in oc]
    assert elem['score']==neg and meta[str(i)]['positive_score']==pg
   tab[i,sha(txt)]=dict(cid=key,sort=(abs(len(w)-len(txt)),n,j),diff=diff,maxlen=max(len(w),len(txt)),source=set(idx for idx,j in oc))
  if i not in excluded:assert len(groups)==len(meta.get(str(i),{}).get('candidates',{}))
 assert len(hits)==200 and len([1 for i,t in tab if i not in excluded])==410
 seen=defaultdict(dict);nums={}
 for root in (R,C):
  first=root==R
  for name,pk in get(root/'protocol.json')['packets'].items():
   f=root/'review'/name
   assert pin(f/'packet.json')==pk['sha256']
   packet=get(f/'packet.json')
   if not first:assert len({z['question'] for z in packet})==len(packet)
   for row in packet:
    i,w=hits[sha(row['question'])]
    a,b=map(sha,[row['left'],row['right']])
    assert (a==w)!=(b==w)
    pos='L' if a==w else 'R'
    key=i,(b if pos=='L' else a)
    assert key in tab and pos not in seen[key]
    if not first:assert i not in excluded
    seen[key][pos]=(name,row['id'],first)
    tab[key]['early']=first
   nums[name]=len(packet)
 assert len(nums)==24 and sum(nums.values())==828 and len(seen)==414
 assert all(set(v)=={'L','R'} and v['L'][2]==v['R'][2] for v in seen.values())
 assert all(key in seen for key in tab if key[0] not in excluded)
 return tab,seen,excluded
def integrate():
 tab,seen,excluded=rebuild()
 base=dict(script=pin(Path(__file__)),hash_match=True,n_seats=24,n_vote_positions=828,n_pairs=414,additional=207)
 put(C/'checks/inputs.json',base)
 if len(sys.argv)>1 and sys.argv[1]=='inputs':
  print(base);return
 res=get(C/'results.json');computed=get(C/'rows.json')
 votes={}
 for root,hfile in [(R,'checks/reviewer-hashes.json'),(C,'checks/hashes.json')]:
  for seat,h in get(root/hfile).items():
   path=root/'review'/seat/'votes.json'
   assert pin(path)==h
   votes[seat]=get(path)
 veto=set();judged={}
 for (i,d),mapping in seen.items():
  y=[]
  for pos,(seat,k,_) in mapping.items():
   answer=votes[seat][k][0]
   if len(answer)==1:y.append(0 if answer=='T' else answer)
   else:y.append(int(answer[1:]) if answer.startswith(pos) else -int(answer[1:]))
  if 'X' in y:veto.add(i)
  if i in excluded:continue
  assert y==[computed[str(i)]['items'][tab[i,d]['cid']][{'L':'left','R':'right'}[p]] for p in mapping]
  if 'X' in y or 'U' in y:code='risk' if 'X' in y else 'uncertain'
  else:code={(1,1):'chosen_slight',(1,2):'chosen_mixed',(2,2):'chosen_clear',(-2,-2):'other_clear',(-2,-1):'other_mixed',(-1,-1):'other_slight',(0,0):'tie'}.get(tuple(sorted(y)),'one_tie' if 0 in y else 'split')
  assert code==computed[str(i)]['items'][tab[i,d]['cid']]['label']
  judged[i,d]=code
 assert veto==set(res['previous_risk'])|set(map(int,res['extra_risk']))
 summary={}
 for code in ('all','cap'):
  sel=defaultdict(list)
  for k,x in tab.items():
   if k[0] not in veto and (code=='all' or x['maxlen']<=2500):
    sel[k[0]].append(k)
  out=res[code];coverage=out['coverage']
  assert len(sel)==coverage['n'] and sum(len(t) for t in sel.values())==coverage['n_answers']
  def n(fn):return sum(any(fn(k) for k in gp) for gp in sel.values())
  succ=lambda k:judged[k]=='chosen_slight'
  assert n(succ)==coverage['any_slight']
  assert n(lambda k:succ(k) and tab[k]['early'])==coverage['any_slight_in_prior']
  assert n(lambda k:judged[k].startswith('chosen'))==coverage['any_win']
  assert n(lambda k:judged[k].startswith('other'))==coverage['any_reverse']
  for nm,fn in [('nearest',lambda q:True),('positive_gap',lambda q:(q['diff'] or 0)>0),('one_point',lambda q:q['diff']==1),('older_only',lambda q:0 in q['source']),('current_only',lambda q:1 in q['source']),('first_review',lambda q:q['early'])]:
   labels=[]
   for gp in sel.values():
    yes=[t for t in gp if fn(tab[t])]
    if yes:labels.append(judged[min(yes,key=lambda k:tab[k]['sort'])])
   test=out['rules'][nm]
   assert Counter(labels)==test['labels'] and len(labels)==test['n']
   assert sum(x.startswith('chosen') for x in labels)==test['positive']
   assert sum(x.startswith('other') for x in labels)==test['reversed']
  summary[code]=dict(questions=len(sel),opportunity=n(succ))
 report={**base,'independent':True,'derivation':'direct raw D2 and pool, exact packet hashes, flip according to chosen text, rerun on all submitted votes without private maps', 'verified':summary, 'withheld':len(veto),'source':pin(C/'results.json')}
 put(C/'checks/recomputed.json',report);print(report)
if __name__=='__main__':integrate()

