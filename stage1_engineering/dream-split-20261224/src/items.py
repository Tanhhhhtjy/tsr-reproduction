"""Deterministic physical controls. No answers from any dataset or other system."""
import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from base import *
import random,itertools
SEED=20261224
OBJECTS='postcards notebooks oranges apples tickets pencils bookmarks folders stickers stamps boxes marbles pins badges magnets cards'.split()
NAMES='Pine Elm Oak Birch Maple Ash Willow Cedar Palm Rose Daisy Iris Clover Moss Sage Hazel'.split()
COLORS=[['blue','pink','gold','gray'],['green','black','brown','white']]
INSTR="Solve the items independently. You may show one short line of work per item. End with the results in the order asked, one per line as shown below. Replace the brackets with the value only."
END={'Count':'Count = [number]','Color':'Color = [word]'}
def prompt(lines,order):
 return INSTR+'\n'+'\n'.join(END[k]for k in order)+'\n\n'+'\n'.join(lines[k]for k in order)
def main():
 env();tok=loadtok();system=old(C,'inputs/design.json')['system']
 tasks={};private=[];ids=set()
 def insert(lines,order):
  text=prompt(lines,order)
  msg=[{'role':'system','content':system},{'role':'user','content':text}]
  inp=tok.encode(tok.apply_chat_template(msg,tokenize=False,add_generation_prompt=True))
  uid=digest(canon(inp))
  cap=64*len(order);assert uid not in tasks
  tasks[uid]=dict(ids=inp,cap=cap)
  return uid
 for i in range(32):
  rng=random.Random(int(digest('two-fields/'+str(SEED)+'/'+str(i)),16))
  plus=(i//8)%2==0; is_range=i>=16; j=i%8
  a=rng.randrange(215,472) if plus else rng.randrange(670,942)
  b=rng.randrange(134,347)
  b2=b+rng.randrange(1,10)
  nums=[b,b2];rng.shuffle(nums)
  obj=OBJECTS[(5*i+i//16)%16]
  count=[f'Count: There were {a} {obj}. Then {v} more arrived. How many are there now?' if plus else f'Count: A store had {a} {obj}. It sold {v} of them. How many are left?'for v in nums]
  x=[str(a+v if plus else a-v) for v in nums]
  assert all(len(v)==3 for v in x)
  palette=COLORS[(i//2)%2].copy();rng.shuffle(palette)
  loc=list(range(4));rng.shuffle(loc)
  y=[palette[k]for k in loc[:2]]
  if not is_range:
   labels=rng.sample(NAMES,4)
   lookup=', '.join(labels[k]+' uses '+palette[k]for k in range(4))
   color=[f'Color: On the chart, {lookup}. What color does {labels[k]} use?'for k in loc[:2]]
  else:
   edges=[rng.randrange(10,22),rng.randrange(32,48),rng.randrange(60,80),100]
   spans=list(zip([0]+edges[:-1],[n-1 for n in edges]))
   table=', '.join(f'{lo} to {hi} means {name}' for (lo,hi),name in zip(spans,palette))
   vals=[rng.randint(spans[k][0]+2,spans[k][1]-2)for k in loc[:2]]
   color=[f'Color: Use this point chart: {table}. What color goes with {v} points?'for v in vals]
  order=['Count','Color'] if j%2==0 else ['Color','Count']
  singles={z:[insert({z:v},[z])for v in parts]for z,parts in [('Count',count),('Color',color)]}
  candidates=[{'Count':xx,'Color':yy} for xx in x for yy in y];rng.shuffle(candidates)
  worlds=[]
  for ci,ri in itertools.product((0,1),repeat=2):
   lines={'Count':count[ci],'Color':color[ri]}
   key=insert(lines,order);truth=dict(Count=x[ci],Color=y[ri])
   worlds.append(dict(lines=lines,truth=truth,index=candidates.index(truth),combined=key,split=dict(Count=singles['Count'][ci],Color=singles['Color'][ri])))
  rng.shuffle(worlds)
  private.append(dict(source=f'S{i+1:02}',order=order,worlds=worlds,candidates=candidates,op='addition' if plus else 'subtraction',rule='band' if is_range else 'lookup'))
 assert len(tasks)==256 and len(private)==32
 save('inputs/jobs.json',tasks);save('inputs/template.json',dict(instruction=INSTR,layout=END,system=system,seed=SEED))
 save('private/cross.json',private)
 print('count',len(tasks),'tokens',sum(len(x['ids'])for x in tasks.values()))
if __name__=='__main__':main()
