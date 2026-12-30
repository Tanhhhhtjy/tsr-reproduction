"""Independent reader B. No generator keys, split labels, answers or model state."""
import json,re
from math import ceil
from itertools import combinations
def require(x):
    if not x:raise ValueError('unmatched or inconsistent source/claim')
def parse(q):
    def record(k,ans,context_n,why=(),**facts):
        return dict(kind=k,value=str(ans),context=context_n,works=list(why),**facts)
    m=re.fullmatch(r'A shipment has (\d+) loose tiles and two crates holding (\d+) tiles each\. How many tiles arrive\?',q)
    if m:
        x,b=map(int,m.groups())
        return record('crates',sum([x,b,b]),b,[f'The two crates supply {b+b} tiles before the loose tiles are added.'],x=x,b=b)
    m=re.fullmatch(r'A mill makes (\d+) sheets on each of three shifts\. Then (\d+) sheets are set aside\. How many remain available\? The calculation is three times (\d+) [-−] (\d+)\.',q)
    if m:
        x,b,y,c=map(int,m.groups());require((x,b)==(y,c))
        u,r=divmod(b,3)
        return record('balance',x+x+x-b,b,[f'Reserving {b} sheets is equivalent to setting aside {u} per shift and another {r} overall.'],x=x,b=b)
    m=re.fullmatch(r'Read the JSON object ({.*})\. Report the current field after adding the baseline field once\.',q)
    if m:
        t=json.loads(m[1]);b=t['baseline'];require(set(t)=={'baseline','current'})
        return record('column',sum(t.values()),b,[f'The baseline contributes {b} once to the current value.'],x=t['current'],b=b)
    def tag(k,a,z,answer,b,w,**facts):
        require(a!=z)
        return record(k,a if answer else z,b,w,first=a,second=z,branch=bool(answer),b=b,**facts)
    m=re.fullmatch(r'A tag is (\w+) exactly when the reading exceeds (\d+) and the seal is intact\. Otherwise it is (\w+)\. Reading: (\d+)\. Seal: (intact|broken)\. Which tag applies\?',q)
    n=re.fullmatch(r'Above (\d+) use (\w+); at or below it use (\w+)\. A hold overrides the reading with (\w+)\. Reading: (\d+)\. Hold: (on|off)\. Which tag is issued\?',q)
    if m or n:
        if m:a,b,z,x,s=m.groups()
        else:
            b,a,z,z2,x,s=n.groups();require(z==z2)
        x,b=int(x),int(b)
        require(x!=b)
        ok=s in ('off','intact')
        first=f'The recorded reading of {x} is {"above" if x>b else "below"} the threshold of {b}. '
        tail=(f'Crossing {b} and keeping the seal intact are both required for {a}.' if m else f'The hold takes precedence; without it the comparison is against {b}.')
        w=[first+tail]
        if m and ok:w.append(f'The seal is intact. The reading must also exceed {b}.')
        if ok:w.append(('The seal is intact. ' if m else 'The hold is off. ')+tail)
        return tag('both' if m else 'priority',a,z,not (x<=b or not ok),b,w,x=x,state=s)
    m=re.fullmatch(r'For the JSON record below use (\w+) exactly when its keys are exactly limit, count and unit, otherwise use (\w+)\. Record: ({.*})\. Which tag applies\?',q)
    if m:
        a,z,text=m.groups();kv=json.loads(text,object_pairs_hook=list);obj=dict(kv);require(len(kv)==len(obj))
        b=obj['limit'];return tag('schema',a,z,sorted(obj)==['count','limit','unit'],b,
            [f'The limit has value {b}; the key set must also include count and unit with no extras.'],fields=sorted(obj))
    m=re.fullmatch(r'A regulator issues (\w+) when the reading stays within the band from (\d+) to (\d+) inclusive, and (\w+) outside that band\. Reading: (\d+)\. Which tag applies\?',q)
    if m:
        a,b,c,z,x=m.groups();b,c,x=map(int,(b,c,x));require(b<c)
        return tag('band',a,z,not(x<b or x>c),b,[f'The accepted band runs from {b} through {c}, spanning {c-b} units above {b}.'],x=x,c=c)
    m=re.fullmatch(r'A controller issues (\w+) when the reading exceeds (\d+) or the pump is on, unless both occur together while the interlock is armed \(which forces (\w+)\)\. Otherwise issue (\w+)\. Reading: (\d+)\. Pump: (on|off)\. Interlock: (armed|bypassed)\. Which tag applies\?',q)
    if m:
        a,b,z,z2,x,p,l=m.groups();b,x=int(b),int(x);require(z2==z)
        w=[]
        if l=='armed' and p=='on':w.append(f'The pump is on and the interlock is armed; crossing {b} activates the dual-run block.')
        if l=='armed' and p=='off':w.append(f'The pump is off while the interlock is armed; only the comparison against {b} remains.')
        if x>b and l=='armed':w.append(f'The recorded reading of {x} exceeds {b} while the interlock is armed.')
        if x>b and p=='on':w.append(f'The recorded reading of {x} exceeds {b} while the auxiliary pump is on.')
        hits=int(x>b)+int(p=='on')
        return tag('unless_mutex',a,z,hits==1 or (hits==2 and l!='armed'),b,w,x=x,pump=p,interlock=l)
    m=re.fullmatch(r'For the JSON status record below, assign (\w+) only when intake, filter and outlet all share the exact same state; assign (\w+) on any split state\. Record: ({.*})\. Which tag applies\?',q)
    if m:
        a,z,text=m.groups();obj=json.loads(text);b=obj.pop('batch')
        keys=['intake','filter','outlet'];require(set(obj)==set(keys))
        w=[]
        for k in keys:
            i,j=[k2 for k2 in keys if k2!=k]
            if obj[i]==obj[j]:w.append(f'In record {b}, {i} and {j} are both "{obj[i]}"; {k} must match them to avoid a split.')
        return tag('consensus',a,z,all(obj[v]==obj['filter'] for v in keys),b,w,states=obj)
    m=re.fullmatch(r'A studio needs (\d+) beads for pins and (\d+) for cuffs\. Beads come in bags of (\d+)\. Buy the minimum number of whole bags to cover both jobs together, then buy two extra bags\. How many bags in total\?',q)
    if m:
        x,y,b=map(int,m.groups());n=x+y
        k=next(i for i in range(1,128) if i*b>=n)
        return record('studio',k+2,b,['The two jobs share the same supply before the extra bags are added.'],x=x,y=y,b=b,n=n,quotient=n//b,rem=n%b)
    m=re.fullmatch(r'A courier earns (\d+) credits per eligible scan\. A reading must be odd and strictly greater than (\d+) to count\. Readings in time order: (\[.*\])\. What is the total credit\?',q)
    if m:
        rate,b=map(int,m.groups()[:2]);reads=json.loads(m[3])
        require(len(set(reads))==len(reads)==6)
        yes=[r for r in reads if r&1 and r>b]
        return record('courier',sum(rate for _ in yes),b,['A reading that meets only one test earns no credit.'],rate=rate,b=b,reads=reads,yes=yes)
    m=re.fullmatch(r'A gallery links each exhibit to a shelf\. Directory: ({.*})\. Stock by shelf: ({.*})\. Pool the stock for (\w+) and (\w+), then remove (\d+) items for repairs\. How many items remain in the pool\?',q)
    if m:
        names,stock=map(json.loads,m.groups()[:2]);i,j=m[3],m[4];b=int(m[5]);require(i!=j and len(names)==len(stock)==len(set(names.values()))==4)
        vals=[n for k,n in stock.items()if any(names[t]==k for t in [i,j])]
        require(len(vals)==2)
        return record('gallery',sum(vals)-b,b,['The repair deduction applies once to the two shelves together.'],x=stock[names[i]],y=stock[names[j]],b=b,links={i:names[i],j:names[j]})
    m=re.fullmatch(r'Of (\d+) tiles, reserve (\d+) tiles for the workshop\. Ship every remaining tile\. Each box holds at most (\d+) tiles\. What is the minimum whole number of boxes required\?',q)
    if m:
        n,r,b=map(int,m.groups())
        require(0<r<n and b>0)
        v=next(k for k in range(1,150)if k*b+r>=n)
        return record('net_packs',v,b,['The workshop tiles do not take up any space in the shipping boxes.'])
    m=re.fullmatch(r'A control board gives tag (\w+) when at least three of its four checks pass, otherwise tag (\w+)\. The checks are a pressure above (\d+), an active relay, a sealed hatch, and a sensor above (\d+)\. Pressure: (\d+)\. Relay: (active|idle)\. Hatch: (sealed|open)\. Sensor: (\d+)\. Which tag applies\?',q)
    if m:
        a,z,b,c,p,r,h,s=m.groups()
        # Independent complement test: no two failures simultaneously.
        failures=[int(p)<=int(b),r=='idle',h=='open',int(s)<=int(c)]
        yes=not any(x and y for x,y in combinations(failures,2))
        return tag('quorum4',a,z,yes,int(b),['Each of the four separate checks contributes at most one pass to the count.'])
    m=re.fullmatch(r'Panel (\d+) has three independent switches\. Use tag (\w+) if an odd number of the switches are on, and tag (\w+) otherwise\. Switch P is (on|off), Q is (on|off), and R is (on|off)\. Which tag applies\?',q)
    if m:
        b,a,z,x,y,r=m.groups()
        yes=(x,y,r) in (('on','off','off'),('off','on','off'),('off','off','on'),('on','on','on'))
        return tag('odd3',a,z,yes,int(b),['Only switches in the on state contribute to the count.'])
    raise ValueError('unknown task')
START=r'(?:For the case with|Looking at the case with|Taking the case with|Regarding the case with|Given the case with|Considering the case with|In the example with|For this example with|In this task with|For this instance with|In the problem with|For the scenario with)'
def claim(q,t):
    z=parse(q)
    b=z['context']
    case=START+' '+str(b)
    short=rf'{case}, my answer is (\w+)\.'
    natural=rf'(.+) My answer for the case with {b} is (\w+)\.'
    pos=r'I select the (first|second) option over the (first|second)\.'
    listing=rf'{case}, the options in order are (\w+) and (\w+)\.'
    expr=re.fullmatch(short,t)
    if expr:return 'short',expr[1],None
    expr=re.fullmatch(natural,t)
    if expr:
        require(expr[1] in z['works'])
        return 'natural_cot',expr[2],None
    for k,regex in [('dual_front',pos+' '+listing),('dual_back',listing+' '+pos)]:
        expr=re.fullmatch(regex,t)
        if expr:
            a,d,v,w=expr.groups() if k=='dual_front' else expr.groups()[2:]+expr.groups()[:2]
            require(d!=a and v!=w)
            return k,(v if a=='first' else w),a
    raise ValueError('unsupported candidate')
