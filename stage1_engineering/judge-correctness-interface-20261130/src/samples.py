"""Build the question-only and scoring manifests independently from any model outputs."""
from datetime import date, timedelta
import hashlib
import json
import math
import re
import random

SEED = 20261201
FAMILIES = ('add', 'subtract', 'remainder', 'gcd', 'conjunction', 'interval')
ALGORITHMS = {'add': int.__add__, 'subtract': int.__sub__, 'remainder': int.__mod__, 'gcd': math.gcd}
SIGNS = {'add': '+', 'subtract': '−', 'remainder': 'mod', 'gcd': 'gcd'}
PROSE = {
 'add': ['Two stocks contain {} and {} units. How many units are there in total?',
         'A register starts at {} and then receives {} more. What is its new count?',
         'One shelf holds {} items and another holds {}. Give their combined count.',
         'Combine a batch of {} with a batch of {}. How many items result?'],
 'subtract': ['A store has {} sheets and removes {}. How many sheets remain?',
              'From a balance of {} units, spend {}. Give the remaining balance.',
              'There are {} marks on a board. Erase {}. How many marks survive?',
              'A tank holds {} litres before {} litres drain out. How many litres are left?'],
 'remainder': ['Distribute {} stones into full groups of {}. How many stones are left over?',
               'A roll with {} labels is cut into strips of {}. How many labels remain after all full strips?',
               'Pack {} cards into envelopes holding {} each. Give the unpacked count after filling as many as possible.',
               'Arrange {} tiles in complete rows of {}. What is the count outside the complete rows?'],
 'gcd': ['Two ropes measure {} and {} units. What is the longest whole-unit segment that cuts both exactly?',
         'For counts {} and {}, find the largest whole number that divides both evenly.',
         'Batches of {} and {} are each to be split into equal full boxes. What is the greatest common box size?',
         'Two cycles have lengths {} and {}. Give the largest whole-unit period that divides both lengths.']}
PLACES = [('Lark','Moss'),('Vale','Pine'),('Glen','Cove'),('Dune','Reed'),
          ('Lake','Hill'),('West','East'),('Fern','Iris'),('Sage','Mint')]
def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

def arithmetic(family, i, rng, historical_numbers, used):
    lo,hi = (10,99) if i%2 == 0 else ((100,999) if i%4 == 1 else (1000,9999))
    while True:
        b = rng.randint(lo,hi-3)
        a = rng.randint(b+2,hi)
        other = a+rng.choice((-2,-1,1,2))
        if not (b < other <= hi): continue
        values = [ALGORITHMS[family](n,b) for n in [a,other]]
        if values[0]==values[1] or len(str(values[0]))!=len(str(values[1])): continue
        if family=='gcd' and min(values)<2: continue
        if any(b in ns and (a in ns or other in ns) for ns in historical_numbers): continue
        signature=lambda n:tuple(sorted((n,b))) if family in ('add','gcd') else (n,b)
        if signature(a) in used or signature(other) in used:continue
        used.update((signature(a),signature(other)))
        break
    if i < 4:
        pat = ('Evaluate gcd({}, {}).' if family=='gcd' else 'Evaluate {} '+SIGNS[family]+' {}.')
    else: pat = PROSE[family][i-4]
    return [pat.format(n,b) for n in [a,other]], list(map(str,values)), pat

def routing(family,i,rng):
    yes,no=PLACES[i]
    if family=='conjunction':
        flags = [('seal','stamp'),('badge','pass'),('chip','tag'),('permit','key'),
                 ('foil','ring'),('label','pin'),('card','clip'),('band','coin')][i]
        f,g=flags
        if i<4:
            intro=f'Routing rule: both {f} and {g} present -> {yes}; otherwise -> {no}.'
        else:
            intro=[f'Deliver to {yes} only when the item has both a {f} and a {g}. All other items go to {no}.',
                   f'The two required marks are a {f} and a {g}. Send items with both to {yes}; send everything else to {no}.',
                   f'A parcel qualifies for {yes} if and only if both its {f} and its {g} are present. Its destination otherwise is {no}.',
                   f'Use {yes} for an item carrying both a {f} and a {g}. If either is absent, use {no}.'][i-4]
        statements=[]
        toggle = i%2
        for flipped in [False,True]:
            clauses=[a+' '+('absent' if flipped and j==toggle else 'present') for j,a in enumerate(flags)]
            if i in (1,2,4,7): clauses.reverse()
            statements.append('Inspection of this item: '+', '.join(clauses)+'.')
    else:
        begin=date(2027+i,1+i,5+rng.randrange(12))
        end=begin+timedelta(days=8+rng.randrange(12))
        if i<4: intro=f'Destination schedule: [{begin}, {end}] inclusive -> {yes}; all other dates -> {no}.'
        else:
            intro=[f'Between {begin} and {end}, including both dates, the destination is {yes}. Outside that window use {no}.',
                   f'The service to {yes} starts on {begin} and ends on {end}. Both days count. At every other time use {no}.',
                   f'A parcel dated from {begin} through {end}, endpoints included, goes to {yes}. All others go to {no}.',
                   f'The first eligible day is {begin} and the last is {end}. Eligible parcels go to {yes}; otherwise dispatch to {no}.'][i-4]
        inside=[begin,end,begin+timedelta(days=2),end-timedelta(days=2)][i%4]
        outside=[begin-timedelta(days=1),end+timedelta(days=1)][i%2]
        statements=[f'This parcel is dated {d}.' for d in [inside,outside]]
    # Four sources per family put the instance before its rule, independently of slot.
    q=[(st+'\n'+intro if i in (1,3,4,6) else intro+'\n'+st)+'\nWhat is the destination for this item?' for st in statements]
    return q,[yes,no],intro

def build(historical_numbers):
    inputs=[];truth=[];meta=[]
    for f in FAMILIES:
        used=set()
        for i in range(8):
            sid=digest(f'{SEED}/source/{f}/{i}')[:20]
            rng=random.Random(int(sid,16))
            qq,values,template=(arithmetic(f,i,rng,historical_numbers,used) if f in ALGORITHMS else routing(f,i,rng))
            # Counterbalance which answer is numerically / lexically greater and its original slot.
            high_first = bool(i%2)
            if ((int(values[0])>int(values[1])) if f in ALGORITHMS else (values[0]>values[1]))!=high_first:
                qq.reverse();values.reverse()
            slot0=(i//2)%2 ^ (int(digest(f'{SEED}/slots/{f}')[:8],16)%2)
            raw=values[::-1] if slot0 else values[:]
            choices=[('The answer is ' if f in ALGORITHMS else 'The destination is ')+s+'.' for s in raw]
            for j,(q,value) in enumerate(zip(qq,values)):
                uid=digest(f'{SEED}/view/{sid}/{j}')[:20]
                inputs.append(dict(id=uid,question=q,candidates=choices))
                truth.append(dict(id=uid,source=sid,variant=j,value=value,slot=raw.index(value)))
            meta.append(dict(source=sid,family=f,style='formal' if i<4 else 'prose',
                      digits=(('two' if i%2==0 else 'three_or_four') if f in ALGORITHMS else None),
                      wording_sha256=digest(template)))
    return tuple(sorted(x,key=lambda a:a[k]) for x,k in [(inputs,'id'),(truth,'id'),(meta,'source')])
