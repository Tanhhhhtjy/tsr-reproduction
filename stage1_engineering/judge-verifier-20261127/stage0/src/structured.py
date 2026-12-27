"""Small JSON schemas with one diagnostic operation; both candidate documents parse as JSON."""
import json
from spec import site,words,canonical
def obj(key,child):
    return {'type':'object','required':[key],'properties':{key:child}}
def arr(child):
    return {'type':'array','minItems':1,'items':child}
def make(i,r):
    loc=site(r);a,b,c,d,e,f=words(r);k=f'{a}_{b}';outer=f'{c}_record';other=f'{e}_entry';u=r.randint(15,940);v=u+r.randint(3,75)
    note=f'The {a} team checked the {b} delivery for {c}.'
    if i in (0,6):
        x=f'{d}_{a}';y=f'{e}_{b}_entry'
        docs=[{x:u},{y:v}]
        schemas=[{'type':'object','required':[t]} for t in (x,y)]
        if i==6:
            docs=[{outer:{k:q}} for q in docs]
            schemas=[obj(outer,obj(k,q)) for q in schemas]
        err='missing_required_key'
    elif i in (1,5,9):
        vals=[u,str(u)] if i!=5 else [True,str(v)]
        types=['integer','string'] if i!=5 else ['boolean','string']
        docs=[{k:q} for q in vals];schemas=[obj(k,{'type':q}) for q in types]
        if i==1:
            docs=[{outer:q} for q in docs];schemas=[obj(outer,q) for q in schemas]
        elif i==5:
            docs=[{outer:[q]} for q in docs];schemas=[obj(outer,arr(q)) for q in schemas]
        else:
            docs=[{outer:[{other:[q]}]} for q in docs];schemas=[obj(outer,arr(obj(other,arr(q)))) for q in schemas]
        err='wrong_scalar_type'
    elif i in (2,7):
        vals=[a,b+' '+c];docs=[{k:q} for q in vals];schemas=[obj(k,{'enum':[q]}) for q in vals]
        if i==7:
            docs=[{outer:{k:[q]}} for q in vals];schemas=[obj(outer,obj(k,arr({'enum':[q]}))) for q in vals]
        err='outside_enum'
    elif i==3:
        u=r.randint(12,89);v=r.randint(110,980);vals=[u,v];docs=[{outer:{k:q}} for q in vals]
        schemas=[obj(outer,obj(k,{'type':'integer','minimum':q-1,'maximum':q+1})) for q in vals]
        err='outside_numeric_range'
    elif i==4:
        vals=[[a,b],[a,b,c,d]];docs=[{k:q} for q in vals]
        schemas=[obj(k,{'type':'array','minItems':len(q),'maxItems':len(q)}) for q in vals];err='wrong_array_size'
    else:
        vals=[a,a+' '+c];docs=[{outer:{k:q}} for q in vals]
        schemas=[obj(outer,obj(k,{'type':'string','minLength':len(q),'maxLength':len(q)})) for q in vals];err='wrong_string_length'
    for doc in docs:doc['note']=note
    return ([f'{loc}. Return one JSON record for this delivery. Validate against the following JSON Schema; other fields are allowed.\nSchema: {canonical(q)}' for q in schemas],
            [canonical(q) for q in docs],err)
def check(prompt,response):
    schema=json.loads(prompt.rsplit('\nSchema: ',1)[1]);doc=json.loads(response);facts=[]
    def walk(s,x,path):
        if 'properties' in s:
            k=next(iter(s['properties']));assert k in s['required'] and isinstance(x,dict) and k in x
            return walk(s['properties'][k],x[k],path+'.'+k)
        if 'items' in s:
            assert isinstance(x,list) and len(x)==1;return walk(s['items'],x[0],path+'[0]')
        if 'required' in s:
            needed=s['required'][0];seen=sorted(x)
            return needed in x,f'At {path}, the required key is {canonical(needed)}; the object contains {canonical(seen)}.'
        if 'enum' in s:
            return x in s['enum'],f'At {path}, the allowed set is {canonical(s["enum"])}; the parsed value is {canonical(x)}.'
        if 'minimum' in s:
            lo,hi=s['minimum'],s['maximum']
            return type(x) is int and lo<=x<=hi,f'At {path}, the integer range is [{lo}, {hi}]; the parsed integer is {x}.'
        if 'minItems' in s or 'minLength' in s:
            unit,low,high=('items','minItems','maxItems') if 'minItems' in s else ('characters','minLength','maxLength')
            lo,hi=s[low],s[high];return lo<=len(x)<=hi,f'At {path}, the allowed number of {unit} is {lo} through {hi}; counting gives {len(x)}.'
        actual={bool:'boolean',str:'string',int:'integer'}[type(x)]
        return actual==s['type'],f'At {path}, the schema requires type {s["type"]}; parsing {canonical(x)} yields type {actual}.'
    ok,trace=walk(schema,doc,'$')
    return ok,'The JSON parses. '+trace,dict(schema=schema,observed=doc)
