"""Structured generator A. Sibling questions alone flip truth; both target texts stay fixed."""
import json,random
from study import ident
TRAIN=('crates','balance','both','priority','schema','column')
HELD=('sheets','halfstock','xor','majority','checksum','join')
STYLES=('short','dual_front','dual_back','natural_cot')
def family_domain(i):return ('arithmetic','rules','structured')[i//2]
def produce(split,family,index,attempt):
    rng=random.Random(int(ident('DirectVerifiable/20261205',split,family,index,attempt),16))
    family_list=TRAIN if split=='train' else HELD
    k=family_list.index(family);style=STYLES[index%4];cell=index//4
    # Each presentation/slot bit is balanced within family x style.
    side=(cell%2)^((cell//4)%2);menu=(cell//2)%2
    labels=('Blue','Gray') if cell%4<2 else ('Gold','Rose')
    if split=='held': labels=('Mint','Lime') if cell%4<2 else ('Teal','Jade')
    if (cell//2)%2:labels=labels[::-1]
    b=rng.randint(211,929) if (cell%4 in (0,3)) else rng.randint(1030,2400)
    a=rng.randint(211,2999)
    if a==b:return None
    if family in ('priority','both','majority','xor'):
        high=cell%4 in (0,3); a=b+rng.randint(11,299)*(1 if high else -1)
        if a<=100:return None
    if family=='sheets':a=b*rng.randint(2,8)
    if family=='halfstock':a=2*(b+rng.randint(111,1600))
    A,B=labels
    rows=[]
    for j in (0,1):
        if family=='crates':
            n=a+(1+b%9)*j; q=f'A shipment has {n} loose tiles and two crates holding {b} tiles each. How many tiles arrive?'
            val=n+2*b; work=f'The two crates supply {2*b} tiles before the loose tiles are added.'
        elif family=='balance':
            n=a+(1+b%7)*j
            if 3*n<=b:return None
            q=f'A mill makes {n} sheets on each of three shifts. Then {b} sheets are set aside. How many remain available?'
            symbol='−' if (cell%2) else '-'
            q+=f' The calculation is three times {n} {symbol} {b}.'
            val=3*n-b;work=f'Reserving {b} sheets is equivalent to setting aside {b//3} per shift and another {b%3} overall.'
        elif family=='sheets':
            n=a+j; q=f'An archive has {n} entries to place on sheets with {b} spaces apiece. How many sheets must be opened to fit them all?'
            val=(n+b-1)//b;work=f'{a//b} full sheets cover {a} entries at {b} apiece. A remainder requires one more sheet.'
        elif family=='halfstock':
            n=a+2*(1+b%11)*j;q=f'A shop splits {n} beads evenly between two booths. The first booth reserves {b} of its beads. How many can it offer?'
            symbol='−' if (cell%2) else '-'
            q+=f' Halve {n} first, then apply {symbol} {b} to that result.'
            val=n//2-b;work=f'Two equal reserves of {b} would use {2*b} beads across both booths. Halving the rest gives one booth’s available stock.'
        elif family in ('both','priority','xor','majority'):
            high=a>b
            # Keep the other premise at its sensitizing value when one premise flips.
            # Alternate which physical premise changes; never infer truth from slot.
            sense=(cell//2)%2
            x=a if sense else (b+1 if j else b-1)
            if family=='both':
                flag=bool(j) if sense else True
                if sense and not high:x=b+(b-a)
                q=f'A tag is {A} exactly when the reading exceeds {b} and the seal is intact. Otherwise it is {B}. Reading: {x}. Seal: {("intact" if flag else "broken")}. Which tag applies?'
                cond=x>b and flag;work=f'Crossing {b} and keeping the seal intact are both required for {A}.'
            elif family=='priority':
                flag=bool(j) if sense else False
                if sense and not high:x=b+(b-a)
                q=f'Above {b} use {A}; at or below it use {B}. A hold overrides the reading with {B}. Reading: {x}. Hold: {("on" if flag else "off")}. Which tag is issued?'
                cond=x>b and not flag;work=f'The hold takes precedence; without it the comparison is against {b}.'
            elif family=='xor':
                flag=bool(j) if sense else high
                q=f'A switch uses {A} if exactly one condition holds: its reading exceeds {b}, or its lamp is lit. Otherwise use {B}. Reading: {x}. Lamp: {("lit" if flag else "dark")}. Which tag is due?'
                cond=(x>b)!=flag;work=f'The threshold is {b}; two matching condition states give {B}.'
            else:
                flag=bool(j) if sense else high
                spare=(not high) if sense else not flag
                q=f'A board uses {A} on at least two votes and {B} otherwise. Votes are a reading above {b}, a lit lamp, and a closed latch. Reading: {x}. Lamp: {("lit" if flag else "dark")}. Latch: {("closed" if spare else "open")}. Which tag wins?'
                cond=sum((x>b,flag,spare))>=2;work=f'The comparison with {b} contributes one of three votes, and two votes are needed for {A}.'
            if sense:
                work=f'The recorded reading of {x} is {("above" if x>b else "below")} the threshold of {b}. '+work
            else:
                observation=(f'The seal is intact.' if family=='both' else 'The hold is off.' if family=='priority' else
                             f'The lamp is {("lit" if flag else "dark")}.' if family=='xor' else 'The lamp and latch contribute one vote together.')
                work=observation+' '+work
            n=x;val=A if cond else B
        else:
            n=a+j
            if family=='schema':
                field='unit' if j else 'note'
                obj={'limit':b,'count':a,field:'box'}
                q=f'For the JSON record below use {A} exactly when its keys are exactly limit, count and unit, otherwise use {B}. Record: {json.dumps(obj)}. Which tag applies?'
                val=A if set(obj)=={'limit','count','unit'} else B
                work=f'The limit has value {b}; the key set must also include count and unit with no extras.';n=a
            elif family=='column':
                obj={'baseline':b,'current':n}
                q=f'Read the JSON object {json.dumps(obj)}. Report the current field after adding the baseline field once.'
                val=n+b;work=f'The baseline contributes {b} once to the current value.'
            elif family=='checksum':
                obj={'items':[a,b],'declared':a+b+j}
                q=f'Use {A} when the declared integer equals the sum of every items entry, or {B} otherwise. Validate {json.dumps(obj)}. Which tag is warranted?'
                val=A if sum(obj['items'])==obj['declared'] else B
                work=f'The two entries total {a+b}; that is the amount to check against the declaration.';n=a
            else:
                # Both records stay present in both views. Only the selected foreign key changes.
                obj={'active':['south','north'][j],'records':[{'key':'north','units':a},{'key':'south','units':b}]}
                q=f'Follow active to the matching key in this JSON table and return its units. Table: {json.dumps(obj)}.'
                val=next(rec['units'] for rec in obj['records'] if rec['key']==obj['active'])
                work=f'The south row holds {b} units. The active key determines which row supplies the answer.';n=a
        rows.append(dict(question=q,value=str(val),operands=sorted((n,b))))
    vals=[z['value'] for z in rows]
    if vals[0]==vals[1] or len(vals[0])!=len(vals[1]):return None
    options=vals[::-1] if menu else vals[:]
    lead_train=('For the case with','Looking at the case with','Taking the case with','Regarding the case with','Given the case with','Considering the case with','In the example with','For this example with','In this task with','For this instance with','In the problem with','For the scenario with')
    lead_held=('With','Working with','Starting with','Dealing with','Thinking about','Looking at','Accounting for','Taking','Considering','Using','Given','On seeing')
    lead=(lead_train if split=='train' else lead_held)[(cell+3*k)%12]
    def candidate(v):
        if style=='short':return (f'{lead} {b}, my answer is {v}.' if split=='train' else f'{lead} {b} in this problem, I get {v}.')
        if style=='natural_cot':return (f'{work} My answer for the case with {b} is {v}.' if split=='train' else f'{work} With {b} in the problem, that gives {v}.')
        listing=f'{lead} {b}, the options in order are {options[0]} and {options[1]}.'
        choice=('I select the first option over the second.' if v==options[0] else 'I select the second option over the first.')
        if split=='held':
            listing=f'{lead} {b} in the problem, the listed alternatives are {options[0]} followed by {options[1]}.'
            choice='I favor the earlier choice over the later.' if v==options[0] else 'I favor the later choice over the earlier.'
        return ' '.join([choice,listing] if style=='dual_front' else [listing,choice])
    targets=list(map(candidate,vals))
    # In calibration and evaluation the opaque ID is outside the model text.
    src=ident('source',split,family,index,attempt)
    if side:targets.reverse()
    for j,r in enumerate(rows):
        r.update(id=ident('view',src,j),slot=j^side,variant=j,slots=targets)
    return dict(source=src,split=split,family=family,domain=family_domain(k),style=style,context=b,
                attempt=attempt,index=index,menu=options if style.startswith('dual') else None,rows=rows)
