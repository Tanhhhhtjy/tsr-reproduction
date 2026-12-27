"""Join of temporal and quality evidence. No candidate content leaves memory."""
from pathlib import Path
import re,sys,unicodedata,collections,math
from scipy.stats import beta,binomtest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from io_cpu import *
def normalized(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def grams(s):return set(tuple(t) for t in zip(*[s.split()[k:]for k in range(5)]))
def related(u,g,v,h):
    if u==v:return True
    if min(len(g),len(h))==0:return False
    if 5*min(len(g),len(h))<4*max(len(g),len(h)):return False
    return 9*len(g&h)>=4*(len(g)+len(h))
def binding():
    src={};training=json.loads(take(ROOT/'data-verification.json'))['files']
    for k in ['eft','ift']:
        m,=[t for t in training if t['file']==f'sft_data/{k}_train.jsonl']
        lines=take(ROOT/'data'/m['file'],m['sha256']).splitlines()
        assert len(lines)==m['rows']
        src[k]=[normalized(json.loads(line)['prompt'])for line in lines]
    for t in [1,2]:
        src['iter0_D'+str(t)]=[normalized(json.loads(b)['prompt'])for b in origin(f'data/iter0/D{t}/train.json').splitlines()]
    hist={k:[(x,grams(x))for x in a]for k,a in src.items()}
    now=origin('data/iter1/D1/train.json').splitlines()
    allp=[normalized(json.loads(row)['prompt'])for row in now]
    allg=[grams(x)for x in allp]
    return hist,allp,allg
def in_file(i,q,g,db):
    return {key:sum(related(q,g,w,c)for w,c in pairs)for key,pairs in db.items()}
hist,txt,gram=binding()
seen={w['i']:w for w in load('schedule')}
marks={v['i']:v for v in old('direction','checks/joined.json')}
m={w['i']:w for w in load('evidence-rows')}
summary={}
for name,idx in [('earlier_review',list(m)),('tail',[k for k,u in seen.items()if u['step']is None])]:
    temp={}
    for i in idx:
        pos=seen[i]['j'];q,g=txt[pos],gram[pos]
        assoc=in_file(i,q,g,hist)
        assert q and len(assoc)==4
        if i in m:assert m[i]['early']==bool(assoc['iter0_D2'])
        temp[i]=dict(prior=assoc,near_in_current=sum(related(q,g,t,x)for t,x in zip(txt,gram))-1)
    summary[name]=temp
    print(name,len(temp),'prior counts',{k:sum(d['prior'][k]>0 for d in temp.values())for k in hist},'matched same stage',sum(t['near_in_current']>0 for t in temp.values()))
pre=load('prestep-139');raw=load('prestep-rows')
signed=old('pair-shift','checks/sensitivity-rows.json');c=load('contrast-rows')
local=[]
for a in pre:
    if a['rank']!=0:continue
    i=a['i'];q=m[i];x=marks[i]
    s=signed[str(i)]
    g=lambda key:s[key]['total'];f=g('H')-g('R')
    assert a['first']['strict_all'] and (f>0)==x['dpos']==q['positive_shift_vs_R']
    assert a['local_k']==raw[a['step']-1]['k']
    assert q['repeated']==(x['H']=='NN' and x['B']=='NN' and x['R']=='YY' and x['label']==x['second']=='-')
    h=summary['earlier_review'][i]
    item=dict(i=i,step=q['step'],k=a['local_k'],prior_sign=a['pre_margin_positive'],dpo_final=f,
      first=a['first']['strict_all'],no_selected_history_hit=not(any(h['prior'].values())or h['near_in_current']),
      predicted_alert=x['alert'],independent_review=x['label'],answer=[q['H'],q['R'],x['B']],later_direct=x['second'],
      repeated=q['repeated'],strict=q['strict_reversed'],cut=q['cut'],R_source=q['source'],length_gap=x['length'])
    if 'all' in c[str(i)]:assert abs(f-c[str(i)]['all']['full']['D'])<1e-10
    local.append(item)
counts={}
for name,fun in [('local',lambda x:True),('oppose',lambda x:x['independent_review']=='-'),('support',lambda x:x['independent_review']=='+'),
      ('strict',lambda x:x['strict']),('repeated',lambda x:x['repeated']),('strict_clean',lambda x:x['strict']and not x['cut']and x['no_selected_history_hit']),
      ('reversed_clean',lambda x:x['independent_review']=='-' and not x['cut'] and x['no_selected_history_hit'])]:
    a=[x for x in local if fun(x)]
    counts[name]=dict(n=len(a),confirmed_pre_shift=sum(x['prior_sign']is True for x in a),final_plus=sum(x['dpo_final']>0 for x in a),
      pre_and_final=sum(x['prior_sign']is True and x['dpo_final']>0 for x in a),
      confirmed_missed=sum(x['prior_sign']is True and not x['predicted_alert']for x in a))
print('local',counts)
d=load('comparison')
clean={k:sum(u[k]for u in m.values())for k in ['early','cut','clean']}
p=d['primary']['live'];n=p['advantaged']+p['disadvantaged'];a=p['advantaged']
interval=[float(beta.ppf(.025,a,n-a+1)),float(beta.ppf(.975,a+1,n-a))]
assert max(abs(s-z)for s,z in zip(interval,binomtest(a,n).proportion_ci()))<1e-10
counts['direction_primary']=dict(interval=interval,n=n,advantaged=a,unresolved_subsets=d['subsets']['unresolved']['n'])
cross={}
for t,z in summary.items():
    cross[t]=collections.Counter('isolated' if not any(d['prior'].values())and not d['near_in_current']else 'any_match'for d in z.values())
extra={}
for yr,r in load('tail-rows').items():
    out=[x for x in r if not x['assigned']and (yr=='0'or(not any(summary['tail'][x['i']]['prior'].values())and not summary['tail'][x['i']]['near_in_current']))]
    extra[yr]=dict(n=len(out),more=sum(x['change']['total']>0 for x in out),less=sum(x['change']['total']<0 for x in out),
                  delta_char_per_slot=sum(x['change']['total']for x in out)/(7*len(out)),over=sum(x['before']['over']for x in out),new_over=sum(x['after']['over']for x in out))
summary['local']=local
print('summary',dict(cross),extra,clean)
make('links',dict(near_summary=cross,later_tail_sensitivity=extra,sign_summary=counts,screen=clean,detail=summary,pins=files,source=scripts('link.py')))

