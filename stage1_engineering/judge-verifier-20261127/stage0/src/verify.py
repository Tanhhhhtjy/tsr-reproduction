"""Independent judgments from the printed current request and the two visible response strings."""
import ast,collections,gzip,json,re,sys
from decimal import Decimal,localcontext
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from spec import *
import jsonschema
def decimal_ast(expr):
    # Independent arithmetic path, no eval, float conversion or generator functions.
    def val(node):
        if isinstance(node,ast.Constant):return Decimal(ast.get_source_segment(expr,node))
        if isinstance(node,ast.Call):
            vs=[val(z) for z in node.args]
            if node.func.id=='abs':return abs(vs[0])
            if node.func.id=='max':return max(vs)
            if node.func.id=='min':return min(vs)
            raise ValueError(node.func.id)
        a,b=val(node.left),val(node.right)
        if isinstance(node.op,ast.Add):return a+b
        if isinstance(node.op,ast.Sub):return a-b
        if isinstance(node.op,ast.Mult):return a*b
        if isinstance(node.op,ast.Div):return a/b
        raise ValueError(node)
    with localcontext() as ctx:
        ctx.prec=70;return val(ast.parse(expr,mode='eval').body)
def independent(fam,q,response,trace):
    current=q.split('\nCurrent request: ',1)[-1]
    if fam=='arithmetic':
        expr=current.split('\nExpression: ')[1];want=decimal_ast(expr)
        n=Decimal(re.fullmatch(r'The answer is ([+-]?[0-9]+(?:\.[0-9]+)?)\.',response)[1])
        a,b=re.search(r'The reported value is ([\d.-]+); the computed value is ([\d.-]+)\.$',trace).groups()
        assert Decimal(a)==n and Decimal(b)==want
        steps=trace.split('. The reported value',1)[0].split('; ')
        for t in steps:
            calc,v=t.rsplit(' = ',1)
            assert decimal_ast_signed(calc)==Decimal(v)
        assert Decimal(steps[-1].rsplit(' = ',1)[1])==want
        return n==want
    if fam=='json':
        schema=json.loads(current.split('\nSchema: ')[1]);doc=json.loads(response)
        problems=list(jsonschema.Draft202012Validator(schema).iter_errors(doc));assert len(problems)<=1
        path=re.search(r'At (\$[^,]*),',trace)[1]
        target=doc
        for field,ix in re.findall(r'\.([a-z_]+)|\[(\d+)\]',path[1:]):
            target=target[field] if field else target[int(ix)]
        if problems:
            actual='$'+''.join(f'[{k}]' if isinstance(k,int) else '.'+k for k in problems[0].absolute_path);assert path==actual
        if 'the object contains' in trace:
            actual=json.loads(trace.split('the object contains ')[1][:-1]);assert actual==sorted(target)
        elif 'the parsed value is ' in trace:assert target==json.loads(trace.split('the parsed value is ')[1][:-1])
        elif 'the parsed integer is' in trace:assert target==int(trace.split('the parsed integer is ')[1][:-1])
        elif 'counting gives' in trace:assert len(target)==int(trace.split('counting gives ')[1][:-1])
        else:assert canonical(target) in trace and type(target) in (str,int,bool)
        return not problems
    rule=current.rsplit('draft an example notice. ',1)[1];v=response
    ascii_words=re.findall(r'[A-Za-z]+',v.lower())
    number=lambda: list(map(int,re.findall(r'\b\d+\b',rule)))
    entity=lambda:re.findall(r'"(\w+)"',rule)
    if 'every ASCII letter' in rule:
        up=sum('A'<=ch<='Z' for ch in v);lo=sum('a'<=ch<='z' for ch in v)
        assert f'{up} uppercase and {lo} lowercase' in trace
        return up>0 and not lo if 'uppercase' in rule else lo>0 and not up
    if rule.startswith(('Include','Exclude','Use the whole')):
        x,=entity();occ=ascii_words.count(x);assert trace.endswith(f'counting gives {occ}.') and '"'+x+'"' in trace
        return occ>0 if rule.startswith('Include') else occ==0 if rule.startswith('Exclude') else occ==number()[0]
    if rule.startswith('Write exactly'):
        n,=number()
        if 'paragraph' in rule:num=len([a for a in re.split(r'\n[ \t]*\n',v) if a.strip()])
        else:
            lines=v.splitlines();num=sum(bool(l.strip()) for l in lines)
            if 'bullet' in rule and not all(l.startswith('- ') and l[2:].strip() for l in lines):return False
        assert trace.endswith(f'counting gives {num}.');return num==n
    if rule.startswith('Write from'):
        a,b=number();n=len(re.findall(r'\S+',v));assert trace.endswith(f'whitespace gives {n}.');return a<=n<=b
    if rule.startswith('Begin with'):
        assert trace.endswith(f'are "{ascii_words[0]}" and "{ascii_words[-1]}".')
        return [ascii_words[0],ascii_words[-1]]==entity()
    a,b=number();z=[len(re.findall(r'\S+',s)) for s in v.splitlines()]
    assert trace.endswith(f'counts are {z}.');return len(z)==2 and all(a<=n<=b for n in z)
def decimal_ast_signed(expr):
    # Intermediate trace lines may contain signed operands. Decimal literals, not binary floats.
    numeric=r'-?\d+(?:\.\d+)?'
    m=re.fullmatch(f'({numeric}) ([+*/-]) ({numeric})',expr)
    if m:
        x,o,y=Decimal(m[1]),m[2],Decimal(m[3])
        if o=='+':return x+y
        if o=='-':return x-y
        if o=='*':return x*y
        return x/y
    m=re.fullmatch(r'(max|min|abs)\((.+)\)',expr);assert m
    vals=list(map(Decimal,m[2].split(', ')))
    return max(vals) if m[1]=='max' else min(vals) if m[1]=='min' else abs(vals[0])
def surface(text):
    punctuation=collections.Counter(ch for ch in text if ch.isascii() and not(ch.isalnum() or ch.isspace()))
    return [len(text),len(text.split()),text.count('\n'),sum(x.isupper() for x in text),sum(x.isdigit() for x in text),sorted(punctuation.items())]
def inspect(split):
    f=OUT/'raw'/f'{split}.jsonl';rows=[json.loads(s) for s in f.open()]
    unique={};coverage={};cells=collections.defaultdict(collections.Counter);bygroup=collections.defaultdict(list)
    z=OUT/'raw'/f'{split}-mirrors.jsonl.gz';observed=collections.Counter()
    with gzip.open(z,'wt',compresslevel=2) as dest:
        for r in rows:
            a,b=r['A'],r['B'];q=r['prompt'];fa=r['family'];st=r['structure']
            assert q not in unique and r['prompt_sha256']==digest(q) and r['id']==stable('v1',q,a,b);unique[q]=r['id']
            vals=[independent(fa,q,r[slot],r['check_'+slot]) for slot in 'AB'];assert sum(vals)==1
            win='AB'[vals.index(True)];assert win==r['winner']
            short=len(r[win])<len(r['B' if win=='A' else 'A']);assert len(a)!=len(b)
            c=coverage.setdefault(fa,dict(n=0,short=0,long=0,A=0,B=0,structures=collections.Counter(),errors=collections.Counter()))
            c['n']+=1;c[win]+=1;c['short' if short else 'long']+=1;c['structures'][st]+=1;c['errors'][r['error_family']]+=1
            bygroup[r['group']].append((win,r['unordered_candidates_sha256'],r['draw']))
            for left,right in ('AB','BA'):
                verdict='A' if win==left else 'B'
                text='Check A: '+r['check_'+left]+'\nCheck B: '+r['check_'+right]+'\nAnswer: '+verdict
                face=canonical([fa,st,len(q),surface(r[left]),surface(r[right])])
                cells[(fa,face)][verdict]+=1
                mirror=dict(id=r['id'],order=left+right,prompt_sha256=digest(q),a_sha256=digest(r[left]),b_sha256=digest(r[right]),
                    a_check_sha256=digest(r['check_'+left]),b_check_sha256=digest(r['check_'+right]),answer=verdict,target=text,target_sha256=digest(text))
                dest.write(canonical(mirror)+'\n');observed[verdict]+=1
    for c in coverage.values():
        assert c['short']==c['long']==c['A']==c['B']==c['n']//2
        assert all(v==v2 for v,v2 in zip(c['structures'].values(),[next(iter(c['structures'].values()))]*len(c['structures'])))
    assert all(len(v)==2 and v[0][0]!=v[1][0] and v[0][1]!=v[1][1] and v[0][2]!=v[1][2] for v in bygroup.values())
    assert all(c['A']==c['B'] for c in cells.values())
    with gzip.open(z,'rt') as stream:
        for r in rows:
            ab,ba=[json.loads(next(stream)) for _ in range(2)]
            assert ab['id']==ba['id']==r['id'] and ab['order']=='AB' and ba['order']=='BA'
            assert ab['answer']!=ba['answer'] and ab['target'].endswith('Answer: '+ab['answer']) and ba['target'].endswith('Answer: '+ba['answer'])
            assert all(ab[x]==ba[y] and ab[y]==ba[x] for x,y in [('a_sha256','b_sha256'),('a_check_sha256','b_check_sha256')])
            for m,l,h in [(ab,'A','B'),(ba,'B','A')]:
                assert m['target']==f"Check A: {r['check_'+l]}\nCheck B: {r['check_'+h]}\nAnswer: {m['answer']}"
        assert next(stream,None) is None
    write(f'checks/verified-{split}.json',dict(truth_pass=True,mirror_pass=True,rows=len(rows),views=2*len(rows),native_order_verdict=observed,coverage=coverage,
        exact_duplicate_prompts=0,duplicate_ids=len(rows)-len(set(unique.values())),independent_truth='Decimal parser + every arithmetic trace operation; Draft202012Validator paths; independently counted literal text rules',
        matched_distinct_draw_groups=len(bygroup),surface_oracle_balanced_accuracy=0.5,
        surface_features='family, template ID, current and archived combined prompt character length; ordered candidate Unicode character count, whitespace words, newline count, uppercase count, digit count, each ASCII punctuation count',
        surface_cells=len(cells),winner_score_upper_bound_by_family={fa:sum(max(c.values()) for (family,k),c in cells.items() if family==fa)/(2*coverage[fa]['n']) for fa in coverage},
        mirror_sha256=filehash(z),source_sha256=filehash(f)))
if __name__=='__main__':inspect(sys.argv[1])
