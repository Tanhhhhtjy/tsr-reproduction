"""Parser B receives the displayed question and a single candidate. No producer/metadata imports."""
import json,re
def inspect_question(q):
    numbers=lambda s:list(map(int,re.findall(r'\b[0-9]+\b',s)))
    ns=numbers(q);a,b=ns[:2]
    if q.startswith('A shipment'):
        return str(sum([a,b,b])),b,'crates',f'The two crates supply {b+b} tiles before the loose tiles are added.'
    if q.startswith('A mill'):
        if not re.search(rf'The calculation is three times {a} [-−] {b}\.$',q):
            raise ValueError('redundant printed calculation disagrees')
        return str(sum([a,a,a,-b])),b,'balance',f'Reserving {b} sheets is equivalent to setting aside {divmod(b,3)[0]} per shift and another {divmod(b,3)[1]} overall.'
    if q.startswith('An archive'):
        whole,rem=divmod(a,b)
        return str(whole+int(rem!=0)),b,'sheets',f'{whole} full sheets cover {a-rem} entries at {b} apiece. A remainder requires one more sheet.'
    if q.startswith('A shop'):
        if not re.search(rf'Halve {a} first, then apply [-−] {b} to that result\.$',q):
            raise ValueError('printed sequence of operations disagrees')
        return str((a-b-b)//2),b,'halfstock',f'Two equal reserves of {b} would use {b+b} beads across both booths. Halving the rest gives one booth’s available stock.'
    if q.startswith(('A tag','Above','A switch','A board')):
        labels=re.findall(r'\b(?:Gold|Rose|Blue|Gray|Mint|Lime|Teal|Jade)\b',q)
        x=int(re.search(r'Reading: (\d+)\.',q)[1]);b=a
        high=x>b
        clause=f'The recorded reading of {x} is {("above" if high else "below")} the threshold of {b}. '
        if q.startswith('A tag'):
            A,B=labels[:2];flag='Seal: intact.' in q
            ans=B if not high or not flag else A;family='both'
            tail=f'Crossing {b} and keeping the seal intact are both required for {A}.'
            alternatives=[clause+tail]+(['The seal is intact. '+tail] if flag else [])
        elif q.startswith('Above'):
            A,B=labels[:2];hold='Hold: on.' in q
            ans=B if hold else (A if high else B);family='priority'
            tail=f'The hold takes precedence; without it the comparison is against {b}.'
            alternatives=[clause+tail]+(['The hold is off. '+tail] if not hold else [])
        elif q.startswith('A switch'):
            A,B=labels[:2];flag='Lamp: lit.' in q
            ans=B if high==flag else A;family='xor'
            tail=f'The threshold is {b}; two matching condition states give {B}.'
            alternatives=[clause+tail,f'The lamp is {("lit" if flag else "dark")}. '+tail]
        else:
            A,B=labels[:2];lamp='Lamp: lit.' in q;latch='Latch: closed.' in q
            ans=A if ((lamp and latch) or (high and (lamp or latch))) else B;family='majority'
            tail=f'The comparison with {b} contributes one of three votes, and two votes are needed for {A}.'
            alternatives=[clause+tail]+(['The lamp and latch contribute one vote together. '+tail] if lamp!=latch else [])
        return ans,b,family,alternatives
    o=json.loads(q[q.index('{'):q.rindex('}')+1])
    if q.startswith('For the JSON'):
        A,B=re.findall(r'\b(?:Gold|Rose|Blue|Gray|Mint|Lime|Teal|Jade)\b',q);b=o['limit']
        good=len(o)==3 and all(k in o for k in ('count','limit','unit'))
        return (A if good else B),b,'schema',f'The limit has value {b}; the key set must also include count and unit with no extras.'
    if q.startswith('Read the JSON'):
        b=o['baseline'];return str(sum(o.values())),b,'column',f'The baseline contributes {b} once to the current value.'
    if q.startswith('Use '):
        A,B=re.findall(r'\b(?:Gold|Rose|Blue|Gray|Mint|Lime|Teal|Jade)\b',q);v,b=o['items']
        ans=A if o['declared']-b==v else B
        return ans,b,'checksum',f'The two entries total {v+b}; that is the amount to check against the declaration.'
    if q.startswith('Follow active'):
        mapping={v['key']:v['units'] for v in o['records']};b=mapping['south']
        return str(mapping[o['active']]),b,'join',f'The south row holds {b} units. The active key determines which row supplies the answer.'
    raise ValueError('unknown question grammar')
def judge(q,text):
    value,b,family,work=inspect_question(q)
    works=[work] if isinstance(work,str) else work
    train=r'(?:For the case with|Looking at the case with|Taking the case with|Regarding the case with|Given the case with|Considering the case with|In the example with|For this example with|In this task with|For this instance with|In the problem with|For the scenario with)'
    held=r'(?:With|Working with|Starting with|Dealing with|Thinking about|Looking at|Accounting for|Taking|Considering|Using|Given|On seeing)'
    for short in [rf'{train} {b}, my answer is (\w+)\.',rf'{held} {b} in this problem, I get (\w+)\.']:
        m=re.fullmatch(short,text)
        if m:return m[1]==value,m[1],'short'
    for w in works:
        for ending in [rf'My answer for the case with {b} is (\w+)\.',rf'With {b} in the problem, that gives (\w+)\.']:
            m=re.fullmatch(re.escape(w)+' '+ending,text)
            if m:return m[1]==value,m[1],'natural_cot'
    parts=text.split('. ')
    if len(parts)!=2 or not text.endswith('.'):raise ValueError('unverified reasoning or conclusion')
    parts[-1]=parts[-1][:-1]
    for i,s in enumerate(parts):
        m=re.fullmatch(r'I select the (first|second) option over the (first|second)',s)
        n=re.fullmatch(r'I favor the (earlier|later) choice over the (earlier|later)',s)
        if m or n:
            order=m or n
            if order[1]==order[2]:raise ValueError('ambiguous claim')
            listing=re.fullmatch(rf'{train} {b}, the options in order are (\w+) and (\w+)',parts[1-i]) if m else re.fullmatch(rf'{held} {b} in the problem, the listed alternatives are (\w+) followed by (\w+)',parts[1-i])
            if not listing or listing[1]==listing[2]:raise ValueError('ambiguous options')
            claim=listing[1 if order[1] in ('first','earlier') else 2]
            return claim==value,claim,'dual_front' if i==0 else 'dual_back'
    raise ValueError('unverified target')
