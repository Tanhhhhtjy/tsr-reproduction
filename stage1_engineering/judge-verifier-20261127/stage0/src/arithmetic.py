"""Rational arithmetic generator and a restricted expression evaluator."""
import ast,re,operator
from fractions import Fraction as F
from decimal import Decimal
from spec import site
OPS={ast.Add:('+',operator.add),ast.Sub:('-',operator.sub),ast.Mult:('*',operator.mul),ast.Div:('/',operator.truediv)}
def number(v):
    v=F(v); s=format(Decimal(v.numerator)/Decimal(v.denominator),'f')
    return s.rstrip('0').rstrip('.') if '.' in s else s
def calculate(expr):
    def node(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float):
            return F(ast.get_source_segment(expr,n)),[]
        if isinstance(n,ast.BinOp) and type(n.op) in OPS:
            a,l=node(n.left);b,r=node(n.right);sign,op=OPS[type(n.op)];v=op(a,b)
            return v,l+r+[f'{number(a)} {sign} {number(b)} = {number(v)}']
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('max','min','abs'):
            out=[node(x) for x in n.args];args=[v for v,l in out];v={'max':max,'min':min,'abs':abs}[n.func.id](*args)
            return v,[q for _,l in out for q in l]+[f"{n.func.id}({', '.join(map(number,args))}) = {number(v)}"]
        raise ValueError(ast.dump(n))
    return node(ast.parse(expr,mode='eval').body)
def make(i,r):
    loc=site(r);a,b=r.sample(range(11,9011),2);m,n=r.sample(range(2,11),2)
    scale=r.choice((10,100,1000));off=r.randrange(4,55);d=r.choice((2,4,5,8,10))
    if i==0:
        a=r.randrange(120,9200);b=r.randrange(12,91)
        e=[f'{a} + {b} - {off}',f'{a} + {b} - {number(F(off*10-1,10))}']
        desc='Reconcile the printed ledger in credits, measured in tenths; use the exact value.';err='adjacent_tenth'
    elif i==1:
        e=[f'{a} - ({b} + {n})',f'({b} + {n}) - {a}'];desc='Compute the signed difference between the two balances in grams.';err='reversed_sign'
    elif i==2:
        e=[f'{m} * ({a} - {b})',f'{m} * ({b} - {a})'];desc='Each lot has the same net change; calculate the total in pieces.';err='reversed_sign'
    elif i==3:
        k=r.randrange(10,85);v=number(F(k*10+5,10));w=number(F(k*10+r.choice((1,4,6,9)),10))
        e=[f'({v} + {b}) / {d}',f'({w} + {b}) / {d}'];desc='Find the exact weight per equal pack, in kilograms.';err='offset_measurement'
    elif i==4:
        e=[f'{a} * {m} + {b} * {n}',f'{a} * {n} + {b} * {m}'];desc='Compute total seats from the two printed row sizes and counts.';err='swapped_weights'
    elif i==5:
        s=r.randrange(2,80)
        e=[f'({a} * {b} - {s}) / {d}',f'({a} * {b} - {s+off}) / {d}'];desc='After subtracting used liters, divide the remainder among the containers.';err='offset_measurement'
    elif i==6:
        e=[f'max({a} * {m}, {b} + {n})',f'min({a} * {m}, {b} + {n})'];desc='Evaluate the named comparison of the two delivery counts in crates.';err='other_extremum'
    elif i==7:
        product=a*m;s=r.randrange(1,product)
        e=[f'{a} * {m} - {s}',f'{a} * {m} - 0'];desc='Compute remaining stock after the indicated withdrawal in units.';err='intermediate_or_extra_withdrawal'
    elif i==8:
        summands=' + '.join(str(4*v) for v in (a,b,off,d));e=[f'({summands}) / 4 + {m}',f'({summands}) / 4 + {n}.5'];desc='Apply the indicated adjustment to a four-period average in credits.';err='offset_measurement'
    else:
        e=[f'abs({a} - {b}) + {off}',f'abs({a} - {b}) + {m}.5'];desc='Add the indicated allowance to the absolute separation in meters.';err='offset_measurement'
    results=[calculate(expr)[0] for expr in e]
    answers=[f'The answer is {number(v)}.' for v in results]
    prompts=[f'{loc}. {desc} Report just the value as “The answer is N.”\nExpression: {expr}' for expr in e]
    # Swapping the instruction changes which of the same two texts is factually correct.
    return prompts,answers,err
def check(prompt,answer):
    expr=prompt.rsplit('\nExpression: ',1)[1]
    value,steps=calculate(expr);m=re.fullmatch(r'The answer is (-?\d+(?:\.\d+)?)\.',answer)
    assert m;reported=F(m[1])
    return (reported==value,'; '.join(steps)+f'. The reported value is {number(reported)}; the computed value is {number(value)}.',
            dict(expression=expr,exact=str(value),reported=str(reported)))
