from pathlib import Path
import sys,os,json,datetime
sys.path.insert(0,str(Path(__file__).resolve().parent));from select_pool import R,P,E,prev,archive,get,store,sha,pin,norm
def check():
 doc=get(R/'protocol.json')
 assert pin(R/'protocol.json')==get(R/'freeze.json')['protocol']=='20301b646288ebe87ca9645a113026d228e80457dbc0d874bc538da6226cd9c8'
 assert doc['science']==pin(P/'analysis/past-matched-20261215/DECISION.md')
 for n,h in doc['bindings'].items():assert pin(R/n)==h
 m=get(R/'private/mapping.json')
 d=archive/'ours/x/pipeline_data/iter1'
 d2=[json.loads(line) for line in (d/'D2/train.json').read_text().splitlines() if line.strip()]
 pools=[get(d/f'1_{name}_judgement.json') for name in ['rejected','chosen']]
 meta=get(R/'checks/ours.json')
 s=get(P/'tsr-diag-20261109/out/ours_sample.json')
 indices=set(s['S300'])-set(s['S100'])
 assert len(indices)==200 and len({norm(d2[i]['prompt']) for i in s['S300']})==300
 evidence={}
 for i in indices:
  entry=d2[i];chosen=[r['content'] for r in entry['chosen'] if r['role']=='assistant'][-1]
  q=entry['prompt'];selected=meta[str(i)]
  opts=[]
  for k,pool in zip('ab',pools):
   winners=[(abs(len(t)-len(chosen)),j,t) for j,t in enumerate(pool[i]['responses']) if t.strip() not in ('',chosen.strip())]
   margin,j,text=min(winners)
   assert (selected[k]['hash'],selected[k]['gap'],selected[k]['slot'])==(sha(text),margin,j)
   if margin<=100:opts.append((margin,k,text))
  for margin,k,text in opts:
   evidence[str(i),k]=(q,chosen,text)
  assert selected['set']==(''.join(k for _,k,_ in opts) or 'none')
  if opts:assert min(opts)[1]==selected['nearest']
 assert len(evidence)==207
 seen=set();shown={}
 for seat,pk in doc['packets'].items():
  p=R/'review'/seat;packet=get(p/'packet.json')
  assert pk==get(p/'binding.json') and pk['sha256']==pin(p/'packet.json')
  assert pk['n']==len(m[seat])==len(set(r['question'] for r in packet))==len(packet)
  for row in packet:
   uid=row['id'];assert uid not in seen;seen.add(uid)
   assert set(row)=={'id','question','left','right'}
   f=m[seat][uid];key=f['index'],f['source']
   question,x,y=evidence[key];assert row['question']==question
   if f['chosen']=='right':x,y=y,x
   assert (row['left'],row['right'])==(x,y)
   shown.setdefault(key,[]).append((f['series'],f['chosen']))
 assert set(shown)==set(evidence) and len(seen)==414
 assert all(len(r)==2 and {x for x,y in r}=={0,1} and {y for x,y in r}=={'left','right'} for r in shown.values())
 return dict(passed=True,sources=200,questions_shown=147,matching=207,views=414,correct_swaps=207,payload_identity=True,code=pin(Path(__file__)),binding=pin(R/'protocol.json'))
if __name__=='__main__':
 z=check();store(R/'checks/inputs.json',z);print(z)

