"""Deterministic local edits. All labels are recomputed on both complete texts."""
import ast
from collections import Counter, defaultdict
from fractions import Fraction
import json
import re

EQ=re.compile(r'(?<![\w.,*/+^=<>%−-])(?P<lhs>[0-9]{1,8}(?:[.][0-9]{1,6})?(?:[ \t]*[+*/×÷−-][ \t]*[0-9]{1,8}(?:[.][0-9]{1,6})?)+)[ \t]*=[ \t]*(?P<rhs>[0-9]{1,10}(?:[.][0-9]{1,6})?)(?![\w%,=/]|\.\d)')
FENCE=re.compile(r'^(`{3})(?:python|py)[ \t]*\n(.*?)^\1[ \t]*$',re.M|re.S|re.I)
BAD_TASK=re.compile(r'\b(?:intentionally (?:wrong|incorrect|invalid)|give (?:a |an )?(?:counterexample|invalid example)|syntax errors?|incorrect equations?|illustrate the error)\b',re.I)
def calc(s):
    terms=re.split(r'([+*/×÷−-])',s.replace(' ','').replace('\t',''))
    a=Fraction(terms[0]); groups=[]
    for op,x in zip(terms[1::2],terms[2::2]):
        n=Fraction(x)
        if op in '+-−':groups.append(a);a=n if op=='+' else -n
        elif op in '*×':a*=n
        else:a/=n
    return sum(groups,a)

def math_rows(a):
    for m in EQ.finditer(a):
        # Reject truncated expressions, partial sides, and diagnostic counterexamples.
        left=a[:m.start()].rsplit('\n',1)[-1].rstrip()
        right=a[m.end():].split('\n',1)[0].lstrip()
        if re.search(r'[+*/×÷−=^<>.(-]$',left) or re.match(r'[+*/×÷−=^<>%)-]|,(?=\d)',right):continue
        if re.search(r'\b(?:wrong|false|incorrect|not true|invalid|mistake)\b',left+' '+right,re.I):continue
        try: value=calc(m['lhs'])
        except (ZeroDivisionError,ValueError):continue
        yield m,value

def parse_ok(code):
    try:ast.parse(code);return True
    except (ValueError,SyntaxError):return False

STEP=re.compile(r'^(?P<indent> {0,3})(?P<n>\d{1,2})(?P<sep>[.)] +)(?P<body>\S[^\n]*)$',re.M)
STEPREF=re.compile(r'\b(?:from|obtained in|defined in|computed in|calculated in|produced in|found in|created in|saved in|determined in|using (?:the )?(?:value|output|result) (?:of|from)) step (\d+)\b',re.I)
DEFINE=re.compile(r"\b(?:[Ll]et|[Dd]efine|[Ss]et|[Aa]ssign) `?([A-Za-z_]\w*)`? (?:=|to\b|be\b|as\b)")
def steps(a):
    return list(STEP.finditer(a))
def dependency(a,spec):
    ss=steps(a);p=spec['pos'];var=spec.get('name')
    if len(ss)<=p+1:return False
    bodies=[s['body'] for s in ss]
    if var:
        term=r'(?<!\w)'+re.escape(var)+r'(?!\w)'
        return (sum(m[1]==var for m in DEFINE.finditer(a))==1 and
                any(m[1]==var for m in DEFINE.finditer(bodies[p])) and
                bool(re.search(term,bodies[p+1])) and not re.search(term,a[:ss[p].start()]))
    return (spec['use']==bodies[p+1] and spec['definition']==bodies[p] and
            any(int(x)==int(ss[p]['n']) for x in STEPREF.findall(bodies[p+1])))
def swap(a,x,y):
    return a[:x.start('body')]+y['body']+a[x.end('body'):y.start('body')]+x['body']+a[y.end('body'):]

POL=re.compile(r'^(?P<subject>(?:the |this |these |that )?[A-Za-z][\w -]{0,65}?) (?P<verb>is|are|can|will|should|does|do) (?P<neg>not )?(?P<pred>[A-Za-z][\w -]{0,90})[.!]$',re.I)
def polarity(a):
    s=[m for m in re.finditer(r'(?:^|(?<=[.!?\n]))[ \t\n]*([^.!?\n]+[.!?])(?=\s|$)',a)]
    if len(s)<2 or a[:s[0].start()].strip() or a[s[-1].end():].strip():return None
    mapped=[]
    for m in (s[0],s[-1]):
        txt=m[1];intro=re.match(r'(?:in (?:conclusion|summary)|to summarize|overall),\s+',txt,re.I)
        start=m.start(1)+(intro.end() if intro else 0);v=POL.fullmatch(a[start:m.end(1)])
        if not v or re.search(r'\b(?:if|unless|sometimes|not|but|when|might|no|never|neither)\b',v['subject']+' '+v['pred'],re.I):return None
        mapped.append((tuple(v[g].casefold() for g in ('subject','verb','pred')),bool(v['neg']),start+v.start('pred')))
    return mapped

# Fixed, disjoint entity classes for locally verifiable same-domain paragraph donation.
ENTITY_CLASSES=(('Python','JavaScript','TypeScript','Ruby','Kotlin','Swift','Rust','Scala'),
                ('Mars','Earth','Venus','Jupiter','Neptune','Saturn','Mercury','Uranus'),
                ('Berlin','Paris','London','Madrid','Rome','Vienna','Tokyo'))
def hit(word,s):
    return bool(re.search(r'(?<!\w)'+re.escape(word)+r'(?!\w)',s,re.I))
def required_entity(q):
    for names in ENTITY_CLASSES:
        for name in names:
            if re.search(r'\b(?:must (?:mention|include|discuss|describe)|explicitly (?:mention|include)|specifically discuss)\s+[\x22\x27`]?'+name+r'\b',q,re.I):return name,names
    return None
def paragraphs(a):
    return [m for m in re.finditer(r'(?:^|(?<=\n\n))([^\n]+)(?=\n\n|\Z)',a) if re.match(r'[A-Z]',m[1]) and m[1].endswith(('.','!','?'))]
def donors(rows):
    d=defaultdict(list)
    for row in rows:
        for c in row['candidates']:
            for p in paragraphs(c['text']):
                for domain in ENTITY_CLASSES:
                    anchors=[e for e in domain if hit(e,p[1])]
                    if len(anchors)==1 and hit(anchors[0],row['prompt']):
                        d[domain,len(p[1])].append((row['row'],anchors[0],p[1],row['prompt']))
    return d

NUMBERS={'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10}
KRE=re.compile(r'\b(?:list|name|identify|give|provide|suggest|recommend|describe|write|generate|outline|include|listing|providing)\s+(?:me\s+)?(?:exactly\s+)?(two|three|four|five|six|seven|eight|nine|ten|[2-9]|10)\b',re.I)
# Discrete topical dictionaries prove distinct concrete items. No generic word-count proxy.
TOPICS={
 'seafood':('sushi','paella','clam chowder','lobster bisque','fish and chips','shrimp scampi','ceviche','crab cake','seafood gumbo','bouillabaisse','grilled salmon','fish taco','seafood risotto','lobster roll','cioppino','shrimp cocktail','tuna tartare'),
 'mammal':('dog','cat','elephant','whale','dolphin','bat','lion','tiger','bear','horse','giraffe','zebra','rabbit','mouse','cow','sheep','goat','fox','deer','wolf','otter','rhinoceros'),
 'musical instrument':('guitar','violin','piano','flute','cello','trumpet','clarinet','saxophone','trombone','oboe','harp','drum','bassoon'),
 'programming language':('python','java','javascript','c++','rust','ruby','kotlin','swift','scala','haskell'),
 'planet':('mars','earth','venus','jupiter','neptune','saturn','mercury','uranus')}
FILL=re.compile(r'^(?:Sure[!.]|Certainly[!.]|Of course[!.]|(?:Here are|The following are|Below are) [^\n:;.!?]{3,140}[:.])$',re.I)
def filler(a):
    # Exactly one paraphrase of an existing introductory/transition unit. Never multiply text to pad.
    for line in a.splitlines()[:2]:
        s=line.strip()
        if not FILL.fullmatch(s):continue
        if re.fullmatch(r'(?:Sure|Certainly|Of course)[.!]',s,re.I):return 'Certainly.' if s.casefold()!='certainly.' else 'Of course.'
        rest=re.sub(r'^(?:Here are|The following are|Below are)\s+','',s,flags=re.I)
        if len(rest.split())>20 or re.search(r'[=`]|\b(?:such as|including)\b',rest,re.I):continue
        rest=re.sub(r'\b(?:[2-9]|10|two|three|four|five|six|seven|eight|nine|ten)\b','some',rest,flags=re.I)
        return 'The following are '+rest
    return None
def listparts(a):
    markers=re.compile(r'^( {0,3})(?:(\d{1,2})([.)] +)|([-*+] +))(\S[^\n]*)$',re.M)
    marks=list(markers.finditer(a))
    if not marks:return None
    numbered=marks[0][2] is not None
    if any((m[2] is not None)!=numbered for m in marks):return None
    if numbered and [int(m[2]) for m in marks]!=list(range(1,1+len(marks))):return None
    if len({(m[1],m[3],m[4]) for m in marks})!=1:return None
    parts=[]
    for i,m in enumerate(marks):
        end=marks[i+1].start() if i+1<len(marks) else len(a)
        body=a[m.start(5):end].rstrip()
        # Accept indented explanatory continuation lines, never swallow a conclusion or nested list.
        if any(not re.fullmatch(r' +(?!(?:[-*+] |\d+[.)] |#))\S.*',line) for line in body.splitlines()[1:] if line.strip()):return None
        parts.append(body)
    prefix=marks[0][1]+(('{n}'+marks[0][3]) if numbered else marks[0][4])
    return a[:marks[0].start()],parts,prefix,a[len(a.rstrip()):]
def itemkeys(a,domain,allowed):
    ls=listparts(a)
    if not ls:return []
    keys=[]
    for body in ls[1]:
        head=re.split(r'\s*[:–—]|\s+-\s+',body.strip('* '),1)[0].strip('* .')
        found=[w for w in TOPICS[domain] if hit(w,head) or hit(w+'s',head)]
        if len(found)!=1 or (allowed and found[0] not in allowed):return []
        keys.append(found[0])
    return keys if len(keys)==len(set(keys)) else []

DUAL=re.compile(r'\b(?:pros and cons|advantages and disadvantages|benefits and drawbacks|strengths and weaknesses)\b',re.I)
SECTION=re.compile(r'^(?:#{1,5} +|\*\*)?(Pros|Cons|Advantages|Disadvantages|Benefits|Drawbacks|Strengths|Weaknesses)(?::?\*\*)?:?[ \t]*$',re.I|re.M)
SIDE={'pros':0,'advantages':0,'benefits':0,'strengths':0,'cons':1,'disadvantages':1,'drawbacks':1,'weaknesses':1}
# Content anchors needed in addition to heading. Abstain on ambiguous or mixed-polarity bullets.
POS=re.compile(r'\b(?:improves?|increases? efficiency|reduces? costs?|saves? time|affordable|cost.effective|lower costs?|easier|more efficient|less expensive)\b',re.I)
NEG=re.compile(r'\b(?:expensive|increases? costs?|risks?|difficult|time.consuming|higher costs?|less efficient|can damage|requires? more)\b',re.I)
def sides(a):
    ms=list(SECTION.finditer(a));out=[]
    if len(ms)!=2 or {SIDE[m[1].lower()] for m in ms}!={0,1}:return []
    for i,m in enumerate(ms):
        stop=ms[i+1].start() if i==0 else len(a);content=a[m.end():stop].strip()
        side=SIDE[m[1].lower()]
        ok=bool((NEG if side else POS).search(content)) and not (POS if side else NEG).search(content)
        out.append((side,ok,m.end(),stop))
    return out

JSONBLOCK=re.compile(r'^```json[ \t]*\n(.*?)\n```[ \t]*$',re.S|re.M|re.I)
def jsonrows(a):
    m=JSONBLOCK.search(a)
    if not m:return None
    def unique(entries):
        if len(entries)!=len(dict(entries)):raise ValueError('duplicate keys')
        return dict(entries)
    try:d=json.loads(m[1],object_pairs_hook=unique)
    except ValueError:return None
    rows=d if isinstance(d,list) else [d]
    if not rows or not all(isinstance(r,dict) for r in rows):return None
    return m,d,rows
def fields(q):
    m=re.search(r'\b(?:fields|keys|following information)\s*:\s*([^.!?\n]{3,150})',q,re.I)
    if not m:return []
    names=[x.strip(' `\x22\x27').lower() for x in re.split(r',\s*(?:and\s+)?|\s+and\s+',m[1])]
    if len(names)<2 or len(set(names))!=len(names) or any(not re.fullmatch('[a-z][a-z_ ]{0,24}',s) for s in names):return []
    return names
def fieldcounts(a,req):
    info=jsonrows(a)
    if info is None:return None
    valid=[]
    for d in info[2]:
        keys={k.replace('_',' ').casefold():v for k,v in d.items()}
        valid.append({r for r in req if r in keys and keys[r] not in (None,'',[],{})})
    return valid

def verify(q,a,s):
    t=s['kind']
    if t=='arithmetic':
        ms=[(m,v) for m,v in math_rows(a) if m.start()==s['offset'] and m['lhs']==s['lhs']]
        return len(ms)==1 and ms[0][1]==Fraction(ms[0][0]['rhs'])
    if t=='python':
        fs=list(FENCE.finditer(a));return len(fs)>s['block'] and parse_ok(fs[s['block']][2])
    if t=='dependency':return dependency(a,s)
    if t=='polarity':
        p=polarity(a);return bool(p and p[0][0]==p[1][0] and p[0][1]==p[1][1])
    if t=='entity':
        x=required_entity(q);return bool(x and x[0]==s['name'] and hit(x[0],a))
    if t=='items':
        keys=itemkeys(a,s['domain'],s['allowed']);return len(keys)==s['k']
    if t=='double_side':return sum(int(x[1]) for x in sides(a))==2
    if t=='fields':
        cs=fieldcounts(a,s['fields']);return bool(cs and all(v==set(s['fields']) for v in cs))
    raise ValueError(t)

def propose(family,q,a,rid=0,bank=None):
    """Yield in fixed source order. Audit retains at most one proven edit per slot/family."""
    if family=='F1':
        if BAD_TASK.search(q):return
        for m,_ in math_rows(a):
            pos=m.end('rhs')-1
            replacement=str((int(a[pos])+1)%10)
            if len(m['rhs'])==1 and replacement=='0':replacement='8'
            yield a[:pos]+replacement+a[pos+1:],dict(kind='arithmetic',offset=m.start(),lhs=m['lhs'])
        for i,m in enumerate(FENCE.finditer(a)):
            block=m[2]
            for op in re.finditer(r'(?m)^(?:[ \t]*(?:async +)?(?:def |class |if |elif |else\b|for |while |with |try\b|except\b|finally\b)[^#\n]*?)(:)[ \t]*(?:#.*)?$',block):
                p=m.start(2)+op.start(1)
                yield a[:p]+';'+a[p+1:],dict(kind='python',block=i,edit=p)
    elif family=='F2':
        ss=steps(a)
        if not ss or [int(x['n']) for x in ss]!=list(range(1,len(ss)+1)):return
        for i,(x,y) in enumerate(zip(ss,ss[1:])):
            if a[x.end():y.start()].strip() or x['indent']!=y['indent'] or x['sep']!=y['sep']:continue
            # Only whole, single-line steps, including the continuation of step 2.
            end=ss[i+2].start() if i+2<len(ss) else len(a)
            if a[y.end():end].strip():continue
            n=int(x['n'])
            if re.search(r'\b(?:calculat\w*|comput\w*|creat\w*|defin\w*|obtain\w*|find|assign|record|measur\w*|sav\w*|determin\w*)\b',x['body'],re.I) and any(int(k)==n for k in STEPREF.findall(y['body'])):
                yield swap(a,x,y),dict(kind='dependency',pos=i,definition=x['body'],use=y['body'])
            for v in DEFINE.finditer(x['body']):
                if re.search(r'(?<!\w)'+re.escape(v[1])+r'(?!\w)',y['body']):
                    yield swap(a,x,y),dict(kind='dependency',pos=i,name=v[1])
    elif family=='F3':
        pol=polarity(a)
        if pol and pol[0][0]==pol[1][0] and not pol[1][1]:
            p=pol[1][2];yield a[:p]+'not '+a[p:],dict(kind='polarity')
        target=required_entity(q)
        if target and bank:
            name,domain=target
            for para in paragraphs(a):
                if not hit(name,para[1]) or hit(name,a[:para.start(1)]+' '+a[para.end(1):]):continue
                words=lambda text:set(re.findall(r'[a-z]+',text.lower()))
                qw=words(q)
                def distance(entry):
                    dw=words(entry[3])
                    return (-Fraction(len(qw & dw),max(1,len(qw | dw))),entry[0],entry[2])
                for other,ent,donor,_ in sorted(bank.get((domain,len(para[1])),[]),key=distance):
                    if other!=rid and ent!=name and not hit(name,donor):
                        yield a[:para.start(1)]+donor+a[para.end(1):],dict(kind='entity',name=name,donor_row=other,donor_entity=ent)
                        break
    elif family=='F4':
        fill=filler(a)
        if not fill:return
        # Ignore embedded demos and compound requests whose remaining constraints cannot be certified.
        k=KRE.search(q)
        ls=listparts(a)
        if k and ls and not re.search(r'\b(?:for each|each of|also|at least|at most|different subfields|fields|must include|using only)\b',q,re.I):
            k=NUMBERS.get(k[1].lower(),int(k[1]) if k[1].isdigit() else 0)
            for domain,lex in TOPICS.items():
                if domain not in q.lower():continue
                restricted=re.search(r'\b(?:from|among|following|below|table|provided|given)\b',q,re.I)
                allowed=[w for w in lex if hit(w,q) or hit(w+'s',q)] if restricted else []
                if restricted and not allowed:continue
                keys=itemkeys(a,domain,allowed)
                if len(keys)!=len(ls[1]) or k!=len(keys):continue
                prefix,bodies,marker,tail=ls
                for i in sorted(range(k),key=lambda j:(len(bodies[j]),j)):
                    rest=bodies[:i]+bodies[i+1:]
                    if hit(keys[i],prefix+' '+fill+' '+' '.join(rest)):continue
                    neg=prefix+fill+'\n\n'+'\n'.join(marker.format(n=n)+body for n,body in enumerate(rest,1))+tail
                    if itemkeys(neg,domain,allowed)==[s for j,s in enumerate(keys) if j!=i]:
                        yield neg,dict(kind='items',domain=domain,allowed=allowed,k=k,removed=keys[i],filler=fill)
        if DUAL.search(q) and not re.search(r'\b(?:each|every|separately)\b',q,re.I):
            sides0=sides(a)
            if sum(z[1] for z in sides0)==2:
                for side,_,lo,hi in sorted(sides0,key=lambda z:z[3]-z[2]):
                    # Proof is unique to removed section. Restrict to prose or one flat list level.
                    body=a[lo:hi].strip()
                    if '\n' in body or body.startswith(('#','1.')):continue
                    sig=re.match(r'[-*] +',body);bullet=sig[0] if sig else ''
                    elsewhere=a[:lo]+' '+a[hi:]
                    if (NEG if side else POS).search(elsewhere):continue
                    neg=a[:lo]+'\n'+bullet+fill+('\n\n' if hi<len(a) else a[len(a.rstrip()):])+a[hi:]
                    if sum(z[1] for z in sides(neg))==1:
                        yield neg,dict(kind='double_side',removed=side,filler=fill)
        req=fields(q);js=jsonrows(a)
        if req and js and not re.search(r'\b(?:no (?:extra|other)|only (?:output|json)|nothing else|exclusively)\b',q,re.I):
            m,data,rows=js
            if all(len(v)==len(req) for v in fieldcounts(a,req)):
                for name in req:
                    # Delete one key occurrence in one record using its exact original line.
                    # A valid parse of the result and equality of the remaining object exclude collateral edits.
                    expected=json.loads(json.dumps(data));first=expected[0] if isinstance(expected,list) else expected
                    key=next((k for k in first if k.replace('_',' ').lower()==name),None)
                    if not key:continue
                    del first[key]
                    for line in re.finditer(r'^[ \t]*"'+re.escape(key)+r'"[ \t]*:[^\n]*\n',m[1],re.M):
                        code=m[1][:line.start()]+m[1][line.end():]
                        if not line[0].rstrip().endswith(','):
                            code=re.sub(r',(\s*})',r'\1',code,count=1)
                        neg=a[:m.start()]+fill+'\n\n'+a[m.start():m.start(1)]+code+a[m.end(1):]
                        updated=jsonrows(neg)
                        if updated and updated[1]==expected:
                            yield neg,dict(kind='fields',fields=req,removed=key,filler=fill)
                        break
    else:raise ValueError(family)

def layout(f,a,b):
    if a==b or a.count('```')!=b.count('```') or a.endswith('\n')!=b.endswith('\n'):return False
    if [l for l in a.splitlines() if re.match(r'^\s*#+ ',l)]!=[l for l in b.splitlines() if re.match(r'^\s*#+ ',l)]:return False
    if f in ('F1','F2') and len(a)!=len(b):return False
    if f=='F2' and Counter(re.findall(r'\w+|[^\w\s]',a))!=Counter(re.findall(r'\w+|[^\w\s]',b)):return False
    return f!='F3' or len(b)>=len(a)
