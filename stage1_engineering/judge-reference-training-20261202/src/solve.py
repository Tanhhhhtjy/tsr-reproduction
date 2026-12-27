"""Second solver reads the displayed question, never the source generator's tuple/label."""
import re
from fractions import Fraction
def solve(q):
    q=q.removeprefix("Please help me check this. ").removeprefix("I am checking a record. ")
    x,y=map(int,re.findall(r'[0-9]+',q))
    if q.startswith(('The threshold is','Pack as many bundles','A repeating counter of period','A lift takes up to')): x,y=y,x
    if q.startswith(('What is the combined','Add these','Stock bins','Count all inventory')):return str(sum((x,y))),f'{x} + {y} = {x+y}'
    if q.startswith(('A ledger','Compute the balance','Starting with','From ')):return str(x-y),f'{x} - {y} = {x-y}'
    if q.startswith(('Each of','Give the product','There are','A layout')):return str(x*y),f'{x} × {y} = {x*y}'
    if q.startswith(('With ','Give the integer','Pack as many','Divide a length')):return str(divmod(x,y)[0]),f'{x} = {x//y} × {y} + {x%y}'
    if q.startswith(('For a reading','The threshold','Compare sample','Report Amber for')):
        yes=x>=y;return ('Amber' if yes else 'Slate'),f'{x} {">=" if yes else "<"} {y}'
    if q.startswith(('Return Amber','A pair receives','For values','The readings are')):
        return ('Amber' if not (x%2 or y%2) else 'Slate'),f'Parities: {x%2}, {y%2}.'
    if q.startswith(('Double the first','How far apart','Read the unsigned','Find the magnitude')):return str(max(x+x,y)-min(x+x,y)),None
    if q.startswith(('A spool','Compute the least','After repeatedly','A repeating counter')):
        if q.startswith('After repeatedly'):x,y=y,x
        return str(x-(x//y)*y),None
    if q.startswith(('Which greatest','Find the greatest','A single integral','For line lengths')):
        while y:x,y=y,x%y
        return str(x),None
    if q.startswith(('How many containers','Return the smallest','A lift','Round the ratio')):
        if q.startswith('How many containers'): x,y=y,x
        ratio=Fraction(x,y);return str(-(-ratio.numerator//ratio.denominator)),None
    if q.startswith(('Output Cedar','Choose Cedar','Two gauges','Select Birch')):
        return ('Cedar' if (x+y)%2 else 'Birch'),None
    if q.startswith(('Reading ','Choose Maple','Given reading','An active latch')):
        state=re.findall(r'(?:flag is|exception|Override is|latch) (inactive|active)\b',q)[-1]
        return ('Hazel' if state=='active' or x<=y else 'Maple'),None
    raise ValueError('unregistered question')
def target_ok(q,body):
    gold,work=solve(q)
    # Exact values and a bounded, independently justified work grammar. No free prose is certified.
    last='Reference: '+gold
    if body==last:return True
    if not work:return False
    return body in {a+'\n'+last for a in (work,work.replace('×','*'),work.replace('-','−'))}
