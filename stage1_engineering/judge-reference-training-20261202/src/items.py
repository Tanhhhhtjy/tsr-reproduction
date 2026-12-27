"""Finite source catalogue. No network, model, model predictions or evaluator inputs."""
from hashlib import sha256
from math import gcd
import random
import re

SEED=20261202
TRAIN=('sum','minus','product','quotient','inclusive','both_even')
TEST=('double_gap','residue','common','ceiling','exclusive','override')
PHRASES={
'sum':['What is the combined count of {a} and {b}?','Add these two register entries: {a} and {b}.'],
'minus':['A ledger starts at {a} and spends {b}. How many remain?','Compute the balance {a}−{b}.'],
'product':['Each of {a} boxes has {b} counters. How many counters are there?','Give the product of {a} and {b}.'],
'quotient':['With {a} cards, how many full packs of {b} can be made?','Give the integer part of {a} divided by {b}.'],
'inclusive':['For a reading of {a} use Amber if it reaches the limit {b}, else Slate. Which label applies?','The threshold is {b}. Label a measurement Amber at or above it, Slate otherwise. Classify {a}.'],
'both_even':['Return Amber if counts {a} and {b} are both even, Slate otherwise. Which label applies?','A pair receives Amber only when each count is even, otherwise Slate. Label the pair {a}, {b}.'],
'double_gap':['Double the first meter reading, then report the absolute difference from the second. Readings: {a}, {b}.','How far apart are twice {a} and the coordinate {b}?','Read the unsigned displacement between a doubled reading of {a} and a reading of {b}.','Find the magnitude of twice {a} minus {b}.'],
'residue':['A spool of {a} units is cut into lengths of {b}. How many units remain after all complete cuts?','Compute the least nonnegative residue of {a} modulo {b}.','How many cells remain unfilled in the last partial row when {a} items are removed in groups of {b}? Report the leftover item count, not free space.','A repeating counter of period {b} starts at zero. Give its residue after {a} increments.'],
'common':['Which greatest positive integer divides both {a} and {b}?','Find the greatest common divisor of the measurements {a} and {b}.','A single integral unit must measure both {a} and {b} exactly. What is the largest such unit?','For line lengths {a} and {b}, give the largest integer spacing that tiles both exactly.'],
'ceiling':['How many containers of capacity {b} are needed to carry {a} items, including any partial container?','Return the smallest integer greater than or equal to {a} divided by {b}.','A lift takes up to {b} parcels per trip. How many trips are required for {a} parcels?','Round the ratio of {a} to {b} upward to an integer.'],
'exclusive':['Output Cedar when exactly one of {a} and {b} is odd, Birch otherwise. Which label is required?','Choose Cedar for unlike parities and Birch for like parities. The two counts are {a} and {b}.','Two gauges report {a} and {b}. Exactly one odd reading selects Cedar. Every other case selects Birch. Name the result.','Select Birch for equal parity, Cedar otherwise. Classify the pair {a} and {b}.'],
'override':['Reading {a} over limit {b} normally selects Maple, otherwise Hazel. Override flag is {flag}. An active flag always selects Hazel. Which label applies?','Choose Maple only for a reading above threshold with the exception inactive; all other cases use Hazel. Reading {a}, threshold {b}, exception {flag}.','Given reading {a} and boundary {b}, assign Maple if the reading exceeds the boundary, Hazel otherwise. An active override forces Hazel. Override is {flag}. Name the label.','An active latch has priority and assigns Hazel. Without it the label is Maple above the limit, Hazel otherwise. Reading {a}, limit {b}, latch {flag}. Which label?']}
# All held-out wording IDs are disjoint between reference and rank stages.
PHRASES['residue'][2]='After repeatedly removing blocks of {b} items from a stock of {a}, how many items remain when another block cannot be removed?'
def h(s):return sha256(s.encode()).hexdigest()
def rule(f,a,b,flag=False):
    if f=='sum':return a+b
    if f=='minus':return a-b
    if f=='product':return a*b
    if f=='quotient':return a//b
    if f=='inclusive':return 'Amber' if a>=b else 'Slate'
    if f=='both_even':return 'Amber' if a%2==b%2==0 else 'Slate'
    if f=='double_gap':return abs(2*a-b)
    if f=='residue':return a%b
    if f=='common':return gcd(a,b)
    if f=='ceiling':return (a+b-1)//b
    if f=='exclusive':return 'Cedar' if a%2!=b%2 else 'Birch'
    if f=='override':return 'Maple' if a>b and not flag else 'Hazel'
    raise ValueError(f)

DEV_PHRASES={
 'sum':'Stock bins hold {a} pieces and {b} pieces. Report their total.',
 'minus':'Starting with {a} tickets, remove {b}. Count the tickets left.',
 'product':'There are {a} identical trays with {b} beads apiece. Count all beads.',
 'quotient':'Pack as many bundles of size {b} as will fit into a supply of {a}. Count complete bundles.',
 'inclusive':'Compare sample {a} with cutoff {b}. Give Slate below it and Amber in all other cases.',
 'both_even':'For values {a} and {b}, choose Slate if either is odd and Amber when neither is odd.'}
FAMILIAR={
 'sum':'Count all inventory across a pallet of {a} pieces and another of {b}.',
 'minus':'From {a} registered people, {b} have left. Give the remaining headcount.',
 'product':'A layout has {a} tiles on every row and {b} rows. Count its tiles.',
 'quotient':'Divide a length of {a} into segments of {b} and report only the number of complete segments.',
 'inclusive':'Report Amber for a count of {a} meeting a minimum of {b}, otherwise Slate.',
 'both_even':'The readings are {a} and {b}. Report Amber exactly when neither has an odd remainder modulo two, otherwise Slate.'}
def make(banned_numbers=()):
    rows=[];used=set()
    for split,families,count in [('train',TRAIN,40),('dev',TRAIN,2),('familiar',TRAIN,4),('reference',TEST,8),('ranking',TEST,8)]:
        for f in families:
            for k in range(count):
                seed=h(f'{SEED}/{split}/{f}/{k}');rng=random.Random(int(seed,16));sid=seed[:24]
                width=(1 if k%8 in (0,1) else 2) if split in ('train','dev') else (3+k%2)
                lo,hi=10**(width-1),10**width-1
                # Unique globally by family and numerical instance; retain an ordered source pair for counterfactuals.
                for attempt in range(200000):
                    a,b=rng.randint(lo,hi),rng.randint(lo,hi);flag=False;aa=a+rng.choice((-1,1));bb=b;ff=flag
                    if f in ('minus','quotient','residue','ceiling') and a<=b:continue
                    if f=='inclusive' and split!='familiar' and ((a>=b)!=(k%2==0)):continue
                    if f=='both_even' and ((a%2==b%2==0)!=(k%2==0)):continue
                    if split=='familiar' and f=='inclusive':a=b;aa=b-1
                    if split=='familiar' and f=='quotient':a=b*(a//b);aa=a-1
                    if f=='ceiling':aa=b*(a//b)+1;a=aa-1
                    if f=='override':
                        if k%2==0:
                            if a<=b:continue
                            aa=a;ff=True
                        else:
                            a=b;aa=a+1
                    paired=split in ('reference','ranking','familiar')
                    if not lo<=aa<=hi or not lo<=a<=hi:continue
                    gold=str(rule(f,a,b,flag));other=str(rule(f,aa,bb,ff))
                    if paired and (gold==other or len(gold)!=len(other)):continue
                    keys={(f,a,b,flag),(f,aa,bb,ff)} if paired else {(f,a,b,flag)}
                    if any(tuple(sorted((i,j))) in banned_numbers for _,i,j,_ in keys):continue
                    if f in ('sum','product','both_even','double_gap','common','exclusive'):
                        keys={(f,min(i,j),max(i,j),v) for _,i,j,v in keys}
                    if keys&used:continue
                    used.update(keys);break
                else:raise ValueError((split,f,k,'exhausted'))
                form=(k//2)%2+(2 if split=='ranking' else 0)
                source=[(a,b,flag)]+([(aa,bb,ff)] if paired else [])
                for v,(x,y,z) in enumerate(source):
                    text=(DEV_PHRASES[f] if split=="dev" else FAMILIAR[f] if split=="familiar" else PHRASES[f][form]).format(a=x,b=y,flag='active' if z else 'inactive')
                    if f in ("minus","absolute") and k%4 in (0,3):text=text.replace("−","-")
                    if split=="dev":form=-1
                    if split=="train" and k%4==0:text="Please help me check this. "+text
                    if split=="train" and k%4==3:text="I am checking a record. "+text
                    if split=="familiar":form=-2
                    val=str(rule(f,x,y,z))
                    if paired:
                        choices=[gold,other] if ((k//2 if split=="familiar" else k//4)%2==0) else [other,gold]
                        # Reuse the exact same candidate strings on the counterfactual.
                        slot=choices.index(val)
                    else:choices=None;slot=None
                    rows.append(dict(id=h(f'{sid}/{v}')[:24],source=sid,split=split,family=f,form=form,width=width,variant=v,question=text,gold=val,candidates=choices,slot=slot))
    return rows
