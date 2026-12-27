"""Literal field/value and expression evaluator. The expected result is independently solved from the prompt."""
import ast,itertools,json,math,operator,re
from fractions import Fraction as F
from functools import lru_cache

def clean(x):return str(x).strip(" \t.\"'[]{}").casefold().replace('_',' ').replace('-',' ')
def terms(x):return set(re.findall(r'[a-z]+|\d+',clean(x)))
def words(q):return list(map(int,re.findall(r'\b\d+\b',q)))
def answer_labels(q,fam):
    patterns={'xor':r'uses (\w+) if .*?Otherwise use (\w+)','majority':r'uses (\w+) on .*?and (\w+) otherwise','checksum':r'Use (\w+) when .*?, or (\w+) otherwise','both':r'A tag is (\w+) exactly .*?Otherwise it is (\w+)','priority':r'Above \d+ use (\w+); at or below it use (\w+)','schema':r'use (\w+) exactly .*?otherwise use (\w+)','band':r'issues (\w+) when .*?, and (\w+) outside','unless_mutex':r'issues (\w+) when .*?which forces (\w+)','consensus':r'assign (\w+) only when .*?assign (\w+) on'}
    return re.search(patterns[fam],q,re.I).groups()

@lru_cache(maxsize=4096)
def world(f,q):
    ns=words(q);a,b=(ns+[0,0])[:2];obj=json.loads(q[q.index('{'):q.rindex('}')+1]) if '{' in q else {}
    if f in ('sheets','halfstock','crates','balance','column'):
        v={'sheets':lambda:(a+b-1)//b,'halfstock':lambda:a//2-b,'crates':lambda:a+2*b,'balance':lambda:3*a-b,'column':lambda:obj['current']+obj['baseline']}[f]()
        return str(v),{},[],None,obj
    if f=='join':
        row=next(r for r in obj['records'] if r['key']==obj['active'])
        return str(row['units']),dict(active=obj['active'],key=row['key'],units=row['units']),[{'active','units'}],'match',obj
    A,B=answer_labels(q,f);s={};clauses=[]
    def state(k):return re.search(r'\b'+k+r': (\w+)\.',q,re.I)[1].lower()
    if f in ('xor','majority','both','priority','band','unless_mutex'):
        s.update(reading=int(state('reading')),threshold=a)
        high=s['reading']>a
    if f in ('xor','majority'):
        s['lamp']=state('lamp');bits=[high,s['lamp']=='lit'];cl={'reading','lamp'}
        if f=='majority':s['latch']=state('latch');bits.append(s['latch']=='closed');cl.add('latch')
        s['votes']=sum(bits);take=s['votes']==1 if f=='xor' else s['votes']>=2
        case=('one' if f=='xor' else 'majority') if take else 'otherwise'
        clauses=[cl]
    if f=='both':
        s['seal']=state('seal');take=high and s['seal']=='intact';case='both' if take else 'otherwise'
        clauses=[{'reading','seal'}] if take else ([{'reading'}] if not high else [])+([{'seal'}] if s['seal']!='intact' else [])
    if f=='priority':
        s['hold']=state('hold');take=high and s['hold']=='off';case='override' if s['hold']=='on' else ('above' if high else 'otherwise')
        clauses=[{'hold'}] if case=='override' else [{'reading','hold'}]
    if f=='band':
        s.update(lower=a,upper=b);s.pop('threshold');take=a<=s['reading']<=b;case='inside' if take else ('below' if s['reading']<a else 'above')
        clauses=[{'reading','lower','upper'}] if take else [{'reading','lower' if case=='below' else 'upper'}]
    if f=='unless_mutex':
        s.update(pump=state('pump'),interlock=state('interlock'));pump=s['pump']=='on';armed=s['interlock']=='armed'
        block=high and pump and armed;take=(high or pump) and not block;case='exception' if block else ('active' if take else 'otherwise')
        clauses=[{'reading','pump','interlock'}] if block else [{'reading','pump'}] if not take or high!=pump else [{'reading','interlock'},{'pump','interlock'}]
    if f=='schema':
        s['keys']=sorted(obj);take=set(obj)=={'limit','count','unit'};case='exact' if take else 'otherwise';clauses=[{'keys'}];s.update(obj)
    if f=='consensus':
        s.update(obj);k=['intake','filter','outlet'];take=len({s[n] for n in k})==1
        case='same' if take else 'split';clauses=[set(k)] if take else [set(pair) for pair in itertools.combinations(k,2) if s[pair[0]]!=s[pair[1]]]
    if f=='checksum':
        s.update(items=obj['items'],declared=obj['declared'],sum=sum(obj['items']));take=s['sum']==s['declared'];case='exact' if take else 'otherwise';clauses=[{'declared','sum'},{'declared','items'}]
    return A if take else B,s,clauses,case,obj

def evaluate(expr):
    def ev(n):
        if isinstance(n,ast.Constant) and type(n.value) in (int,float) and len(str(n.value))<15:return F(str(n.value))
        ops={ast.Add:operator.add,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.FloorDiv:operator.floordiv,ast.Mod:operator.mod,ast.Sub:operator.sub}
        if isinstance(n,ast.BinOp) and type(n.op) in ops:return F(ops[type(n.op)](ev(n.left),ev(n.right)))
        if isinstance(n,ast.UnaryOp) and type(n.op) in (ast.UAdd,ast.USub):return ev(n.operand)*(1 if isinstance(n.op,ast.UAdd) else -1)
        if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id in ('ceil','floor') and len(n.args)==1 and not n.keywords:return F(getattr(math,n.func.id)(ev(n.args[0])))
        raise ValueError
    if len(expr)>250:raise ValueError
    return ev(ast.parse(expr,mode='eval').body)
def dependent_equation(f,q,steps,gold):
    a,b=words(q)[:2]
    def formula(x,y):
        return {'halfstock':lambda:F(x,2)-y,'crates':lambda:x+2*y,'balance':lambda:3*x-y,'column':lambda:x+y}[f]()
    if a==b:return False
    for x,y in ((a+20,b+7),(a+32,b+17),(a+42,b+5)):
        env={a:x,b:y};target=formula(x,y);passed=False
        for p in steps:
            segments=re.split(r'(?:<=|>=|<|>|==|=|~)',p)
            try:
                for e in segments:
                    e=e.strip()
                    if not re.search(r'[+*/-]',e):continue
                    v=evaluate(e)
                    override=lambda m:'('+str(env.get(int(m[0]),int(m[0])))+')'
                    alt=evaluate(re.sub(r'(?<![.0-9])\d+(?![.0-9])',override,e))
                    if v==int(gold) and alt==target:passed=True
                    if v.denominator==1 and v!=a and v!=b and abs(v)>3:env[int(v)]=alt
            except (ValueError,SyntaxError,ZeroDivisionError):return False
        if not passed:return False
    return True
def mathwork(f,q,t,gold):
    a,b=words(q)[:2];g=int(gold);obj=world(f,q)[4]
    t=t.casefold().replace('−','-').replace('×','*').replace('÷','/').replace('≤','<=').replace('≥','>=').replace('≈','~').replace('⌈','ceil(').replace('⌉',')')
    t=re.sub(r'(?<=\d),(?=\d{3}\b)','',t)
    for key,val in obj.items():
        m=re.search(r'(?:^|;)\s*'+key+r'\s*=\s*(\d+)\s*(?:;|$)',t)
        if m and int(m[1])!=val:return False
    parts=[p.strip() for p in re.split(r';|\bthen\b',t) if p.strip()]
    eqs=[];justified={F(x) for x in [a,b,1,2,3]};linked=False;result=False
    if f=='sheets':
        quotient,rem=divmod(a,b)
        pattern=r'(\d+)\s*/\s*(\d+)\s*=\s*(\d+)\s*(?:[, ]*remainder|r)\s*(\d+)'
        for pos,p in enumerate(parts):
            v=re.fullmatch(pattern,p)
            if v:
                if list(map(int,v.groups()))!=[a,b,quotient,rem]:return False
                parts[pos]='';linked=True;result=True;justified.add(F(quotient))
    for p in parts:
        if not p:continue
        if f=='column' and re.fullmatch(r'(baseline|current)\s*=\s*\d+',p):continue
        for key,val in obj.items():p=re.sub(r'\b'+key+r'\b',str(val),p)
        p=re.sub(r'\b(?:rounded up to|round up to)\s+(\d+)\s*$',r';\1',p)
        rounded=p.split(';')
        if len(rounded)>1:
            if len(rounded)!=2 or f!='sheets' or int(rounded[-1])!=g:return False
            p=rounded[0].strip(' ,');result=True
        seg=re.split(r'(<=|>=|<|>|==|=|~)',p);val=[]
        try:
            for e in seg[::2]:val.append(evaluate(e.strip()))
        except (SyntaxError,ValueError,TypeError,ZeroDivisionError,OverflowError):return False
        for j,sg in enumerate(seg[1::2]):
            x,y=val[j:j+2]
            if sg=='~':
                digits=seg[2*j+2].strip().partition('.')[2]
                if not digits or abs(x-y)>F(1,2*10**len(digits)):return False
            elif not {'<=':operator.le,'>=':operator.ge,'<':operator.lt,'>':operator.gt,'=':operator.eq,'==':operator.eq}[sg](x,y):return False
        if re.search(r'[+*/-]',p):
            linked=True;result|=F(g) in val
            if f=='sheets':
                result|=(F(a,b) in val or (F((a//b)*b) in val and str(b) in p and g==math.ceil(F(a,b))))
            # Final arithmetic may use validated, previously derived intermediates.
            justified.update(val)
        eqs.append(p)
    figures={int(i) for i in re.findall(r'\b\d+\b',t)}
    if f=='column':figures.update(val for key,val in obj.items() if re.search(r'\b'+key+r'\b',t))
    if f=='sheets' and b in figures and a not in figures:
        # Ground sandwich/quotient proof via explicit capacity for g-1 and a residual or upward increment.
        residual=a-(g-1)*b
        branch=(str(g-1) in t and str((g-1)*b) in t and re.search(r'\b'+str(g-1)+r'\s*\+\s*1\b',t))
        return bool(residual>0 and branch and linked and result)
    if f!='sheets':return bool(linked and a in figures and b in figures and result and dependent_equation(f,q,eqs,gold))
    if not(linked and a in figures and b in figures and result):return False
    compact=re.sub(r'\s+','',t)
    has_div=(f'{a}/{b}' in compact or f')//{b}' in compact)
    bounds=(f'*{b}' in compact or f'{b}*' in compact) and ('<' in compact or '>' in compact)
    return has_div or bounds

ALIASES={'current reading':'reading','sensor reading':'reading','measured value':'reading','value':'reading','cutoff':'threshold','limit value':'threshold','upper bound':'upper','lower bound':'lower','from':'lower','to':'upper','low':'lower','high':'upper','minimum':'lower','maximum':'upper','min':'lower','max':'upper','lamp state':'lamp','latch state':'latch','pump state':'pump','hold state':'hold','interlock state':'interlock','seal state':'seal','active key':'active','record key':'key','matching key':'key','record units':'units','matched units':'units','total':'sum','items sum':'sum','sum of items':'sum','items total':'sum','declared integer':'declared','declared value':'declared','vote count':'votes','true conditions':'votes','key set':'keys','actual keys':'keys','record keys':'keys','json keys':'keys'}
def case_consistent(f,case,name,gold):
    nm=clean(name);w=terms(nm)
    if not w:return False
    groups={'inside':{'inside','within','in range','in band'},'below':{'below','under','too low'},'above':{'above','over','too high'},'outside':{'outside','out of range'},'override':{'override','overrides','hold on'},'exception':{'exception','blocked','interlocked'},'active':{'active','trigger'},'split':{'split','mismatch','different','unequal'},'same':{'same','unanimous','identical','all match'},'exact':{'exact','match','equal','matches'},'otherwise':{'otherwise','fallback','default','else'},'one':{'one','single','xor'},'majority':{'majority'},'both':{'both'},'match':{'match','matched','lookup','found'}}
    if nm==clean(gold):return True
    for k,txt in groups.items():
        if nm not in txt and not any((' '+z+' ') in (' '+nm+' ') for z in txt):continue
        if k in ('below','above','inside','outside') and f=='band':
            if k!=case and not (k=='outside' and case in ('above','below')):return False
        if f=='unless_mutex' and k in ('exception','active','otherwise') and k!=case:return False
        if f=='priority' and k in ('override','above','otherwise') and k!=case:return False
        if f=='consensus' and k in ('split','same') and k!=case:return False
        if f in ('xor','majority','both','schema','checksum'):
            neg=bool(w.intersection({'not','non','no','less','insufficient','failed','false','mismatch','unequal','missing','different'}))
            positive=k in ('one','majority','both','exact');negative=k=='otherwise'
            if positive and ((case=='otherwise') != neg) or negative and case!='otherwise':return False
    return True

def grounded_work(f,q,t,gold):
    expected,fact,alternatives,case,obj=world(f,q)
    if normword(expected)!=normword(gold):return False
    if case is None:return mathwork(f,q,t,gold)
    seen=set();claims={};case_value=None
    for piece in t.split(';'):
        if '=' not in piece:return False
        key,val=piece.strip().split('=',1);key=clean(key);val=val.strip()
        if key=='case':
            if case_value is not None:return False
            case_value=val;continue
        key=ALIASES.get(key,key)
        predicates={'reading exceeds threshold':('reading',fact.get('reading',0)>fact.get('threshold',0)), 'reading above threshold':('reading',fact.get('reading',0)>fact.get('threshold',0)), 'reading high':('reading',fact.get('reading',0)>fact.get('threshold',0)),'lamp lit':('lamp',fact.get('lamp')=='lit'),'latch closed':('latch',fact.get('latch')=='closed'), 'seal intact':('seal',fact.get('seal')=='intact'),'pump on':('pump',fact.get('pump')=='on'),'hold on':('hold',fact.get('hold')=='on'),'interlock armed':('interlock',fact.get('interlock')=='armed')}
        if key in predicates and val.lower() in ('true','false','yes','no'):
            canonical,state=predicates[key]
            if canonical not in fact or state!=(val.lower() in ('true','yes')) or canonical in seen:return False
            seen.add(canonical);continue
        if key not in fact:
            matches=[k for k in fact if k in terms(key)]
            if len(matches)==1:key=matches[0]
        if key not in fact:return False
        if key in claims:return False
        claims[key]=val;want=fact[key]
        if isinstance(want,list):
            parts=re.findall(r'[a-zA-Z]+|\d+',val.casefold())
            if sorted(parts)!=sorted(map(lambda v:str(v).casefold(),want)):return False
        elif isinstance(want,int):
            try:
                if evaluate(val)!=want:return False
            except (ValueError,SyntaxError,TypeError,ZeroDivisionError):return False
        elif clean(val)!=clean(want):return False
        seen.add(key)
    if f=='join' and 'key' in seen:seen.add('active')
    if f=='schema' and set(obj)<=seen:seen.add('keys')
    if case_value:
        tags=terms(case_value);vs=fact.get('votes')
        if f in ('xor','majority') and ((tags & {'both','two'} and vs!=2) or (tags & {'neither','none','zero'} and vs!=0) or (tags & {'all','three'} and vs!=(2 if f=='xor' else 3))):return False
    return bool(case_value and any(needed<=seen for needed in alternatives) and case_consistent(f,case,case_value,gold))
def normword(x):return str(x).strip().casefold().replace(',','')
