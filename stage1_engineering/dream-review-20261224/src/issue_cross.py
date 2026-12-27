"""Join only historic labels and peer stance codes. No prompts, drafts or reviewer reasons."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from source import *
from collections import Counter
issues=peer('issues.json')
t=peer('trace-hashes.json')
j={r['root']:r for r in peer('joined.json') if r['arm']=='fresh_h'}
walk=fresh('walk')['visited']
votes=fresh('votes')
assert len(j)==len(walk)==459 and len(t)==181 and len(votes)==2946
visited_set={k for r in j for a in 'hb' for k in walk[r][a]}
assert visited_set<set(votes) and len(visited_set)==2942
votes={k:votes[k]for k in visited_set}
def quality(key):
 if key not in votes:return '?'
 v=''.join(votes[key]);assert len(v)==2 and set(v)<=set('YNU')
 return {'YY':'Y','NN':'N'}.get(v,'U')
data=[]
for grp in issues['trace']:
 i=grp['issue']
 tr=t[i];root=tr['root'];first=tr['first'];accepted=tr['key']
 assert tr['seq']==i and tr['top'] and tr['tag']=='C' and tr['grade']=='Y'
 row=j[root]
 top={x['key']:x for x in row['top']}
 z={r['key']:r for r in grp['items']}
 assert len(z)==len(grp['items'])==len(top) and set(z)==set(top)
 assert row['maximum']==5 and first==row['top'][0]['key']
 seq=[first]+sorted(set(z)-{first},key=lambda k:h('dream-fresh-extra/h/'+root+'/'+k))
 read=[k for k in walk[root]['h'] if k in top]
 assert read==seq[:len(read)] and accepted==read[-1] and walk[root]['h'][-1]==accepted
 assert quality(first)=='N' and quality(accepted)=='Y'
 aside=[]
 for place,k in enumerate(seq):
  x=z[k];g=quality(k);c=x['code']
  role='first' if k==first else 'compared' if k==accepted else 'other'
  assert c in list('+-BN') and role==x['role'] and x['digest']==top[k]['hash']
  assert (g=='?')==(k not in read) and top[k]['grade']==('unread' if g=='?' else g)
  aside.append(dict(order=place,code=c,grade=g,role=role,anon=h('cross-20261224/'+k)))
 assert grp['usable']==(z[first]['code']=='-' and z[accepted]['code']=='+')
 a=aside[:len(read)]
 def decide(allow):
  obj=next((x for x in a[1:] if x['code'] in allow),None)
  return obj['grade'] if obj else 'X'
 data.append(dict(issue=i,clear=grp['usable'],root_sha=h(root),items=aside,
                  stops=dict(affirmative=decide('+'),no_repeat=decide('+N'))))
assert len({r['root_sha']for r in data})==len(data)==13
def summary(rows):
 other=[x for r in rows for x in r['items'] if x['role']=='other']
 counts={c:{g:sum(x['code']==c and x['grade']==g for x in other)for g in 'YNU?'}for c in '+-NB'}
 same=[r['issue'] for r in rows if r['clear'] and any(x['code']=='+' and x['grade']=='N' and x['role']=='other' for x in r['items'])]
 decisions={a:dict(Counter(r['stops'][a]for r in rows))for a in ('affirmative','no_repeat')}
 return dict(n=len(rows),peers=len(other),codes=counts,triples=same,stops=decisions)
ans={k:summary(rows) for k,rows in [('all13',data),('clear',[r for r in data if r['clear']]),('excluded',[r for r in data if not r['clear']]),('clear_without_previews',[r for r in data if r['clear'] and r['issue'] not in (66,160)])]}
assert ans['clear']['n']==6 and ans['clear']['peers']==25 and sum(ans['clear']['codes']['+'].values())==15
digest=store('checks/stance.json',dict(input=seen,scope='descriptive, conditional, censored',rows=data,stats=ans))
print(digest)
for k,v in ans.items():print(k,v)
for r in data:print(r['issue'],r['clear'],' '.join(x['code']+x['grade'] for x in r['items']))
