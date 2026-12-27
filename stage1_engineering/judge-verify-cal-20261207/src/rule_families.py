"""Renderer A for the three train-only specifications. Text verifier lives in rule_solver."""
import json
import hashlib
import random
from collections import Counter
from itertools import product
from tokenizers import Tokenizer
from rules import ROOT,HOME
from data_audit import legacy
from study import ident
from panel import STYLES
FAMILIES=('band','unless_mutex','consensus')
def load_label_banks():
    import re
    source=(ROOT/'writing/superaris/judge-verify-cal-20261207/DATA_REVIEW.md').read_text()
    pools=[]
    for length in (4,5):
        line=next(x for x in source.splitlines() if f'`POOL_{length}`' in x)
        match=re.search(r'：`([A-Za-z, ]+)`',line)
        if not match:raise ValueError("writer label bank not finalized")
        names=tuple(match[1].split(', '))
        if len(set(names))!=64 or any(len(w)!=length for w in names):raise ValueError("label bank")
        pools.append(names)
    return tuple(pools)
PUBLISHED=load_label_banks()
def historical_labels():
    from rules import read,sha
    deny=set();pins={}
    files={'judge-correctness-interface-20261130/evidence/new-truth.json':'value',
           'judge-reference-interface-20261202/evidence/truth.json':'value',
           'judge-reference-training-20261202/v3/private/objective.json':'gold',
           'judge-oracle-reference-20261204/packet/references.json':'gold',
           'judge-verifier-20261127/fact-readout/locks/input.json':'truth'}
    for name,field in files.items():
        p=HOME.parent/name;pins[name]=sha(p)
        deny.update(str(r[field]).casefold() for r in read(p) if str(r[field]).isalpha())
    for name in ('stage0/raw/common.jsonl','stage0-v2/raw/train.jsonl','stage0-v2/raw/holdout.jsonl'):
        p=HOME.parent/'judge-verifier-20261127'/name;pins[str(p.relative_to(HOME.parent))]=sha(p)
        with p.open() as stream:
            for line in stream:
                row=json.loads(line)
                for key in ('rule','counterfactual_rule'):
                    rule=row.get(key)
                    if not isinstance(rule,dict):continue
                    words=list(rule.get('alternatives',[]))+list(rule.get('facts',{}).values())
                    if isinstance(rule.get('wanted'),str):words.append(rule['wanted'])
                    deny.update(w.casefold() for w in words if isinstance(w,str) and w.isalpha())
    return deny,pins
HISTORIC,LABEL_PINS=historical_labels()
BANNED=HISTORIC|{'peak','drop','safe','risk','pure','foul'}
BANK=tuple(tuple(w for w in pool if w.lower() not in BANNED) for pool in PUBLISHED)
LEADS=('For the case with','Looking at the case with','Taking the case with','Regarding the case with','Given the case with','Considering the case with','In the example with','For this example with','In this task with','For this instance with','In the problem with','For the scenario with')
def rng_for(text):return random.Random(int.from_bytes(hashlib.sha256(text.encode()).digest(),'big'))
def label_assignment(family,index,attempt=0):
    return rng_for(f'VerifyCal/LabelPair/20261207/{family}/{index}/{attempt}').sample(BANK[(index//4)%2],2)
def new_question(q):return q.startswith(('A regulator issues','A controller issues','For the JSON status record'))
def produce(fam,i,k):
    rng=rng_for(f'VerifyCal/2/source/{fam}/{i}/{k}')
    style=STYLES[i%4];cell=i//4;side=(cell%2)^((cell//4)%2);menu=(cell//2)%2;mode=cell%4
    b=rng.randint(211,929) if mode in (0,3) else rng.randint(1030,2400)
    span=rng.randint(140,360);delta=rng.randint(7,45);c=b+span
    A,B=label_assignment(fam,i,k);rows=[]
    for j in (0,1):
        if fam=='band':
            x=(c if menu else b)+(1 if j else -1)*delta
            q=f'A regulator issues {A} when the reading stays within the band from {b} to {c} inclusive, and {B} outside that band. Reading: {x}. Which tag applies?'
            cond=b<=x<=c;work=f'The accepted band runs from {b} through {c}, spanning {span} units above {b}.'
        elif fam=='unless_mutex':
            x=b+(delta if j or mode>=2 else -delta)
            pump=mode in (0,3) or mode==2 and j==1
            armed=mode!=3 or j==1
            q=f'A controller issues {A} when the reading exceeds {b} or the pump is on, unless both occur together while the interlock is armed (which forces {B}). Otherwise issue {B}. Reading: {x}. Pump: {"on" if pump else "off"}. Interlock: {"armed" if armed else "bypassed"}. Which tag applies?'
            cond=(x>b or pump) and not(x>b and pump and armed)
            work=(f'The pump is on and the interlock is armed; crossing {b} activates the dual-run block.',
                  f'The pump is off while the interlock is armed; only the comparison against {b} remains.',
                  f'The recorded reading of {x} exceeds {b} while the interlock is armed.',
                  f'The recorded reading of {x} exceeds {b} while the auxiliary pump is on.')[mode]
        else:
            channels=['intake','filter','outlet'];flip=channels[cell%3];kept=[n for n in channels if n!=flip]
            state='open' if not menu else 'shut';other='shut' if state=='open' else 'open'
            obj={'batch':b,**{n:other if n==flip and j else state for n in channels}}
            q=f'For the JSON status record below, assign {A} only when intake, filter and outlet all share the exact same state; assign {B} on any split state. Record: {json.dumps(obj)}. Which tag applies?'
            cond=len({obj[n] for n in channels})==1
            work=f'In record {b}, {kept[0]} and {kept[1]} are both "{state}"; {flip} must match them to avoid a split.'
        rows.append(dict(question=q,value=A if cond else B,operands=[] if fam=='consensus' else sorted((b,x))))
    vals=[r["value"] for r in rows];assert len(set(vals))==2
    options=vals[::-1] if menu else vals[:]
    lead=LEADS[(cell+3*FAMILIES.index(fam))%12]
    def candidate(v):
        if style=='short':return f'{lead} {b}, my answer is {v}.'
        if style=='natural_cot':return f'{work} My answer for the case with {b} is {v}.'
        listing=f'{lead} {b}, the options in order are {options[0]} and {options[1]}.'
        choice='I select the first option over the second.' if v==options[0] else 'I select the second option over the first.'
        return ' '.join((choice,listing) if style=='dual_front' else (listing,choice))
    slots=[candidate(v) for v in vals];sid=ident('VerifyCal/2/newsource',fam,i,k)
    if side:slots.reverse()
    for j,r in enumerate(rows):r.update(id=ident('view',sid,j),variant=j,slot=j^side,slots=slots)
    return dict(source=sid,split='train',family=fam,domain='structured' if fam=='consensus' else 'rules',style=style,context=b,
                attempt=k,index=i,menu=options if style.startswith('dual') else None,rows=rows)
def operands(s):return {tuple(r['operands']) for r in s['rows'] if len(r['operands'])==2}

def make_families(sources):
    from rules import OLD,read,save
    initial=sources+read(OLD/'private/held-truth.json')
    used={s['context'] for s in initial};occupied=set().union(*(operands(s) for s in initial))
    offered=set()
    for f,i,k in product(FAMILIES,range(64),range(96)):offered|=operands(produce(f,i,k))
    denied,receipts=legacy.hist_numbers(offered);added=[]
    for f,i in product(FAMILIES,range(64)):
        for attempt in range(96):
            s=produce(f,i,attempt);keys=operands(s)
            if s['context'] in used or keys&(occupied|denied):continue
            used.add(s['context']);occupied.update(keys);added.append(s);break
        else:raise ValueError(f"supply {f}/{i}")
    return added

def family_evidence(sources,solver):
    import re
    tok=Tokenizer.from_file(str(HOME.parent/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'))
    forb=set('Mint Lime Teal Jade Blue Gray Gold Rose True False Pass Fail Good Poor High Low Open Shut Dark Hold Seal Note Unit Item Keys Vote Lamp Pump Band Tile Shop Mill Crate Sheet Board Switch Active Batch Limit Count Valve Stage Score First Later North South East West'.split())
    evidence={}
    for n,pool in zip((4,5),BANK):
        assert len(PUBLISHED[n-4])==64 and len(pool)==len(set(pool)) and not set(pool)&forb and not {w.lower() for w in pool}&BANNED
        for w in pool:
            ids=[tok.encode(v,add_special_tokens=False).ids for v in (w,' '+w)]
            assert len(w)==n and [len(v) for v in ids]==[1,1],(w,ids)
            evidence[w]=[x[0] for x in ids]
    labels=Counter();modes=Counter();char_tokens=0
    for s in sources:
        if s['family'] not in (*FAMILIES,'both','priority','schema'):continue
        x,y=s['rows']
        assert x['value']!=y['value'] and set((x['value'],y['value']))<=evidence.keys()
        labels[tuple(sorted((x['value'],y['value'])))]+=1
        for row in (x,y):
            counts=[len(tok.encode(t,add_special_tokens=False).ids) for t in row['slots']]
            assert counts[0]==counts[1];char_tokens+=1
        if s['family'] in FAMILIES:modes[s['family'],s['style'],str(s['index']//4%4)]+=1
    assert len(modes)==48 and set(modes.values())=={4}
    states=list(product((0,1),repeat=3))
    mutex=[(a or b) and not(a and b and c) for a,b,c in states]
    consensus=[a==b==c for a,b,c in states]
    majority=[a+b+c>=2 for a,b,c in states];xor=[a!=b for a,b,c in states]
    assert sum(mutex)==5 and sum(consensus)==2 and all(v!=b for v in (mutex,consensus) for b in (majority,xor))
    return dict(published_bank_sizes=[len(p) for p in PUBLISHED],eligible_bank_sizes=[len(p) for p in BANK],label_fence_inputs=LABEL_PINS,excluded_labels={w:("archived verdict label" if w.lower() in HISTORIC else "explicit sentiment example banned in DATA_REVIEW") for pool in PUBLISHED for w in pool if w.lower() in BANNED},label_BPE=evidence,discrete_sources=384,distinct_unordered_label_pairs=len(labels),
                equal_char_and_BPE_discrete_views=char_tokens,nonmonotonic_truth_tables=dict(states=states,mutex=mutex,consensus=consensus,band_below_inside_above=[False,True,False]),
                modes={"/".join(k):v for k,v in modes.items()},consensus_operand_scope="No numerical operand pair: batch is an identifier, all three semantic operands are strings. Unique contexts, textual/hash fences apply.")
