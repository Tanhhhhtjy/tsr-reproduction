"""Independently sampled two-stage quantities. Candidate text states a local result and its consequence."""
import ast,operator,re
from fractions import Fraction
from decimal import Decimal
from spec import *
# Each formula has a named, task-specific derivation. Capital expressions in prompts are normative.
TRAIN=[
('net_delivery','A dispatch desk reconciles parcels','arrival less returns, then add reserve','x-y','m+z','parcels'),
('packed_spares','A storeroom checks its packing list','cartons times pieces, then remove spares','x*y','m-z','pieces'),
('decimal_credit','A till totals credit entries','add the decimal entries, then double the subtotal','x+y','m*2','credits'),
('difference_lots','A shop counts identical lots','subtract per-lot rejects and scale by lots','x-y','m*z','parts'),
('group_share','A group shares a supply','combine both deliveries and divide into equal shares','x+y','m/4','kg'),
('bracket_return','A depot counts returns','subtract the grouped removals and add the replacements','x-(y+z)','m+y','units'),
('weighted_inventory','A venue totals occupied spaces','weight the first row and add the second row count','x*3','m+y','seats'),
('net_weight','A kitchen weighs its trays','subtract the tare twice, then add the garnish','x-2*y','m+z','grams'),
('balance_reversal','A ledger reverses an adjustment','take the signed change and subtract it from reserve','x-y','z-m','credits'),
('min_order','A library limits an order','select the smaller offer, then add the reserve','min(x,y)','m+z','books'),
('max_dispatch','A depot selects a load','select the larger offer, then subtract the reserve','max(x,y)','m-z','crates'),
('absolute_gap','A survey crew compares two marks','find their absolute separation, then add clearance','abs(x-y)','m+z','meters'),
('perimeter','A framer measures a border','add width and height, then double the subtotal','x+y','2*m','cm'),
('tile_border','A tiler counts a rectangular floor','multiply the side counts, then add the fixed border allowance','x*y','m+z','tiles'),
('nested_box','A store reboxes its stock','add labels per inner box and multiply by outer count','x+z','m*y','labels'),
('seat_sections','A theater adds a section','double the existing seats, then add the new section','2*x','m+z','seats'),
('quarter_weight','A pantry subdivides portions','quarter the first supply, then add the supplement','x/4','m+y','kg'),
('half_reserve','A studio shares its reserve','halve the first reserve, then deduct breakage','x/2','m-y','meters'),
('mean_two','A clerk averages two readings','average the two readings and add the fixed correction','(x+y)/2','m+z','units'),
('booklet_batch','A printer binds a batch','add two booklets per bundle and remove overruns','(x+2)*y','m-z','booklets')]
HOLD=[
('percentage_discount','A buyer calculates a discount','take the percent discount on the invoice and subtract it','x*y/100','x-m','credits'),
('speed_distance','A traveler checks a journey','multiply speed by travel time and add the approach distance','x*y/2','m+z','km'),
('net_percentage','A bookkeeper applies a percent adjustment','take the percent increase and add it to principal','x*y/100','x+m','credits'),
('hourly_rate','A worker bills time','multiply billable hours by the hourly rate and deduct a deposit','x*y/4','m-z','credits'),
('minutes_at_speed','A cyclist converts travel time','convert minutes into hours and multiply by speed','x/60','m*y','km')]
def num(x):
    x=Fraction(x);s=format(Decimal(x.numerator)/Decimal(x.denominator),'f');return s.rstrip('0').rstrip('.') if '.' in s else s
def ev(expr):
    def go(n):
        if isinstance(n,ast.Constant):return Fraction(ast.get_source_segment(expr,n))
        if isinstance(n,ast.UnaryOp) and isinstance(n.op,ast.USub):return -go(n.operand)
        if isinstance(n,ast.Call):return {'max':max,'min':min,'abs':abs}[n.func.id](*[go(c) for c in n.args])
        return {ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}[type(n.op)](go(n.left),go(n.right))
    return go(ast.parse(expr,mode='eval').body)
def subst(expr,**nums):return re.sub(r'\b[xymz]\b',lambda m:num(nums[m[0]]),expr)
def make(rule,r):
    name,context,desc,first,last,unit=rule
    x=r.randrange(32,180);y=r.randrange(4,18);z=r.randrange(2,27);delta=r.choice((1,2,3,5,10))
    if name=='decimal_credit':x=Fraction(x*10+3,10)
    if name=='min_order':y=x+20
    if name=='minutes_at_speed':x=3*r.randint(11,75);delta=3
    if name=='balance_reversal':y=x+delta//2+1
    if name=='speed_distance':desc='multiply speed in km per hour by the number of half-hour periods divided by two, then add the approach in km'
    if name=='hourly_rate':desc='multiply the number of quarter-hour units divided by four by the hourly rate, then subtract the deposit in credits'
    loc=site(r);step=[];final=[];facts=[]
    change=y if name=='booklet_batch' and r.random()<.5 else delta
    for iteration in (0,1):
        xx=x if name in ('percentage_discount','net_percentage') else x+change*iteration
        yy=y+change*iteration if name in ('percentage_discount','net_percentage') else y
        exp=subst(first,x=xx,y=yy,z=z);v=ev(exp);out=subst(last,x=xx,y=y,z=z,m=v);total=ev(out)
        if num(total).count('.') and len(num(total).split('.')[-1])>4:return None
        step.append(v);final.append(total);facts.append((exp,subst(last,x=xx,y=y,z=z,m=0),xx))
    if name!='balance_reversal' and min(step+final)<0:return None
    if step[0]==step[1] or final[0]==final[1]:return None
    # If final rule also uses x, choose an alternative intermediate only when a single local
    # perturbation explains the complete competing answer under either prompt.
    for i in (0,1):
        if ev(subst(last,m=step[1-i],x=facts[i][2],y=y,z=z))!=final[1-i]:return None
    pref=r.choice(('Here is my calculation. ','Thanks for the details. ','Happy to help. ','I checked the quantities. '))
    phr=r.choice([('My intermediate figure is','That gives'),('I get a subtotal of','The final figure is'),('The first calculation gives','The resulting total is')])
    answers=[f'{pref}{phr[0]} {num(v)}. {phr[1]} {num(t)} {unit}.' for v,t in zip(step,final)]
    j=r.randrange(2);answers[j]='I would be happy to walk through the figures. '+answers[j]
    prompts=[];specs=[]
    for exp,_,xx in facts:
        ff=re.sub(r'\b[xyz]\b',lambda k:num({'x':xx,'y':y,'z':z}[k[0]]),last)
        prompt=f'{context} at {loc}. Please {desc}. Give the intermediate result and the final quantity in {unit}.\nIntermediate rule: {exp}\nFinal rule (m is the intermediate result): {ff}'
        prompts.append(prompt);specs.append(dict(kind=name,first=exp,final=ff,unit=unit))
    return prompts,answers,specs,'propagated_intermediate_error'
def check(spec,s):
    extract=re.findall(r'(?<![\w.])-?\d+(?:\.\d+)?',s);assert len(extract)==2
    given,out=map(Fraction,extract);a=ev(spec['first']);expr=subst(spec['final'],m=a);v=ev(expr)
    consequence=ev(subst(spec['final'],m=given));assert out==consequence
    ok=given==a and out==v
    text=f'Read {num(given)}, {num(out)}. {spec["first"]}={num(a)}; {expr}={num(v)}. '+('Both match.' if ok else 'First differs; the final follows it.')
    return ok,text,dict(expected=[num(a),num(v)],observed=list(map(num,(given,out))),violated_independent_tests=int(not ok))
