"""Bounded exact arithmetic verifier. Parse a restricted grammar; no executable expressions."""
import ast
import operator
import re
from fractions import Fraction

OPS={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,
     ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod}
def expression(s):
    if len(s)>180 or not re.fullmatch(r'[0-9 +*/%().-]+',s):
        raise ValueError('unknown calculation syntax')
    def walk(n):
        if type(n) is ast.Constant and type(n.value) is int and 0<=n.value<=10**8:
            return Fraction(n.value),{n.value},0
        if type(n) is ast.UnaryOp and isinstance(n.op,(ast.USub,ast.UAdd)):
            v,terms,k=walk(n.operand)
            return (-v if isinstance(n.op,ast.USub) else v),terms,k
        if type(n) is not ast.BinOp or type(n.op) not in OPS:raise ValueError('unsupported operation')
        a,aa,ka=walk(n.left);b,bb,kb=walk(n.right)
        v=Fraction(OPS[type(n.op)](a,b))
        if max(abs(v.numerator),v.denominator)>10**10:raise ValueError('intermediate out of range')
        return v,aa|bb,1+ka+kb
    parsed=ast.parse(s.strip(),mode='eval')
    if sum(1 for _ in ast.walk(parsed))>48:raise ValueError('expression too large')
    return walk(parsed.body)

def connected_work(question,family,lines,gold):
    if family not in ('sum','minus','product','quotient') or not lines:return False
    # Tag each given number and its decimal components by operand, with no new givens.
    known={}
    for operand,x in enumerate(map(int,re.findall(r'[0-9]+',question))):
        for number in (x,(x//10)*10,x%10):
            if number or number==x:known.setdefault(number,(set(),set()))[0].add(operand)
    try:
        for step,line in enumerate(lines):
            stepmark=re.fullmatch(r'Step ([1-9][0-9]?)\s*:\s*(.+)',line,re.I)
            if stepmark:
                if int(stepmark[1])!=step+1:return False
                line=stepmark[2]
            # Orient a true equality towards its literal result. Comparison and named
            # rule traces have separate source-specific certificates.
            pair=line.removesuffix('.').split('=')
            if len(pair)!=2:return False
            lhs,rhs=(p.strip() for p in pair)
            integer=r'-?(?:0|[1-9][0-9]{0,8})'
            if re.fullmatch(integer,lhs) and not re.fullmatch(integer,rhs):lhs,rhs=rhs,lhs
            if not re.fullmatch(integer,rhs):return False
            value,operands,ops=expression(lhs);n=int(rhs)
            if ops==0 or n!=value or not operands.issubset(known):return False
            support=set().union(*(known[a][0] for a in operands))
            deps={step}.union(*(known[a][1] for a in operands))
            # Preserve the provenance of the actual evaluated expression.
            known[n]=(support,deps)
        return n==int(gold) and support=={0,1} and deps==set(range(len(lines)))
    except (SyntaxError,ValueError,ZeroDivisionError,OverflowError,RecursionError):
        return False
