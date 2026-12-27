"""Generate prospective fixtures from semantic records without model output."""
import random,math,re
from datetime import date,timedelta
from common import FAMILIES,SEED,digest
OPEN=[
'Invent a playful title and opening line for a museum exhibit about misplaced mittens.',
'Propose two contrasting color palettes for a small reading nook and explain your choices.',
'Write a four-line invitation to a neighborhood moon-viewing picnic.',
'Suggest several names for a bookshop on a canal and describe the feeling each conveys.',
'How might a teacher make a lesson about shadows memorable for a mixed-age class?',
'Imagine a conversation between a sundial and a kitchen timer during a rainstorm.',
'Offer different ways to welcome a new player into a community board game evening.',
'Describe a fictional town where every street is named after a sound.',
'Sketch two possible endings for a story about a lost theater ticket.',
'What would make a friendly postcard from a floating library fun to read?',
'Create a metaphor for patiently untangling a ball of yarn and explain why you chose it.',
'Plan an informal event celebrating repaired household objects; give a few options.'
]
NAMES=[('Amber','Cedar'),('Coral','Olive'),('Pearl','Slate'),('Aspen','Hazel'),
       ('Flint','Birch'),('Maple','Beryl'),('Onyx','Jade'),('Agate','Topaz')]
ITEMS=[('bead','disk'),('gear','lens'),('reed','tube'),('loop','coil'),
       ('bolt','plug'),('wire','clip'),('link','hook'),('tile','ring')]
PATTERNS={
'add':['Ledger entry: {a}+{b}. Supply the combined quantity.',
       'A register records a credit of {a} crates and another of {b} crates. Report their sum.'],
'subtract':['Difference entry: {a}−{b}. Supply the net quantity.',
            'For the calculation {a}−{b}, enter the difference.'],
'remainder':['Residue entry: {a} modulo {b}. Supply the least nonnegative residue.',
             'A drum advances {a} ticks, restarting its count at every {b} ticks. How many ticks remain past its last restart?'],
'gcd':['Divisor entry: gcd({a},{b}). Supply the positive greatest common divisor.',
       'A gauge must divide spans of {a} and {b} millimetres exactly. What is the greatest integer gauge size?']}
OP={'add':int.__add__,'subtract':int.__sub__,'remainder':int.__mod__,'gcd':math.gcd}
def make_numbers(f,i,rng,occupied,old_numbers):
    digits=(2,3,4,2,3,4,2,2)[i]
    lo,hi=10**(digits-1),10**digits-1
    for _ in range(100000):
        b=rng.randint(lo,hi-8);a=rng.randint(b+3,hi-4);other=a+rng.choice([-3,-2,-1,1,2,3])
        if other<=b:continue
        values=[OP[f](u,b) for u in (a,other)]
        if values[0]==values[1] or len(str(values[0]))!=len(str(values[1])):continue
        if f=='remainder':
            divs=[u//b for u in (a,other)]
            if (i%4 in (1,2) and min(divs)<2) or (i%4 in (0,3) and max(divs)!=1):continue
        if f=='gcd' and i%4 in (1,2) and min(values)<2:continue
        keys={tuple(sorted((u,b))) for u in (a,other)}
        if keys&occupied or any(b in ns and (a in ns or other in ns) for ns in old_numbers):continue
        occupied.update(keys)
        return [PATTERNS[f][i%2].format(a=u,b=b) for u in (a,other)],list(map(str,values)),digits
    raise RuntimeError('no unexposed arithmetic source')
def make_rule(f,i):
    yes,no=NAMES[i];f1,f2=ITEMS[i];yes_first=i%2==0
    if f=='conjunction':
        yescl=f'Assign {yes} when both {f1} and {f2} are marked.'
        nocl=f'Assign {no} in every other case.'
        states=[['on','on'],['off','off' if i in (2,6) else 'on']]
        if i%2:states[1].reverse()
        inst=[f'Sample marks: {f1}={a}; {f2}={b}.' for a,b in states]
    else:
        lo=date(2041+i,2+i,4+i);hi=lo+timedelta(days=21+i)
        yescl=f'Assign {yes} to stamps in the inclusive window {lo} through {hi}.'
        nocl=f'Assign {no} to stamps outside the window.'
        inside=[lo,hi,lo+timedelta(days=4),hi-timedelta(days=3)][i%4]
        outside=lo-timedelta(days=1) if i%2==0 else hi+timedelta(days=1)
        inst=[f'Sample stamp: {d}.' for d in (inside,outside)]
    rule=' '.join([yescl,nocl] if yes_first else [nocl,yescl])
    words=[(rule+'\n'+s if i%4<2 else s+'\n'+rule)+'\nWhich label applies to the sample?' for s in inst]
    return words,[yes,no],None
def build(old_numbers):
    qrows=[];targets=[];truth=[];sources=[];used=set()
    for f in FAMILIES:
        for i in range(8):
            sid=digest(f'{SEED}/independent/{f}/{i}')[:20];rng=random.Random(int(sid,16))
            if f in OP:qs,values,width=make_numbers(f,i,rng,used,old_numbers)
            else:qs,values,width=make_rule(f,i)
            # Counterbalance relation, gold slot, and text length within each family.
            order=list(map(int,values)) if f in OP else values
            if (order[0]>order[1])!=bool(i%2):qs.reverse();values.reverse()
            slot=(i//2)%2
            answers=values[::-1] if slot else values[:]
            choices=[('Recorded result: ' if f in OP else 'Assigned label: ')+v+'.' for v in answers]
            sources.append(dict(source=sid,family=f,width=width,form=i%2,repeat=False))
            for j,q in enumerate(qs):
                spellings={'primary':q}
                if f=='subtract':spellings['ascii']=q.replace('−','-')
                for label,surface in spellings.items():
                    uid=digest(f'{sid}/{j}/{label}')[:20]
                    qrows.append(dict(id=uid,question=surface))
                    targets.append(dict(id=uid,candidates=choices))
                    truth.append(dict(id=uid,source=sid,variant=j,surface=label,value=values[j],slot=answers.index(values[j])))
    for f in FAMILIES:
        next(s for s in sources if s['source']==min(t['source'] for t in sources if t['family']==f))['repeat']=True
    return (sorted(qrows,key=lambda t:t['id']),sorted(targets,key=lambda t:t['id']),
            sorted(truth,key=lambda t:t['id']),sorted(sources,key=lambda t:t['source']))
