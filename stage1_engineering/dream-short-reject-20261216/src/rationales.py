"""Look up the existing self-judge explanations on the 9+9 discordant standalone pairs only."""
import sys,hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parents[1]
B=R.parent/'judge-stage1-20261119/rebuild';D=R.parent/'dream-pair-shift-20261216'
def get(p):return json.loads(p.read_bytes())
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def select():
 tags={r['j']:r for r in get(R/'checks/opportunities.json') if r['group']in ['R_only','H_only']}
 rows=get(R/'checks/used.json')['primary']
 wanted={r['id']:r for r in rows if r['j']in tags}
 assert len(wanted)==18 and len(tags)==18
 m=get(D/'inputs/mapping.json')
 found={}
 for source,role in [('Mi','chosen'),('M0','rejected')]:
  p=B/'run/data/iter1'/('1_'+role+'_judgement.json')
  # Prior manifest validation is recorded in dream-length. Match just the 36 identified records.
  data=get(p)
  for i,r in wanted.items():
   f=m[i];row=data[int(i)]
   assert digest(row['prompt'])==f['q']
   for k in 'HR':
    if ('Mi'if k=='H'else r['s'])!=source:continue
    pick=[t for t,y in enumerate(row['responses']) if digest(y)==f[k]]
    assert len(pick)>0
    comments=[row['judgments'][j] for j in pick]
    assert len({json.dumps(x) for x in comments})==1 and len(comments[0])==1
    note=comments[0][0]
    key=digest('why:'+str(r['j'])+k)
    found[key]=dict(j=r['j'],source=source,side=k,slots=pick,group=tags[r['j']]['group'],score=5 if k=='H'else 5-r['gap'],note_hash=digest(note),characters=len(note),note=note)
  del data
 assert len(found)==36
 return [v for _,v in sorted(found.items())]
if __name__=='__main__':
 a=select()
 for j,x in enumerate(a):
  txt=x.pop('note')
  # Keep the original analysis notes private. Only the ID, score and hash leave this routine.
 p=R/'checks/old-reasons-index.json'
 if p.exists():assert get(p)==a
 else:p.write_text(json.dumps(a,sort_keys=True,indent=1)+'\n')
 print("indexed",len(a),"comments, no original prose")
