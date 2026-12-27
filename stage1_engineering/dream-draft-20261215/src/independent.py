"""Derive votes by text only, rederive every paired estimate by a multinomial expansion."""
import sys,math,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_outputs import R,E,T,L,read,sha,pin,put
def audit(xs):
 n=len(xs);cnt=collections.Counter(xs);p=cnt[1];m=cnt[-1];k=p+m
 if n==0:return None,None
 exact=sum(math.comb(k,r) for r in range(k+1) if abs(2*r-k)>=abs(sum(xs)))/2**k
 mass=collections.Counter()
 for a in range(n+1):
  for b in range(n+1-a):
   mass[a-b]+=math.comb(n,a)*math.comb(n-a,b)*(p**a)*(m**b)*((n-k)**(n-a-b))
 assert sum(mass.values())==n**n
 bounds=[next(z/n*100 for z in sorted(mass) if sum(v for q,v in mass.items() if q<=z)*1000>=n**n*j) for j in (25,975)]
 return exact,bounds
def verify():
 answers=read('raw/base.json')['rows'];fram=read('private/frame.json')
 keys={(fram[r['id']]['q'],r['text']):(r['id'],r['slot']) for r in answers}
 assert len(keys)==177
 received=dict(line.split() for line in (R/'logs/returns.txt').read_text().splitlines())
 marks=collections.defaultdict(str);bind=read('checks/pack.json')['bindings']
 for seats in read('protocol.json')['review']['panels']:
  covered=set()
  for s in seats:
   p=R/'review'/s;v=read(p/'votes.json')
   assert pin(p/'votes.json')==received[s]==read(p/'receipt.json')['votes']
   assert pin(p/'packet.json')==bind[s]['sha256']
   assert len(v)==len(set(r['prompt'] for r in read(p/'packet.json')))==59
   for a in read(p/'packet.json'):
    j=keys[a['prompt'],a['answer']];assert j not in covered
    covered.add(j);marks[j]+=v[a['id']][0]
  assert len(covered)==177
 assert all(len(m)==2 for m in marks.values())
 blocked={i for (i,k),v in marks.items() if 'X' in v}
 rows=read('rows.json');stats=read('summary.json')
 assert pin('rows.json')==stats['rows'] and stats['withdrawn']==sorted(blocked) and len(marks)*2==stats['votes']==354
 assert pin('protocol.json')==stats['protocol'] and stats['raw']==pin('raw/base.json') and stats['cost']==read('resource-ledger.json')
 meta=read(T/'checks/rows.json')
 y={};bygroup=collections.defaultdict(set)
 for r in answers:
  i,k=r['id'],r['slot'];t=r['text'];v=marks[i,k]
  legal=0<len(t)<=2500 and bool(t.strip()) and r['finish']=='stop'
  q=rows[i][k];assert q['votes']==v and q['legal']==legal and q['qualified']==(legal and v=='YY')
  assert q['same_negative']==(sha(t)==meta[i]['negative']) and all(q['same_'+a]==(t.strip()==fram[i][a].strip()) for a in 'BC')
  assert q['tokens']==len(r['token_ids']) and q['chars']==len(t) and q['input_tokens']==len(r['prompt_ids'])
  assert rows[i]['withdrawn']==(i in blocked)
  if i in blocked:continue
  y[i,k]=int(legal and v=='YY')
  tag=fram[i]['previous'];bygroup['all'].add(i);bygroup[tag].add(i)
  if tag in ['YY','NN']:bygroup['same_prior'].add(i)
  if fram[i]['hard']:bygroup['hard19'].add(i)
  if fram[i]['all14']:bygroup['all14'].add(i)
 for tag,b in stats['cohorts'].items():
  ids=bygroup[tag];assert b['n']==len(ids)
  assert b['transitions']==collections.Counter(''.join(a if y[i,a] else '-' for a in 'ABC') for i in ids)
  for a in 'ABC':
   assert b['counts'][a]==sum(y[i,a] for i in ids)
   z=b['arm'][a]
   assert z['ratings']==collections.Counter(marks[i,a] for i in ids)
   assert z['over']==sum(rows[i][a]['chars']>2500 for i in ids)
   assert z['legal']==sum(rows[i][a]['legal'] for i in ids)
  for x in ['BA','CA','CB']:
   d=[y[i,x[0]]-y[i,x[1]] for i in ids];c=b['comparisons'][x];p,ci=audit(d)
   assert (len(d),sum(d),d.count(1),d.count(-1),p)==tuple(c[k] for k in ['n','net','gain','loss','exact_p'])
   assert ci==c['bootstrap95_pp']
   if d:assert math.isclose(c['pp'],100*sum(d)/len(d))
   for j in range(2):
    calc=sum(int(marks[i,x[0]][j]=='Y' and rows[i][x[0]]['legal'])-int(marks[i,x[1]][j]=='Y' and rows[i][x[1]]['legal']) for i in ids)
    assert c['sensitivity_net']['panel'+str(j+1)]==calc
 overall=stats['cohorts']['all'];a,b,c=[overall['counts'][k] for k in 'ABC'];nn=stats['cohorts']['NN']['counts']
 strong=all(overall['comparisons']['C'+s]['bootstrap95_pp'][0]>0 and nn['C']>nn[s] for s in 'AB')
 assert stats['history_signal']==strong and stats['C_above_both']==(c>max(a,b)) and stats['both_reads_above_A']==(a<min(b,c))
 cert=dict(verified=True,source='raw prompt and answer lookup, no blinding key or mapping, exact multinomial vs convolution',n=177,votes=354,withdrawn=len(blocked),contrasts=3*len(stats['cohorts']),summary=pin('summary.json'),code=pin('src/independent.py'),replay=pin('checks/replay.json'),blind_seals=pin('checks/seals.json'))
 put('checks/recomputed.json',cert);print(cert)
if __name__=='__main__':verify()
