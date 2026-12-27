"""Descriptive old standalone votes for frozen same-source length match; never use input from a rater for choice."""
import os,sys,json,collections
from pathlib import Path
assert sys.flags.isolated and __debug__ and not os.environ.get("CUDA_VISIBLE_DEVICES")
sys.path.insert(0,str(Path(__file__).resolve().parent))
from balance import old,files
from cross import h,R,A,E,P,put,pins,take
def single(code):
    if isinstance(code,list):code=''.join(code)
    if code is None:return '?'
    if code=='empty':return 'E'
    assert 'X'not in code
    return 'Y' if code=='YY' else 'N' if code=='NN'else 'U'
def pair(z):
    if z is None:return 'absent'
    if None in z:return 'unclear'
    return 'win' if min(z)>0 else 'lose' if max(z)<0 else 'unclear'
def stats(rows):
    b=collections.Counter(r['before'] for r in rows)
    a=collections.Counter(r['after'] for r in rows)
    assert b['?']==0
    x=collections.Counter(r['before']+r['after']for r in rows)
    g=sum(z['before']!='Y' and z['after']=='Y' for z in rows)
    l=sum(z['before']=='Y' and z['after']not in ('?','Y') for z in rows)
    nl=x['Y?'];ng=a['?']-nl
    assert g-l-nl==a['Y']-b['Y'] and g-l+ng==a['Y']+a['?']-b['Y']
    return dict(n=len(rows),before=b,after=a,table=x,before_Y=b['Y'],after_Y=[a['Y'],a['Y']+a['?']],gains=[g,g+ng],losses=[l,l+nl],
        delta_lower=g-l-nl,delta_upper=g+ng-l,open=a['?'], changed=sum(t['change'] for t in rows),changed_v_R=collections.Counter(r['against_R'] for r in rows if r.get('against_R') and r['change']))
def run():
    take(Path(__file__))
    summary=json.loads(take(R/'checks/balance.json'))
    for f,hash_ in summary['pins'].items():assert h((P/f).read_bytes())==hash_
    front=json.loads(take(R/'checks/front-index.json',summary['frozen_front']))
    idx=[z for z in json.loads(take(R/'checks/matched-index.json')) if z['audited']]
    assert len(front)==459 and len(idx)==139
    origin=old('opportunity','rows.json');ref=old('opportunity','private/links.json')
    repeated=old('supply','rows.json')
    old_exam=[]
    for z in idx:
        i=str(z['i']);original=origin[i];links=ref[i]
        assert z['orig']==links['tags']['B'] and z['parent']==links['tags']['H']
        rows=[x for x in repeated[i]['B'] if x['reason']=='eligible'and x['score']==5]
        item=next(u for u in rows if u['slot']==z['slot'])
        assert item['answer']==z['match'] and item['L']==z['alt_L']
        tags=[name for name,key in links['tags'].items() if key==z['match'] and name+'R'in original['directions']]
        direct={pair(original['directions'][name+'R']) for name in tags}
        assert len(direct)<=1
        code=next(iter(direct),'absent')
        old_exam.append(dict(i=i,before=single(original['votes']['B']),parent=single(original['votes']['H']),after=single(item['votes']),
            change=z['orig']!=z['match'],against_R=code))
    assert sum(r['change']for r in old_exam)==summary['archived']['changed']
    F=old('fresh','run/votes.json');visit=old('fresh','run/walk.json')['visited']
    def label(k):return single(F.get(k)) if k else 'E'
    fresh=[]
    for rec in front:
        root=rec['root'];b=label(rec['orig']);a=label(rec['match'])
        k=rec['match'];both=rec['both']
        assert (k not in F)==(k is None or k not in visit[root]['b'] and k not in visit[root]['h'])
        fresh.append(dict(root=root,before=b,after=a,parent=label(rec['parent']),change=k!=rec['orig'],paired=both))
    assert sum(t['change'] for t in fresh)==summary['front_both']['changed']
    table=dict(d1_common=stats(old_exam),front=stats(fresh),front_both=stats([r for r in fresh if r['paired']]))
    assert table['front']['before_Y']==194 and table['front']['after']['E']==2 and table['d1_common']['open']==0
    put('balance-votes.json',dict(inputs=pins,exam=old_exam,front=fresh,table=table,legend='Y wholly approved, N twice declined, U known but unresolved, ? unreviewed, E no eligible slot. Intervals enumerate the two extreme assignments for all unreviewed choices.'))
    print(table)
if __name__=='__main__':run()
