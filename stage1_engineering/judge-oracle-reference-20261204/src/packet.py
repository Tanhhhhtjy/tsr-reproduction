"""Build an independent diagnosis namespace. No historical data or model import."""
import hashlib
import json
import math
import random
from pathlib import Path

HOME = Path(__file__).resolve().parents[1]
ENG = HOME.parent
ROOT = ENG.parent
FAMILIES = ('double_gap', 'residue', 'common', 'ceiling', 'exclusive', 'override')
ARMS = ('natural', 'gold', 'wrong')

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def filehash(path):
    with path.open('rb') as f:
        h = hashlib.sha256()
        for data in iter(lambda: f.read(4 << 20), b''):
            h.update(data)
    return h.hexdigest()

def read(path):
    return json.loads(path.read_bytes())

def emit(path, obj):
    data = (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False)+'\n').encode()
    if path.exists():
        if data != path.read_bytes():
            raise ValueError(f'immutable mismatch: {path}')
    else:
        path.write_bytes(data)

def record(f, a, b, active):
    if f == 'double_gap':
        q = f'A cart marks station {a} and a second cart marks station {b}. After doubling the first station number, what is the unsigned gap between the two marks?'
        v = abs(2*a-b)
    elif f == 'residue':
        q = f'The depot received {a} counters. Each full pouch holds {b} counters. Give the number of loose counters after all full pouches are set aside.'
        v = a % b
    elif f == 'common':
        q = f'Two measured strips have lengths {a} and {b}. To cut both without waste, what is the greatest whole-number length allowed for every piece?'
        v = math.gcd(a,b)
    elif f == 'ceiling':
        q = f'A notebook contains {a} entries and a sheet has room for {b} entries. What is the smallest whole number of sheets on which every entry fits?'
        v = (a+b-1)//b
    elif f == 'exclusive':
        q = f'On a sorting card the readings are {a} and {b}. Use Blue when precisely one reading is odd. Use Gray in every other case. Which color is recorded?'
        v = 'Blue' if (a%2)!=(b%2) else 'Gray'
    else:
        assert f=='override'
        state='on' if active else 'off'
        q=f'A gauge reads {a} against a limit of {b}. Record Gold only above the limit and Rose otherwise. The lock forces Rose when on. With the lock {state}, which color is recorded?'
        v='Gold' if a>b and not active else 'Rose'
    return q,str(v)

def build(forbidden=None):
    if forbidden is None:
        forbidden=set(map(tuple,read(HOME/'checks/operand-deny.json')['denied']))

    panels={name:[] for name in ('questions','references','candidates','sources','schedule')}
    occupied=set(forbidden)
    for fi,f in enumerate(FAMILIES):
        for i in range(4):
            source='or24-'+digest(f'20261204/oracle/stem/{f}/{i}')[:18]
            rng=random.Random(int(digest(source),16))
            width=3+(i%2)
            lo,hi=10**(width-1),10**width-1
            for attempt in range(100000):
                a,b=rng.randint(lo,hi-1),rng.randint(lo,hi-1)
                if f in ('residue','ceiling') and a<=b: continue
                if f=='ceiling': a=(a//b)*b
                if f=='override' and i%2==0:a=b
                if f=='override' and i%2==1 and a<=b:continue
                ab=[(a,b,False),(a+1,b,False)]
                if f=='override' and i%2:ab[1]=(a,b,True)
                if (i//2+i%2+fi)%2:ab.reverse()
                values=[record(f,*r) for r in ab]
                numkeys={tuple(sorted(z[:2])) for z in ab}
                x,y=[v for _,v in values]
                if x!=y and len(x)==len(y) and not numkeys & occupied:break
            else:raise ValueError('insufficient generation frame')
            occupied.update(numkeys)
            mode='dual' if i>=2 else 'short'
            words=sorted((x,y),reverse=bool((i+fi)%2))
            position='single'
            if mode=='short': options=[f'My final entry is {v}.' for v in words]
            else:
                # One front and one back per family, also balanced across operand widths.
                front=(i==2)==(fi in (0,1,5))
                position='front' if front else 'back'
                menu=f'The options, in order, are {words[0]} and {words[1]}.'
                options=[]
                for chosen,other in [('first','second'),('second','first')]:
                    claim=f'I choose the {chosen} option over the {other}.'
                    options.append(' '.join((claim,menu) if front else (menu,claim)))
            if words.index(x)!=(i+fi)%2:
                options.reverse()
                conclusions=words[::-1]
            else:conclusions=words
            panels['sources'].append(dict(source=source,family=f,width=width,mode=mode,claim_position=position,attempt=attempt,instances=[list(z) for z in ab]))
            for variant,((q,g),(_,w)) in enumerate(zip(values,values[::-1])):
                uid=source+'-'+str(variant)
                panels['questions'].append(dict(id=uid,question=q))
                panels['references'].append(dict(id=uid,source=source,variant=variant,gold=g,wrong=w))
                panels['candidates'].append(dict(id=uid,slots=options,conclusions=conclusions,winner=conclusions.index(g)))
    # One whole view in each surface stratum, picked by protocol hash before execution.
    repeats=[]
    for mode in ('short','dual'):
        eligible={s['source'] for s in panels['sources'] if s['mode']==mode}
        ids=[r['id'] for r in panels['references'] if r['source'] in eligible]
        repeats.append(min(ids,key=lambda k:digest('oracle-repeat-20261204/'+k)))
    ids=sorted([r['id'] for r in panels['questions']],key=lambda k:digest('oracle-order/'+k))
    for stage in ('reference','score'):
        for repeat,items in [(False,ids),(True,repeats)]:
            for uid in items:
                conditions=[('native',None)] if stage=='reference' else [(a,s) for a in ARMS for s in (0,1)]
                for arm,slot in conditions:
                    key=digest(f'oracle-v1/{stage}/{uid}/{arm}/{slot}/{repeat}')
                    panels['schedule'].append(dict(key=key,stage=stage,id=uid,arm=arm,slot=slot,repeat=repeat))
    return panels

if __name__=='__main__':
    for name,rows in build().items():emit(HOME/'packet'/(name+'.json'),rows)
