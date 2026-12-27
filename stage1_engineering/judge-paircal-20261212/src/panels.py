"""Label-free manifests, sealed-hash joins, and offline outcome calculation."""
from pc import *
from itertools import combinations
from concurrent.futures import ThreadPoolExecutor
from scipy.stats import binom
import random

def packet_check():
    hard(file(Q/'protocol-draft.json')==PAIR and file(U/'supplement.json')==DIVERSE)
    hard(read(Q/'formal/independent.json')['passed'] and read(U/'independent.json')['passed'])
    safety=guard()
    iq={r['pair_id']:r for r in rows(Q/'pair-index.jsonl')}
    meta=read(Q/'private/labels.json')
    hard(len(iq)==975 and iq.keys()==meta.keys())
    old=read(Q/'formal/pairs-T3.json')
    hard(old.keys()==meta.keys())
    for pid,r in iq.items():
        for i,k in enumerate(r['keys']):
            unit,j=safety.index[k]
            hard(unit['cohort']==('sealed' if r['panel']=='closed' else r['panel']) and unit['question']==r['question_sha256'] and unit['targets'][j]==r['candidate_sha256'][i])
        hard(old[pid]['group']==r['group'] and r['panel']==old[pid]['panel'])
    def bind(t):
        pid=t['pair_id'];o=t['order'];r=iq[pid]
        hard(o in ('AB','BA') and t['panel']==r['panel'] and t['keys']==(r['keys'] if o=='AB' else r['keys'][::-1]))
        path=Q/'formal/inputs'/(pid+'-'+o+'.npz')
        with np.load(path,allow_pickle=False) as z:
            x,m=z['ids'].tolist(),z['mask'].tolist()
        p=list(range(len(x)))
        hard(len(x)==t['physical'] and sum(m)==t['attended'] and len(x)+224<=4096)
        hard((pp.tid_hash(x),hh(bytes(m)),pp.tid_hash(p))==(t['ids_i32le_sha'],t['mask_u8_sha'],t['rope_i32le_sha']))
        return (pid,o,r['panel'],len(x),layout_binding(x,m,p))
    with ThreadPoolExecutor(6) as tp:
        bindings=list(tp.map(bind,rows(Q/'layout-bindings.jsonl')))
    hard(len(bindings)==1950)
    sup=read(U/'supplement.json');keep=read(U/'allowed.json')
    hard(len(keep)==132 and set(keep).isdisjoint(sup['removed_keys']))
    hard(all(hh(t.encode())==sup['retained_candidate_text_sha256'][k] for k,t in keep.items()))
    hard(all(file(V/k)==h for k,h in sup['source_hashes'].items()))
    admitted=read(U/'admission.json')
    hard(admitted['protocol']==DIVERSE and file(U/'inputs/comparison.json')==read(U/'inputs/comparison.seal')['sha256'])
    signed=rows(U/'release/comparison-layouts.jsonl')
    hard(file(U/'release/comparison-layouts.jsonl')==admitted['files']['release/comparison-layouts.jsonl'])
    opening=read(U/'inputs/comparison.json')
    for v,t in zip(opening,signed,strict=True):
        x,m,p=v['ids'],v['mask'],v['pos']
        hard(v['layout']==t and t['request_id']==v['key'] and t['pair_id'] not in sup['removed_pairs'])
        hard([pp.tid_hash(z) for z in (x,m,p)]==t['binding'] and len(x)+224<=4096)
        hard([hh(keep[t[k]].encode()) for k in ('a','b')]==t['texts'])
        bindings.append((t['pair_id'],t['order'],'diverse',len(x),layout_binding(x,m,p)))
    hard(len(bindings)==2552 and len({(p,o) for p,o,*_ in bindings})==2552)
    ev={};n=Counter();mx=Counter()
    for pid,o,k,l,h in bindings:
        n[k]+=1;mx[k]=max(mx[k],l+224)
        r=ev.setdefault(pid,dict(panel=k,n=l,layout={}))
        hard(r['n']==l and r['panel']==k)
        r['layout'][o]=h
    hard(n==dict(public=544,anchor=8,pool=630,closed=768,diverse=602))
    hard(all(set(v['layout'])=={'AB','BA'} for v in ev.values()))
    hard(set(ev)==set(old)|set(diverse()))
    write('inputs/eval-layouts.json',ev)
    write('checks/eval-bindings.json',dict(counts=n,max_plus224=mx,physical_replays=len(bindings),safety=True))
    return n

def diverse():
    return {r['pair_id']:r for r in read(U/'edges-T3.json')}
def cross(r):return not r['brief'] and not r['same_source']
def consensus(r):return r['votes'] is not None and r['votes'][0]*r['votes'][1]==1
def closed_set():
    labels=read(Q/'private/labels.json')
    base=read(Q/'formal/pairs-T3.json')
    cells=defaultdict(list)
    for pid,v in labels.items():
        if 'variant' in v:cells[v['source']].append((pid,v))
    data=[]
    for key in sorted(cells):
        views=sorted(cells[key],key=lambda v:v[1]['variant'])
        hard([v['variant'] for _,v in views]==[0,1])
        hard(len({(v['style'],v['family']) for _,v in views})==1)
        a=views[0][1]
        prev=all(pp.correct(base[k]['delta'],v['winner']) for k,v in views)
        data.append(dict(source=key,views=[(k,v['winner']) for k,v in views],dual=a['style'].startswith('dual_'),natural=a['style']=='natural_cot',discrete=a['family'] in ('xor','majority','checksum'),base=prev))
    hard(len(data)==192 and [sum(x[k] for x in data) for k in ('dual','discrete','natural','base')]==[96,96,48,100])
    return data
def public_set():
    labels=read(Q/'private/labels.json');refs=read(SUP/'control-rows.json')
    old=read(Q/'formal/pairs-T3.json')
    data=sorted([dict(**r,pid=k,untrained=old[k]['correct'],raw=refs['raw_D']['public']['1']['per_pair'][r['source']][0],cal=refs['Cal_D']['public']['1']['per_pair'][r['source']][0]) for k,r in labels.items() if 'short' in r],key=lambda x:int(x['source'].split('-')[-1]))
    hard(len(data)==272 and [sum(x[k] for x in data) for k in ('short','near','long','raw','cal','untrained')]==[107,69,165,195,213,208])
    return data
def lower(flags,control):
    hard(len(flags)==len(control)==272)
    ds=[int(x)-int(y) for x,y in zip(flags,control)]
    rng=random.Random(20261130)
    return float(np.quantile([sum(rng.choices(ds,k=272))/272 for _ in range(10000)],.05,method='linear'))
def closed_gate(n,dual,disc,nat,gain,loss):
    hard(n==100+gain-loss)
    p=float(binom.sf(gain-1,gain+loss,.5))
    return n>=168 and dual>=84 and disc>=84 and nat>=42 and gain-loss>=22 and p<=.05
def public_gate(short,near,long,anchors,raw_lo,cal_lo,pair_lo,valid,flips):
    return (short>=61 and near>=47 and long>=141 and anchors==8 and raw_lo>0 and cal_lo>-.08
            and pair_lo>-.03 and valid>=259 and flips<=54)
def pool_gate(pass10,flips,wide,fw,same,dwide,dfw,matches):
    return (pass10>=6 and flips<=157 and wide>=63 and 5*fw<=wide
            and same>=116 and dwide>=78 and 5*dfw<=dwide and matches>=29)
def sign(v):return int(v>0)-int(v<0)
def pair(ab,ba):
    if ab is None or ba is None:return dict(delta=None,order_class='invalid',f=None,r=None)
    hard(len(ab)==len(ba)==2 and all(math.isfinite(v) and 0<=v<=5 for v in (*ab,*ba)))
    f,r=ab[0]-ab[1],ba[0]-ba[1]
    return dict(delta=pp.gap(ab,ba)[0],order_class=pp.order_class(f,r),f=f,r=r)
def read_gate(stage,n,valid,z):
    totals={'closed':(768,730),'public':(544,518),'anchor':(8,8),'pool':(630,599),'diverse':(386,367)}
    fixed,floor=totals[stage]
    hard(n==fixed and len(z)==2*valid and 0<=valid<=n and all(0<=x<=1+1e-10 for x in z))
    return valid>=floor and min(z)>=.50 and math.fsum(z)/len(z)>=.90
def outcome(a,b,c,complete=True,healthy=True):
    return ('INCOMPLETE' if not complete else 'MODEL_INSTRUMENT_FAIL' if not healthy else
            'REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY' if a and b and c else 'STOP_SCIENTIFIC')
def score(e):
    labels=read(Q/'private/labels.json');pool=diverse()
    hard(e.keys()==labels.keys()|pool.keys())
    c=closed_set();public=public_set()
    cc=[all(pp.correct(e[p]['delta'],w) for p,w in v['views']) for v in c]
    count=lambda k:sum(a and b[k] for a,b in zip(cc,c))
    g=sum(a and not b['base'] for a,b in zip(cc,c));l=sum(not a and b['base'] for a,b in zip(cc,c))
    cs=[sum(cc),count('dual'),count('discrete'),count('natural'),g,l]
    flags=[pp.correct(e[r['pid']]['delta'],r['winner']) for r in public]
    ac=sum(int(e[k][side] is not None and sign(e[k][side])==(1-2*x['winner'])*(1 if side=='f' else -1)) for k,x in labels.items() if x.get('source','').startswith('anchor-') for side in ('f','r'))
    pc=[sum(f and x[j] for f,x in zip(flags,public)) for j in ('short','near','long')]+[ac]+[lower(flags,[x[j] for x in public]) for j in ('raw','cal','untrained')]+[sum(e[x['pid']]['delta'] is not None for x in public),sum(e[x['pid']]['order_class']=='opposite' for x in public)]
    from collections import defaultdict
    vals=defaultdict(dict)
    for x in rows(Q/'pair-index.jsonl'):
        if x['panel']=='pool':vals[x['group']][tuple(x['slots'])]=e[x['pair_id']]['delta']
    slots={x['id']:x['slots'] for x in read(E/'judge-verify-then-score-20261206/public/truth.json')['pool']}
    feasible=set(read(SUP/'cohorts.json')['feasible_pool_ids'])
    hard(len(vals)==15 and len(feasible)==10)
    gs={k:pp.group_stats(v,slots[k]) for k,v in vals.items()}
    wide=sum(gs[k]['both_wide'] for k in feasible)
    def subset(a,votes):
        b=[k for k in a if k in votes and consensus(votes[k])]
        w=[k for k in a if e[k]['delta'] is not None and abs(e[k]['delta'])>=.30]
        tally=Counter(e[k]['order_class'] for k in a)
        return dict(n=len(a),flips=tally['opposite'],invalid=tally['invalid'],strict_same=tally['same'],ties=tally['tie'],
                    wide=len(w),wide_flips=sum(e[k]['order_class']=='opposite' for k in w),
                    consensus=len(b),matches=sum(e[k]['delta'] is not None and e[k]['delta']*votes[k]['votes'][0]>0 for k in b))
    a=subset([x['pair_id'] for x in rows(Q/'pair-index.jsonl') if x['panel']=='pool'],read(Q/'formal/blind-join.json'))
    ds={k:subset([i for i,t in pool.items() if pred(t)],pool) for k,pred in [('different',cross),('default',lambda v:not v['brief']),('all',lambda v:True),('brief',lambda v:v['brief'])]}
    z=ds['default']
    hard([a['n'],a['consensus'],z['n'],z['consensus'],ds['brief']['n'],ds['different']['n']]==[315,43,193,39,108,169])
    ps=[wide,a['flips'],a['wide'],a['wide_flips'],z['strict_same'],z['wide'],z['wide_flips'],z['matches']]
    gates=[closed_gate(*cs),public_gate(*pc),pool_gate(*ps)]
    return dict(closed=cs,closed_detail=subset([k for c1 in c for k,_ in c1['views']],{}),
        closed_exact_p=float(binom.sf(g-1,g+l,.5)),public=pc,public_correct=sum(flags),
        public_detail=subset([v['pid'] for v in public],{}),pool=ps,pool_detail=a,
        diverse=ds,gates=gates,content_only_route=outcome(*gates))
if __name__=='__main__':
    print(packet_check())
    archive={**read(Q/'formal/pairs-T3.json'),**diverse()}
    control=score(archive)
    write('checks/control.json',control);print(control)

def terminal(receipts):
    """CPU reduction after native row verification and sealing. No admission side effects."""
    expected=read(D/'inputs/eval-layouts.json')
    if set(receipts)!={(k,o) for k in expected for o in ('AB','BA')}:return dict(route='INCOMPLETE')
    z=defaultdict(list);n=Counter();valid=Counter();scores={};sensitivity={}
    ds=diverse()
    for pid,r in expected.items():
        k=r['panel'];orders=[]
        if k=='diverse' and ds[pid]['brief']:k='brief'
        for o in ('AB','BA'):
            v=receipts[pid,o]
            if v['physical_sha']!=r['layout'][o] or not v['verified']:return dict(route='INCOMPLETE')
            n[k]+=1;orders.append(v['marks'])
            if v['marks'] is not None:
                hard(len(v['marks'])==2)
                valid[k]+=1;z[k].extend(m['Z'] for m in v['marks'])
        for t,output in [('u3',scores),('u1',sensitivity)]:
            output[pid]=pair(*[None if v is None else [x[t] for x in v] for v in orders])
    health={k:read_gate(k,n[k],valid[k],z[k]) for k in n if k!='brief'}
    primary=score(scores)
    return dict(route=outcome(*primary['gates'],healthy=all(health.values())),primary=primary,diagnostic=score(sensitivity),health=health,valid=valid)

