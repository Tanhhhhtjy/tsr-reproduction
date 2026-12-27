"""Second implementation. No pairing module imports or opinion-text access."""
import collections,sys,os,json,math,re,hashlib,statistics
from pathlib import Path
from itertools import product
from fractions import Fraction as F
assert __debug__ and sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];P=R.parents[1];C=R/'checks';E=R.parent
A=P/'analysis'/R.name;B=E/'judge-stage1-20261119/rebuild/run/data'
h=lambda x:hashlib.sha256(x.encode() if isinstance(x,str) else x).hexdigest()
read=lambda f:json.loads(f.read_bytes())
def put(name,v):
    f=C/name; raw=(json.dumps(v,sort_keys=True,indent=1,allow_nan=False)+'\n').encode()
    if not f.exists():
        with f.open('xb') as g:g.write(raw)
    assert f.read_bytes()==raw
def parse(t,m):
    out=[]
    for j,(answer,judge) in enumerate(zip(t['responses'],t['judgments'],strict=True)):
        if not isinstance(judge,list) or len(judge)!=1 or not isinstance(judge[0],str):continue
        fields=re.findall(r'(?i)\bscore:\s*(\S+)',judge[0])
        if len(fields)!=1:continue
        token=fields[0].strip('*\x60').rstrip('.,;')
        if not re.fullmatch(r'[+-]?(?:\d+[.]\d*|\d+|[.]\d+)',token): continue
        num=float(token)
        if 0<=num<=5:out.append((num,m,j,answer))
    assert len(t['responses'])==7
    return out
def choose(current,past,future):
    pos=current+future;neg=current+past
    if not pos or not neg:return dict(reason='no_valid_score_candidates')
    high=max((z[0],z[1]=='Mf')for z in pos)
    low=min((z[0],z[1]!='Mi')for z in neg)
    if high[0]<=low[0]:return dict(reason='nonpositive_score_gap')
    out=[]
    diff=False
    for u,v in product(sorted(pos,key=lambda t:t[2]),sorted(neg,key=lambda t:t[2])):
        if (u[0],u[1]=='Mf')!=high or (v[0],v[1]!='Mi')!=low or u[3].strip()==v[3].strip():continue
        diff=True
        if len(u[3])<=2500:
            return dict(H=h(u[3]),R=h(v[3]),h=len(u[3]),r=len(v[3]),hi=u[0],lo=v[0],d=len(u[3])-len(v[3]),s=v[1],pos=u[1])
    return dict(reason='no_chosen_within_character_limit' if diff else 'no_distinct_text_pair')
def derive(store):
    wanted=read(C/'cross.json');meta=read(C/'attribution.json')
    for src in (wanted,meta):
        for path,v in src['inputs'].items():assert h((P/path).read_bytes())==v
    assert wanted['rows']==h((C/'cross-rows.json').read_bytes())
    raw=[read(B/'iter1'/('1_'+k+'_judgement.json'))for k in ['chosen','rejected','future']]
    original=read(C/'cross-rows.json')
    ref=[iter((B/f/'train.json').read_bytes().splitlines())for f in ('iter1/D1','iter1_future_tie_charcap_distinct/D2')]
    unique=collections.Counter(q['prompt']for q in raw[0])
    n_answers=0;invalid=0;selected=[];voters=read(C/'archived-139.json')
    dd={x['i'] for x in voters};assert len(dd)==139
    for i,(c,p,f,rec) in enumerate(zip(*raw,original,strict=True)):
        assert c['prompt']==p['prompt']==f['prompt'] and rec['i']==i and rec['single']==(unique[c['prompt']]==1)
        a,b,d=(parse(t,src)for t,src in zip([c,p,f],['Mi','M0','Mf']))
        n_answers+=21;invalid+=21-len(a)-len(b)-len(d)
        u,v,w,z=choose(a,b,[]),choose(a,b,d),choose(a,[],[]),choose(a,[],d)
        assert [u,v,w,z]==[rec[k]for k in ('D1','D2','D1_no_past','D2_no_past')],i
        for it,pair in zip(ref,[u,v]):
            if 'd'in pair:
                e=json.loads(next(it))
                assert e['prompt']==c['prompt'] and (pair['H'],pair['R'])==tuple(h(e[tag][2]['content'])for tag in ['chosen','rejected'])
        if 'd'not in u:classification='neither'
        elif 'd'not in w:classification='added'
        elif u==w:classification='same'
        else:
            assert u['H']==w['H']
            classification='replace_R'
        assert rec['g']==classification
        if 'd'in u and 'd'in v: assert u['R']==v['R'] and u['r']==v['r']
        if 'd'in v:
            assert rec['route']==('current' if v['pos']=='Mi' else ('strict' if v['hi']>max(t[0]for t in a) else 'tie5' if v['hi']==5 else 'tie_other'))
        if 'd' in u and 'd'in v and u['H']!=v['H'] and u['hi']==v['hi']:
            assert v['pos']=='Mf'
            rr=next(x[3].strip() for x in a+b if h(x[3])==v['R'])
            pool=[(j,h(txt),len(txt))for score,src,j,txt in d if score==v['hi'] and len(txt)<=2500 and txt.strip()!=rr]
            k,key,L=min(pool,key=lambda tup:(abs(tup[2]-u['h']),tup[0]))
            assert pool[0][1]==v['H'] and abs(L-u['h'])<=abs(v['h']-u['h'])
            selected.append(dict(i=i,slot=k,match=key,orig=v['H'],parent=u['H'],parent_L=u['h'],orig_L=v['h'],alt_L=L,
                                 r=v['r'],n=len(pool),single=rec['single'],audited=i in dd))
    assert all(next(g,None)==None for g in ref)
    assert len(selected)==3832 and sum(z['audited']for z in selected)==139
    put('matched-index.json',selected)
    return original,meta,wanted,dict(n=n_answers,discarded=invalid,selections=4*len(original),n_bound=[sum('d'in it[key] for it in original) for key in ('D1','D2')])
def rates(rows,panel,q):
    for tag in ('all','singleton','replace_R','same','added','neither'):
        ix={x['i']for x in rows if tag=='all' or tag==x['g'] or tag=='singleton' and x['single']}
        ys=panel[tag];assert ys['n']==len(ix)
        common={i for i in ix if 'd'in rows[i]['D1']and 'd'in rows[i]['D2']}
        for name,field in [('D1','D1'),('D2','D2'),('D2_no_past','D2_no_past'),('shared_fallback','D2'),('D2_fallback','D2')]:
            items={}
            for i in ix:
                m=rows[i];item=m[field]
                if 'd'not in item:continue
                if (name=='shared_fallback' and 'd'in m['D1_no_past']) or (name=='D2_fallback' and 'd'in m['D2_no_past']):
                    item=m['D2_no_past']
                    if 'd'not in item: continue
                items[i]=item
            y=ys[name];assert y['n']==len(items)
            if not items:continue
            assert y['past']==sum(t['s']=='M0'for t in items.values())
            assert y['gap1']==sum(t['hi']-t['lo']==1 for t in items.values())
            assert y['future']==sum(t['pos']=='Mf'for t in items.values())
            diff=[t['h']-t['r']for t in items.values()]
            assert y['signed']==sum(diff) and y['absolute']==sum(map(abs,diff))
            assert y['near']==sum(abs(t)<=100 for t in diff) and y['gt100']==sum(t>100 for t in diff)
        if not common:continue
        for metric in ['signed','abs','long','near','pos','neg']:
            cell=q[tag]['measures'][metric]
            def value(i,k):
                u=rows[i][k];x=u['h']-u['r']
                return {'signed':x,'abs':abs(x),'long':int(x>100),'near':int(abs(x)<=100),'pos':u['h'],'neg':u['r']}[metric]
            a={i:value(i,'D1') for i in ix if 'd'in rows[i]['D1']}
            b={i:value(i,'D2') for i in ix if 'd'in rows[i]['D2']}
            avg=F(sum(a.values()),len(a));after=F(sum(b.values()),len(b))
            terms=collections.Counter()
            for i in a.keys()|b.keys():
                if i in common:
                    x,y=rows[i]['D1'],rows[i]['D2']
                    kind='same' if x['H']==y['H'] else ('tie' if rows[i]['route'].startswith('tie') else 'strict')
                else:kind='entry' if i in b else 'exit'
                terms[kind]+=F(b.get(i,avg)-a.get(i,avg),len(b))
            assert sum(terms.values())==after-avg
            assert abs(float(after-avg)-cell['delta'])<1e-10
            for k,z in cell['components'].items():assert abs(float(terms[k])-z)<1e-10
def opinions(m):
    d=read(E/'dream-opportunity-20261216/rows.json');s=read(E/'dream-pair-shift-20261216/rows.json')
    rows=read(C/'archived-139.json')
    for r in rows:
        i=str(r['i'])
        for k in 'HB':
            a=d[i]['counts'][k+'R']
            assert r[k+'K']==('+'if a['win'] else '-'if a['loss']else '?')
            assert r[k]==d[i]['votes'][k]
        assert r['R']==d[i]['votes']['R'] and r['dpos']==(s[i]['margin']>0)
    for g,lst in m.items():
        for tag,cell in lst['cells'].items():
            group=[r for r in rows if (g=='all'or r['side']==g) and r['HK']+r['BK']==tag]
            assert len(group)==cell['n'] and sum(r['dpos']for r in group)==cell['positive_margin']
            assert sum(r['H']==r['B']=='NN'for r in group)==cell['both_group_no']
            assert sum(r['H']==r['B']=='YY'for r in group)==cell['both_group_yes']
            assert sum(r['R']=='YY' for r in group)==cell['R_doublepass']
def run():
    rows,meta,spec,measurement=derive(None)
    rates(rows,spec['strata'],meta['panels']);opinions(meta['paired'])
    files=[C/s for s in ['attribution.json','archived-139.json','cross-rows.json','cross.json','matched-index.json']]+[A/'LENGTH.md',Path(__file__)]
    measurement.update(ok=True,panels=6,components=30,old_rows=139,pins={str(f.relative_to(P)):h(f.read_bytes()) for f in files})
    put('verification.json',measurement);print('second implementation verified',measurement)
if __name__=='__main__':run()
