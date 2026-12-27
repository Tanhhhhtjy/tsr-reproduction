"""Only aggregated development outcomes enter the reader. All parent checks must have completed."""
from pathlib import Path
import json, hashlib, sys, os, math
assert not os.environ.get("CUDA_VISIBLE_DEVICES") and __debug__ and sys.flags.isolated
D=Path(__file__).resolve().parents[1];E=D.parent
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(f,d):
 p=D/f
 if isinstance(d,dict):d=json.dumps(d,indent=1,sort_keys=True,allow_nan=False,ensure_ascii=False)+'\n'
 if p.exists():assert p.read_text()==d
 else:
  with p.open('x')as g:g.write(d)
 return h(p)
def read(p):return json.loads(p.read_bytes())
pins={
 'shortlist-20261227':'0b855a12b5f7b1578c3ff38bf10f1cb9f065491e7ead7c479afae6f8dca093dc',
 'surface-20261227':'6115c927210a76e2293a05be5878a7c49d21a647dd169bcc2def95ae01a4e8ef',
 'fresh-20261216':'b01e31368172fd334d7f338eb5978ff87b1645f6e569e6a97b53365bfb6888aa',
 'query-20261222':'ed8aec6fd34c1ffd91f7154177b601eb90d47a89b4b45df5917486cbbd779825',
 'roles-20261222':'d1ae7c2425bac940d2ab625136c51321627dabba3eaf5aa00da95c1f27c48b26',
 'shared-20261227':'3410efe8506d03ac58c2894d53094e3037741359c2485e958ec24b56150e6846',
 'overlap-20261227':'3b219b309a5095f1295509ba493a803cf9e7e87af08f337bc71b542ba1b75b59',
 'signal-20261227':'95cd47b493205269f898fd5d710f325e71f3746471e72212f32821d87124a508',
 'solve-20261227':'40d2b119751a0c91675f1249eb73eace9086bd217bc17a6fce035ea1661ecaf5',
 'prose-20261227':'2736bc8da6c52023cf294eb4c7a1847572dcd6a02971801e33cb8ba963328a58',
 'choice-20261227':'7a338a3f3625bd7fa6fbc82271c00d589da70104284e53683d709db71f0b12fa',
 'switch-20261227':'84927b2c6afdc9ff18930796d8c420c688c6272f78e285c52013060362c43de0'}
ledger={}
def get(k,s='summary'):
 key=next(r for r in pins if r.split('-')[0]==k)
 f=E/('dream-'+key);m=f/'SHA256SUMS';assert h(m)==pins[key]
 path=s+'.json';a=f/path;assert h(a)=={str(Path(x[66:])):x[:64]for x in m.read_text().splitlines()}[path]
 ledger[str(a.relative_to(E))]=h(a)
 return read(a)
def real():
 fresh=get('fresh')['sample'];s=get('shared')['by']['all']
 links=get('query','checks/remainder');f=get('query')['archive']['cross']['counts']
 assert s['n']==f['n']==fresh['retained']==459 and (fresh['k'],fresh['legal_limit_chars'])==(7,2500)
 assert s['selected']['HH']==[f['H']]*2==[178,178] and s['selected']['TT']==[f['B']]*2==[190,190]
 top=f['any_Y'];both=links['total']['at_most'][-1];deliver=f['first']
 drops=[s['n']-both,both-top,top-deliver,deliver]
 assert drops==[125,97,43,194] and links['remaining']['size']==97
 assert links['remaining']['top_lower']==93 and links['remaining']['top_upper']==96
 out={a:dict(legal=s['cost'][a]['eligible'],cover=s['coverage'][a],delivered=s['selected'][a],discard=s['cost'][a].get('discarded_tokens',0))for a in ('HH','HT','TH','TT')}
 assert not any(get('shared','checks/selected')['both_possible'].values())
 u=get('shared','checks/selected')['summary']['HHTT']['same'];v=get('shared','checks/slot')['by']['first']['1']
 assert [u['n'],u['before'],u['after'],u['low']['gain'],u['low']['loss']]==[172,67,78,27,16]
 assert [v['n'],v['lower']['delta'],v['upper']['delta']]==[245,-3,11]
 return dict(n=s['n'],drop=drops,top=top,both=both,out=out)
def train():
 e=get('overlap')['stats']['all'];f=e['extra'];aux=get('roles')['all']
 assert f['more']==aux['complements']['5_R minus HB_R']['gain_confirmed']==20
 assert [e['n'],f['orig'],f['any'],f['off'],f['earlier']]==[139,30,50,11,14]
 a=get('overlap','checks/origins')['items']
 assert sum(x['count']for x in a if x['same_only'] and x['status']=='added')==8
 t=get('choice')['all_methods']
 series=[[t[k]['correct'],t[k]['accepted']['Y'],t[k]['pair']['exemplar_Y_rejected_N_and_wins']]for k in ('H','B','native','similarity')]
 assert series==[[39,44,24],[47,42,21],[48,45,22],[49,42,21]]
 assert get('choice')['primary']['B']['actual']['n']==86
 src=get('surface')['by'];v=get('surface','checks/independent')
 assert v['pass_exact'] and not v['sensitivity_flips'] and v['q']==139
 assert get('surface','checks/tables')['ok']
 bad=src['orig_r'];allrows=src['all']
 k=[bad['n'],bad['accounting']['full']['positive'],bad['accounting']['retain']['positive'],allrows['accounting']['retain']['positive']]
 assert k==[34,32,28,119] and src['orig_h']['n']==75 and src['unknown']['n']==30
 assert sum(x['count']for x in a if x['source']=='M0'and x['status']=='added')==16
 assert sum(x['count']for x in a if x['source']=='M0'and x['status']=='added' and not x['preserved'])==5
 return dict(metrics=series,training=k,extra=[f['more'],f['earlier'],f['off']])
def control():
 v=get('switch')
 assert v['spec']=='ab406607cd18e817654b82231a2b2a6946a251f22d93daa24e02d7c71203e9a6'
 assert get('switch','checks/independent')['verified']
 raw=get("switch","checks/audited-channels")
 assert raw["ok"] and raw["greedy"]=={"00":92,"11":13,"10":3,"01":20}
 assert sum(r["n"]for r in raw["table"]["gained"]if r["color"]=="case")==16
 assert sum(r["n"]for r in raw["table"]["gained"]if r["color"]=="bracket")==4
 assert sum(r["n"]for r in raw["table"]["lost"]if r["num"]=="other_in_set")==3
 groups={}
 for k in ['all','leading_Count','leading_Color']:
  x=v['stats'][k];ms=x['methods'];q=x['choice']
  groups[k]=dict(n=x['n'],tasks=x['sources'],choices={c:[e[w] for w in ('correct_available','correct_chosen','wrong1_available','wrong1_chosen','correct_rejected','correct_wrong1','any_strict','opposite')]for c,e in q.items()},
    arms={k:[m[s]for s in ('full','first','later','normal','total_correct','correct_4','seven','later_given_wrong')]for k,m in ms.items()if k!='OO'})
 return dict(groups=groups,mode=v['mode'],passing=v['winners'],contrasts=v['contrast'])
def resources():
 arr={}
 for k in ['signal','solve','prose','choice','switch']:
  r=get(k,'resource-ledger')
  a,b={'solve':('elapsed','cpu_s'),'choice':('wall_seconds','cpu_seconds')}.get(k,('wall','cpu'))
  assert r['training']==0
  arr[k]=dict(elapsed_s=r[a],cpu_s=r[b])
 return dict(cpu_seconds=sum(r['cpu_s']for r in arr.values()),wall_sum_seconds=sum(r['elapsed_s']for r in arr.values()),jobs=arr,gpu=0,training=0,external=0)
def added():
 x=get('shortlist');a=get('shortlist','checks/independent')
 b=get('shortlist','checks/resolve')
 assert x['decision']=='PAIR_UNRESOLVED' and a['ok']and a['anchor']==ledger['dream-shortlist-20261227/summary.json']
 assert b['verified']and b['derived']['all']['always']==3
 assert [a['overlap']['single']['masks'][k]for k in ['111','101']]==[15,1]
 out={}
 for k,v in x['tables']['all'].items():
  values=[]
  for j,e in enumerate(v['curve']):
   p=e['pair'];s=e['single']
   assert p['q']==137 and s['q']==138
   assert p['base']==29 and s['base']==54
   assert e['more']=={0:0,2:270,12:1342}.get(j,e['more'])
   assert v['paths']['two_plus_two']['swaps']==0
   values.append([e['more'],s['new_confirmed'],s['random_confirmed'],p['new_confirmed'],p['new_possible'],p['difference_min'],p['difference_max']])
  h=v['paths']['two']
  out[k]=dict(grid=values,choice=[h[w] for w in ('single_prior_lo','rescued','hurt','single_final_lo')])
 assert out['body']['choice']==[45,15,6,54]
 assert out['body']['grid'][2][1:3]==[19,46742/3465] and out['body']['grid'][2][3:5]==[6,13]
 assert out['body']['grid'][12][1:5]==[27,27,20,20]
 assert all(z['grid'][2][1]==19 for z in out.values())
 assert (x['tables']['all']['body']['paths']['current']['from_old_pool'],x['tables']['all']['body']['paths']['current']['rescued'])==(12,14)
 return out
def goal():
 path=D/'checks/requirements.json'
 assert h(path)=='70906a4c3f20ca14912604a95f5d0f492a0f9e816f1f6b4bf637ad7ebddb0be7'
 c=read(path)
 assert c['verified'] and c['script']==h(D/'src/requirements.py')
 t=c['scenarios']['current']
 checks=[[x['added'],x['pass_any_loss_pattern'],x['pass_some_loss_pattern']] for x in t['grid']]
 assert len(checks)==7 and checks[-1]==[6,3,5]
 assert c['scenarios']['optimistic']['choice']==[12,7,11,2]
 return checks
def main():
 data=dict(public=real(),paired=train(),control=control(),shortlist=added(),requirements=goal())
 cost=resources()
 print(write('resource-ledger.json',cost))
 print(write('summary.json',dict(sources=pins,files=ledger,requirements_sha=h(D/"checks/requirements.json"),results=data)))
 raw=json.dumps(data,allow_nan=False,sort_keys=True,separators=(',',':'))
 assert '<'not in raw
 out=(D/'src/template.html').read_text().replace('%%JSON%%',raw).replace('%%JS%%',(D/'src/view.js').read_text())
 assert '%%' not in out
 print(write('index.html',out))
if __name__=='__main__':main()
