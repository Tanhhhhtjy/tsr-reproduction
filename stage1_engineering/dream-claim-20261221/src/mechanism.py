"""Descriptive only. No new policy. Strictly join annotations only after validity."""
from pathlib import Path
from collections import Counter
import sys,os,hashlib,json,statistics,math
R=Path(__file__).resolve().parents[1];P=R.parents[1]
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
def data(p):return json.loads((R/p).read_bytes())
def sha(p):return hashlib.sha256((R/p).read_bytes()).hexdigest()
def bucket(rows):
    n=len(rows);z=[r['Z'] for r in rows];s=[r['q_yes'] for r in rows]
    return dict(n=n,states=Counter(r['state'] for r in rows),first=Counter(str(r['first']) for r in rows),
       above_half=sum(x>.5 for x in s),median_Z=statistics.median(z) if n else None,median_yes=statistics.median(s) if n else None,
       below_half_Z=sum(v<.5 for v in z),at_cap=sum(r.get('citation',{}).get('length')==24 for r in rows),
       natural_exact_copy=sum(bool(r['steps']) and not any(k['changed'] for k in r['steps']) for r in rows),
       forced_termination=sum(bool(r['steps']) and r['steps'][-1]['forced'] for r in rows),
       copy_start_changed=sum(bool(r['steps']) and r['steps'][0]['changed'] for r in rows))
def controls(rows):
    meta=data('private/control-key.json');full={};groups={}
    for r in rows:
        k=meta[r['id']];name=(k['group'],k['k'])
        c=r.get('citation');loc=None
        if k['expected']=='Y':
            if r['state']=='N':loc='unnoticed'
            elif r['state']=='U':loc='invalid'
            elif c['source']!=k['source']:loc='wrong_document'
            elif k['point'] in range(*c['chars']):loc='target'
            else:loc='elsewhere'
        full.setdefault(name,{})[k['expected']]=r,loc
    discrepancies=[]
    for kind in sorted({n[0] for n in full}|{'all'}):
        r=[v for n,v in full.items() if kind in ('all',n[0])]
        ok=[q['N'][0] for q in r];bad=[q['Y'][0] for q in r]
        groups[kind]=dict(satisfied=bucket(ok),flawed=bucket(bad),pairs=Counter(a['state']+b['state'] for a,b in zip(bad,ok)),
             where=Counter(t['Y'][1] for t in r),conditioned_order=Counter('flaw' if u['q_yes']>v['q_yes'] else 'other' if u['q_yes']<v['q_yes'] else 'equal' for u,v in zip(bad,ok)))
    for name,fg in full.items():
        u,w=fg['Y'][0],fg['N'][0]
        discrepancies.append(dict(group=name[0],k=name[1],bad=u['state'],good=w['state'],where=fg['Y'][1],
            yes_gap_conditioned=u['q_yes']-w['q_yes'],z_bad=u['Z'],z_good=w['Z']))
    return dict(groups=groups,details=discrepancies)
def joined(rows):
    lookup={x['id']:x for x in rows}
    endpoints={x['q']:x for x in data('checks/opportunity-rows.json') if x['used']}
    pairs={x['q']:x for x in data('checks/pairs.json')};focus={x['q']:x for x in data('checks/location.json')}
    assert len(pairs)==len(endpoints)==124 and set(pairs)==set(endpoints)
    detail=[];flags=[]
    for q,t in pairs.items():
        rec=endpoints[q];a,b=lookup[t['prior']],lookup[t['rival']];switch=a['state']=='Y' and b['state']=='N'
        assert switch==t['swap'] and t['type']==rec['h']+rec['second']
        post=t['type'][int(switch)]
        o=dict(q=q,prior=t['type'][0],alt=t['type'][1],after=post,objection=a['state']+b['state'],swap=switch,r=rec['r'],
            direct=rec['old_direct'],favored_by_update=rec['up'],len_bucket=rec['length'],
            clear=t['type'][0]!=t['type'][1],located=focus[q]['reason'] if q in focus else None)
        if o['clear']:
            was=t['type'][0]=='Y';bad,good=(b,a) if was else (a,b)
            note=dict(q=q,prior_pass=was,kept_good=post=='Y',gain=switch and not was,loss=switch and was,
               issue_bad=bad['state'],issue_good=good['state'],ch=bad['state']+good['state'],
               near=abs(t['gap'])<=100,focus=q in focus,flag_loc=focus[q]['reason'] if q in focus else None,
               signed_gap=bad['q_yes']-good['q_yes'],source=bad.get('citation',{}).get('source'))
            flags.append(note)
        detail.append(o)
    def bridge(r):
        return dict(n=len(r),initial=Counter(x['prior']+x['r'] for x in r),
            after=Counter(x['after']+x['r'] for x in r),n_acted=sum(x['swap'] for x in r),
            gained=Counter(x['r'] for x in r if x['prior']=='N' and x['after']=='Y'),
            lost=Counter(x['r'] for x in r if x['prior']=='Y' and x['after']=='N'),
            flips=Counter(x['prior']+x['alt']+'_'+x['r'] for x in r if x['swap']),
            counterexample=Counter(x['objection'] for x in r if x['prior']=='N' and x['r']=='Y'),
            original_joint=Counter(x['objection'] for x in r if x['prior']=='Y' and x['r']=='N'),
            direct_inverted=sum(x['prior']=='N' and x['r']=='Y' and x['direct']=='under' for x in r),
            direct_inverted_obj=sum(x['prior']=='N' and x['r']=='Y' and x['direct']=='under' and x['objection'][0]=='Y' for x in r))
    def grade(s):
        return dict(n=len(s),direction=Counter(x['ch'] for x in s),flag_bad=sum(x['issue_bad']=='Y' for x in s),flag_good=sum(x['issue_good']=='Y' for x in s),
          passed_good=sum(x['issue_good']=='N' for x in s),passed_bad=sum(x['issue_bad']=='N' for x in s),
          flag_only_good=sum(x['ch']=='NY' for x in s),flag_only_bad=sum(x['ch']=='YN' for x in s),invalid_any=sum('U' in x['ch'] for x in s),
          unchanged_harm=sum(not x['prior_pass'] and not x['gain'] for x in s),
          gain=sum(x['gain'] for x in s),loss=sum(x['loss'] for x in s),n_yes_gap_positive=sum(x['signed_gap']>0 for x in s),
          margin_median=statistics.median(t['signed_gap'] for t in s) if s else None)
    cats={'all':lambda t:True,'needs_change':lambda t:not t['prior_pass'],'should_keep':lambda t:t['prior_pass'],
            'near':lambda t:t['near'],'target':lambda t:t['focus']}
    return dict(both_ends=bridge([x for x in detail if x['r'] is not None]),missing_R=[x for x in detail if x['r'] is None],
        conditional={k:grade(list(filter(f,flags))) for k,f in cats.items()},details=detail,definite=flags)
def run():
    V=data('checks/independent.json');S=data('summary.json')
    assert V['ok'] and V['route']==S['phase'] and V['summary']==sha('summary.json')
    out=dict(phase=V['route'],not_used_for_decision=True,code=sha(Path(__file__)),summary=V['summary'],plan=sha(P/'analysis'/R.name/'ACCOUNTING.md'))
    out['instrument']=controls(data('raw/instrument.json')['rows'])
    if 'development' in V:
        d=data('raw/development.json')['rows']
        out['visibility']=bucket(d)
        if V['quality_join']:out.update(joined(d))
    print(out['phase'],out['instrument']['groups']['all'])
    if 'conditional' in out:print(out['both_ends'],out['conditional']['all'])
    p=R/'checks/decomposition.json'
    b=(json.dumps(out,ensure_ascii=False,indent=1,allow_nan=False,sort_keys=True)+'\n').encode()
    if not p.exists():
        with p.open('xb') as f:f.write(b)
    assert p.read_bytes()==b
if __name__=='__main__':run()
