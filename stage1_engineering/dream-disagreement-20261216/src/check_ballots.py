"""Independently validate reviewer packets and joined status. Print counts only."""
import sys,os,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from verify_inputs import *
def blinds(g):
 pack=data('checks/'+g+'-pack.json');mt=data('private/'+g+'-map.json')
 assert hs('private/'+g+'-map.json')==pack['map_sha']
 sent=dict(line.split() for line in (R/'logs'/(g+'-returns.txt')).read_text().splitlines() if line.strip())
 assert set(sent)==set(mt)=={seat for members in pack['teams'] for seat in members}
 init=data('private/initial.json')
 if g=='candidate':
  items={(i,k):(v['q'],t) for i,v in init.items() for k,t in v.items() if k!='q'}
 if g=='scratch':
  ex=set(data('checks/scratch-preexcluded.json'))
  items={(x['id'],h(x['text'])):(init[x['id']]['q'],x['text']) for a in ['scratch','scratchF'] for x in data('raw/'+a+'.json')['rows'] if x['id'] not in ex and x['text'].strip()}
 if g=='proof':
  items={(i,k):(v['prompt'],v['answer']) for i,links in data('private/proof-items.json').items() for k,v in links.items()}
 assert len(items)*2==pack['total']
 votes=collections.defaultdict(list);allblind=set();qsets={};withdraw=set()
 for panel in pack['teams']:
  seen=set()
  for name in panel:
   link=mt[name];d=Path('review')/name;r=data(d/'receipt.json')
   assert r['complete'] and r['utc']>=pack['sealed_utc'] and r['votes']==hs(d/'votes.json')==hs(d/'progress.json')==sent[name]
   assert r['packet']==hs(d/'packet.json')==pack['seats'][name]['sha256']
   packet=data(d/'packet.json');marks=data(d/'votes.json')
   assert {x['id'] for x in packet}==set(marks)==set(link)
   assert len(link)==len(packet)==len({x['prompt'] for x in packet})==r['n']
   for row in packet:
    k=row['id'];item=tuple(link[k])
    assert item not in seen and k not in allblind and set(row)=={'id','prompt','answer'}
    assert items[item]==(row['prompt'],row['answer'])
    allblind.add(k);seen.add(item)
    a,b=marks[k]
    assert a in ('YCNUX' if g=='proof' else 'YNUX') and len(a)==1 and 3<=len(b.strip())<=220
    if a=='X':withdraw.add(item[0])
    votes[item].append(a)
  assert seen==set(items)
 assert all(len(x)==2 for x in votes.values())
 if g=='candidate':assert sorted(withdraw)==data('checks/safe.json')['withheld']
 if g=='scratch':assert sorted(withdraw|ex)==data('checks/scratch-safe.json')['withheld']
 return votes,withdraw
def proof(g):
 v,x=blinds(g)
 report=dict(answers=len(v),review_count=2*len(v),withdrawals=len(x),proof=hs('src/check_ballots.py'),pack=hs('checks/'+g+'-pack.json'),bindings=True,one_per_topic=True)
 record('checks/'+g+'-verification.json',report)
 print(report)
if __name__=='__main__':proof(sys.argv[1])

