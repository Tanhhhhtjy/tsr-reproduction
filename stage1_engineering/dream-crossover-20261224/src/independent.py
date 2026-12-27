"""Read-only validation after the physical D archive has been sealed. Separate arithmetic and data joins."""
from pathlib import Path
import re,os,sys,numpy as np,math,hashlib,json,collections,statistics
from tokenizers import Tokenizer
assert __debug__ and sys.flags.isolated and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;ROOT=E.parent
U=E/'dream-polarity-20261224';X=E/'dream-reference-stress-20261216'
def h(x):return hashlib.sha256(x).hexdigest()
def sha(p):return h(p.read_bytes())
def canonical(v):return json.dumps(v,ensure_ascii=False,separators=(',',':'),sort_keys=True,allow_nan=False).encode()
def obj(p):return json.loads(p.read_bytes())
def get(s):return obj(R/s)
def checked(folder,s,raw=False):
 f=folder/s
 assert sha(f)==man[folder][s]
 if raw:return f
 return obj(f)
def emit(v):
 f=R/'checks/independent.json'
 b=canonical(v)+b'\n'
 if f.exists():assert f.read_bytes()==b
 else:
  assert not (R/'SHA256SUMS').exists()
  with f.open('xb')as g:g.write(b)
 print('OK',h(b),v)
man={}
for directory,val in [(U,'bc0cf191b91373228bb916b8dc359bfabaf6bea342c623e48c761ece71aab605'),(X,'0399b35bfa3d009f7f71e78cc26dc2607bdf3514e537625527eb6c956275d991')]:
 f=directory/'SHA256SUMS';assert sha(f)==val
 man[directory]={str(Path(q[66:])):q[:64]for q in f.read_text().splitlines()}
p='e79f02aac70d0046e15920ae4acabfe6ceadd36a8c5409b6edd0667280276b03'
assert sha(R/'protocol.json')==get('freeze.json')['sha256']==p
proto=get('protocol.json')
for k,v in proto['bindings'].items():assert sha(R/k)==v
done=get('checks/crossover-end.json')
assert done['finished']=='D' and done['seals']['D']==sha(R/'checks/D-seal.json')
seal=get('checks/D-seal.json')
assert seal['protocol']==done['runtime']['protocol']==p
receipt=done['runtime'];assert receipt['card_seconds']==receipt['train_steps']==receipt['completions']==receipt['api']==0
assert len(receipt['cores'])==receipt['threads']<=12 and not receipt['cuda_initialized']
assert get('logs/crossover-%s.json'%receipt['pid'])==receipt
assert all((ROOT/k).stat().st_size==z[1] and (ROOT/k).stat().st_mtime_ns==z[2] for k,z in receipt['physical_weights'].items())
tk=ROOT/receipt['model']/'tokenizer.json';assert sha(tk)==receipt['physical_weights'][str(tk.relative_to(ROOT))][0]
tok=Tokenizer.from_file(str(tk))
def validate(q):
 head,*lines=q.splitlines()
 if 'sums' in head:
  vals=[str(int(x)+int(y))for x,y in [re.fullmatch(r'([0-9]+) \+ ([0-9]+)',z).groups()for z in lines]]
  fam='add'
 elif 'beads' in head:
  vals=[str(int(x)-int(y))for x,y in [re.fullmatch(r'Start with (\d+) beads and remove (\d+)\.',z).groups()for z in lines]]
  fam='remain'
 elif 'current codes' in head:
  vals=[re.fullmatch(r'Page \d+[ab]: old code [A-Z], current code ([A-Z])\.',z)[1]for z in lines]
  fam='update'
 else:
  threshold=int(re.search(r'At least (\d+) points',head)[1]);assert len(lines)==4
  vals=[];fam='qualify'
  for pair in [lines[:2],lines[2:]]:
   sel,=[a for a,b in [re.fullmatch(r'Entry ([A-Z]) has (\d+) points\.',z).groups()for z in pair]if int(b)>=threshold]
   vals.append(sel)
 assert len(set(vals))==len(vals)==2
 return fam,vals
qmap=checked(X,'inputs/questions.json')
old_order=checked(X,'rows.json')
old_bridge=checked(U,'checks/bridge.json')['rows']
new_key=get('private/D.json');layout=get('inputs/D.json')
old_key=checked(U,'private/B.json');old_layout=checked(U,'inputs/B.json')
inv_old={v:k for k,v in old_key.items()}
x_scores=checked(U,'checks/pairs.json')['B'];y_scores=get('checks/pairs.json')
agg=get('checks/gate.json');table=get('checks/comparison.json')
assert set(table)==set(qmap)==set(old_bridge)
assert agg['files']==dict(score=sha(R/'checks/pairs.json'),comparison=sha(R/'checks/comparison.json'),batch_seal=done['seals']['D'])
desc=proto['definition'];codes=desc['codes'];assert desc==checked(U,'inputs/definition.json')
for c,label in [('Y','yes'),('N','no')]:
 assert len(codes[c])==6 and all(tok.decode([v]).lower().strip()==label for v in codes[c])
assert len(set(codes['Y']+codes['N']))==12
def sgn(a):return int(a>0)-int(a<0)
def near(a,b):assert abs(a-b)<5e-12,(a,b)
def read_score(file,row):
 raw=np.load(file,allow_pickle=False)
 assert raw.shape==(2,128256)and raw.dtype==np.float32 and np.isfinite(raw).all()
 odds=[];values=[];b=[];valid=True
 for vect,key in zip(raw,['pass_q','fail_q']):
  check=row[key];m=float(max(vect))
  u=[math.exp(float(x)-m)for x in vect]
  yes,no=[math.fsum(u[i]for i in codes[k])for k in ['Y','N']]
  z=(yes+no)/math.fsum(u)
  tie=u.count(1.0)>1;best=u.index(1.0)
  label=next((k for k,seq in codes.items()if best in seq),None)
  ok=bool(label and not tie and z>=.5)
  assert check['first']==label and check['top']==best and check['top_tie']==tie and check['valid']==ok
  near(check['Z'],z);near(check['L'],math.log(yes/no))
  valid=valid and ok
  odds.append(yes/no);b.append((yes,no));values.append(check['L'])
 sig=math.log(odds[0]/odds[1])/2
 near(row['s'],sig);near(row['bias'],math.log(odds[0]*odds[1])/2)
 assert valid==row['valid'] and row['call']==(('P' if sig>0 else'F' if sig<0 else'U') if valid else 'U')
 return sig,odds[0]/odds[1],valid,math.log(odds[0]),-math.log(odds[1])
seen=set();files={};token_sum=0;clock=0
for j,(path,ref)in enumerate(sorted(seal['files'].items())):
 assert path=='raw/D/batch-%03d.json'%j and sha(R/path)==ref
 b=get(path)
 assert b['layout']==seal['layout']==sha(R/'inputs/D.json') and b['hostfile']=='logs/crossover-%s.json'%receipt['pid']
 assert b['stage']=='D' and sorted(b['rows'])==sorted(b['uids']) and not files.keys()&b['rows'].keys()
 assert len(b['rows'])<=proto['batch_size'] and len(b['uids'])*max(len(layout[uid]['pre'])for uid in b['uids'])<=proto['batch_tokens']
 assert b['tokens']==sum(len(layout[u]['pre'])+sum(map(len,layout[u]['tail']))for u in b['uids'])
 files.update(b['rows']);token_sum+=b['tokens'];clock+=b['elapsed']
assert set(files)==set(y_scores)==set(layout)==set(new_key)=={x.stem for x in (R/'raw/D').glob('*.npy')}
assert len(files)==128 and token_sum==get('checks/D-binding.json')['tokens']
w=get('checks/D-witness.json');assert w['ok']and seal['witness']==sha(R/'checks/D-witness.json') and w['full']==sha(R/'checks/D-direct.npy')
w1=np.load(R/'checks/D-direct.npy',allow_pickle=False);w2=np.load(R/'raw/D'/f"{w['uid']}.npy",allow_pickle=False)
mx=float(np.max(np.abs(w1-w2)))
assert mx==w['delta'] and mx<=proto['witness_max_logit_diff'] and (w1.argmax(-1)==w2.argmax(-1)).all()
def logodds(r):
 a,b=[math.fsum(math.exp(float(r[i]))for i in codes[k])for k in ('Y','N')]
 return math.log(a/b)
mxl=max(abs(logodds(v)-logodds(z))for v,z in zip(w1,w2))
near(mxl,w['delta_L']);assert mxl<proto['witness_max_L_diff']
block=collections.defaultdict(dict)
tops=collections.Counter()
for uid,datum in new_key.items():
 key=datum['key'];world=datum['world'];i=inv_old[key+'|'+world];assert datum['previous']==i
 assert world not in block[key] and world in ['A','B']
 src=qmap[key];q=src['questions'][world]
 f,vals=validate(q)
 assert key.startswith(f+'-') and [a for a in 'AB' if src[a]in vals]==[world]
 coord=vals.index(src[world])
 a,b=old_layout[i],layout[uid]
 assert a['tail']==b['tail']and len(a['pre'])==len(b['pre'])
 assert [t for t,(v,z)in enumerate(zip(a['pre'],b['pre']))if v!=z]==[datum['changed_index']]
 for tag,data,identifier in [('A',a,i),('B',b,uid)]:
  inputs=[data['pre']+tail for tail in data['tail']]
  assert len(inputs)==2 and h(canonical(inputs))==identifier and [h(canonical(z))for z in inputs]==data['physical']
  assert not seen.intersection(data['physical']);seen.update(data['physical'])
  for ids,word in zip(inputs,['pass','fail']):
   expected='<|begin_of_text|><|system|>\n'+desc['system']+'<|end_of_text|>\n<|user|>\n'+desc['prompt'].format(q=q,a=src[tag],word=word)+'<|end_of_text|>\n<|assistant|>\n'
   assert tok.decode(ids,skip_special_tokens=False)==expected
 x=read_score(checked(U,'raw/B/'+i+'.npy',True),x_scores[i]);path=R/'raw/D'/f'{uid}.npy';assert files[uid]==sha(path)
 y=read_score(path,y_scores[uid])
 tops[y_scores[uid]['call']]+=1
 v=old_bridge[key][world]
 assert v['q_sha']==h(q.encode()) and v['menu_margin']==sum(old_order[key][world+'0']['raw'])/(6*131072)
 assert v['menu_right']==((v['menu_margin']>0) if world=='A'else(v['menu_margin']<0))
 assert table[key]['ids'][world]==[i,uid]
 block[key][world]=(x,y,coord)
assert len(seen)==512 and len(block)==64
def me(a):return dict(lo=min(a),med=statistics.median(a),hi=max(a))
cases={}
for k,arr in block.items():
 a,b,c1=arr['A'];c,d,c2=arr['B'];assert c1!=c2
 r=table[k]
 f=k.split('-')[0];domain='math'if f in ['add','remain']else'rule'
 order='first' if c1==0 else 'last'
 assert r['family']==f and r['order']==order and domain==r['domain']
 left=a[2]and b[2];right=c[2]and d[2]
 sg1=sgn(a[1]-b[1]);sg2=sgn(c[1]-d[1])
 n=left+right;role='unreadable' if n!=2 else 'tie'if not sg1*sg2 else {(1,1):'A',(-1,-1):'B',(1,-1):'correct',(-1,1):'reversed'}[sg1,sg2]
 assert r['role']==role and r['readable']==n
 for row,data in zip(r['s'],[a,b,c,d]):near(row,data[0])
 leftdiff=a[0]-b[0];rightdiff=c[0]-d[0]
 fixed=.25*math.log(a[1]*c[1]/b[1]/d[1]);s=.25*math.log(a[1]*d[1]/c[1]/b[1]);com=.25*math.log(a[1]*b[1]/c[1]/d[1])
 for item,value in zip(['first','second','bias','signal','common'],[leftdiff,rightdiff,fixed,s,com]):near(r[item],value)
 assert (s>abs(fixed) and left and right)==(role=='correct')
 up=sgn(a[1]*d[1]-c[1]*b[1])
 pairs={z:old_bridge[k][z]for z in 'AB'}
 prev={}
 for name,measure,col in [('menu','menu_margin','simultaneous'),('question','raw_A_minus_B','query_logits')]:
  mm=[pairs[j][measure]for j in 'AB'];assert r[col]==mm
  passed=int(mm[0]>0)+int(mm[1]<0)
  assert r[name]==dict(correct=passed==2,singles=passed)
  prev[name]=passed
 for name,z in [('pass_q',3),('fail_q',4)]:
  br=r['branch'][name];near(br['first'],a[z]-b[z]);near(br['second'],c[z]-d[z])
  ok=int((a[z]>b[z]and c[z]<d[z])and left and right);assert ok==br['joint'];prev[name]=ok
 v=dict(up=(up>0 and n==2),down=(up<0 and n==2),zero=(up==0 and n==2),good_a=left and sg1==1,good_b=right and sg2==-1,joint=role=='correct',both_move=left and right and a[1]>c[1]and b[1]<d[1],a_move=a[2] and c[2] and a[1]>c[1],b_move=b[2] and d[2] and b[1]<d[1],readable=n)
 for z,t in v.items():assert r[z]==t
 cases[k]=dict(v,domain=domain,fam=f,order=order,role=role,bias=fixed,signal=s,common=com,prev=prev,margins=[abs(leftdiff),abs(rightdiff)])
for key,row in agg['groups'].items():
 q=[x for x in cases.values()if key in {'all',x['domain'],x['fam'],x['order'],x['domain']+'-'+x['order']}]
 assert len(q)==row['n']
 for field in v:assert row[field]==sum(item[field]for item in q)
 for field in ('bias','signal','common'):
  for title,func in [(field,lambda z:z),('abs_'+field,abs)]:
   vals=me([func(x[field])for x in q])
   for t in vals:near(row[title][t],vals[t])
 near(row['low_margin'],min(z for x in q for z in x['margins']))
 for code,cnt in row['role'].items():assert cnt==sum(x['role']==code for x in q)
 assert row['singles']==sum(x['good_a']+x['good_b']for x in q)
 for field in ['menu','question']:
  assert row[field]['singles']==sum(x['prev'][field]for x in q)
  assert row[field]['table']=={code:sum((x['joint'],x['prev'][field]==2)==tuple(map(int,code))for x in q)for code in ['00','01','10','11']}
  assert row[field]['joint']==sum(x['prev'][field]==2 for x in q)
 for field in ['pass_q','fail_q']:assert row[field]==sum(x['prev'][field]for x in q)
 assert row['common_exceeds']==sum(abs(x['common'])>abs(x['signal'])for x in q)
 assert row['fixed_exceeds']==sum(abs(x['bias'])>abs(x['signal'])for x in q)
 assert row['up_no_joint']==sum(x['up']and not x['joint'] for x in q)
 assert row['a_only_misleading']==sum(x['a_move']and not x['up']for x in q)
 assert row['both_move_no_joint']==sum(x['both_move']and not x['joint']for x in q)
 assert row['one_moved_right']==sum(x['a_move']!=x['b_move']for x in q)
 assert row['wrong_both']==sum(not x['good_a']and not x['good_b']for x in q)
all_ok=all(agg['groups'][k]['readable']>=61 for k in ['math','rule'])and agg['groups']['all']['readable']>=122
desired={k:sum(x['joint']for x in cases.values()if x['domain']==k)>=22 for k in ['math','rule']}
route=('STOP_RELATIVE_FORMAT'if not all_ok else 'REVIEW_ONLY'if all(desired.values())else'STOP_RELATIVE_CONTENT')
assert agg['decision']==dict(desired,readable=all_ok,route=route)
for name,count in tops.items():assert agg['readout'][name]==count
emit(dict(ok=True,protocol=p,independent_route=route,old_values=256*128256,new_values=256*128256,extra_full_values=2*128256,full_math_fsum=True,overall=agg['groups']['all']['joint'],old_inputs=256,new_inputs=256,distinct_inputs=len(seen),items=len(cases),groups=len(agg['groups']),reuse=sha(U/'SHA256SUMS'),full_diff=mx,ldiff=mxl,tokens_shared=token_sum,seconds_batches=clock,results=sha(R/'checks/gate.json'),script=sha(Path(__file__))))

