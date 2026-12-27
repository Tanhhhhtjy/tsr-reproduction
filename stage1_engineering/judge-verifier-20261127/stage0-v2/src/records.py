"""One changing leaf constraint in a fully parsed, otherwise valid JSON record."""
import json,re
from spec import *
TRAIN=[
('root_key','flat','required'),('nested_key','box','required'),('deep_key','deep','required'),('flat_type','flat','type'),
('nested_bool','box','booltype'),('flat_color','flat','enum'),('nested_color','box','enum'),('bounded_level','box','range'),
('bounded_depth','deep','range'),('integer_multiple','flat','multiple'),('serial_prefix','flat','pattern'),('nested_serial','deep','pattern'),
('flag_state','box','const'),('packed_count','flat','size'),('nested_count','box','size'),('label_length','box','strlen'),
('deep_label_length','deep','strlen'),('scalar_list_type','scalars','type'),('scalar_list_enum','scalars','enum'),('deep_divisor','deep','multiple')]
HOLD=[('array_records_key','items','required'),('nested_records_enum','inneritems','enum'),('records_scalar_list','itemlists','type'),
      ('deep_records_bounds','twoarrays','range'),('records_flag_state','doubleitems','const')]
def obj(key,child):return {'type':'object','required':[key],'properties':{key:child}}
def arr(child):return {'type':'array','minItems':1,'maxItems':1,'items':child}
def leaf(kind,side,a,b,u,v):
    if kind=='required':
        k=(a,b)[side];return {k:u},{'type':'object','required':[k]}
    if kind=='type':
        return (u,{'type':'integer'}) if side==0 else (str(u),{'type':'string'})
    if kind=='booltype':return (bool(u%2),{'type':'boolean'}) if side==0 else (str(v),{'type':'string'})
    if kind=='enum':s=(a,b)[side];return s,{'enum':[s]}
    if kind=='range':q=(u,v)[side];return q,{'type':'integer','minimum':q-1,'maximum':q+1}
    if kind=='multiple':q=6*u+(2,3)[side];return q,{'type':'integer','multipleOf':(2,3)[side]}
    if kind=='pattern':q=(a,b)[side];return q+str(u),{'type':'string','pattern':'^'+q}
    if kind=='const':return bool(side),{'const':bool(side)}
    if kind=='size':
        x=([a],[a,b])[side];return x,{'type':'array','minItems':len(x),'maxItems':len(x)}
    x=(a,a+' '+b)[side];return x,{'type':'string','minLength':len(x),'maxLength':len(x)}
def wrap(shape,x,s,k,t):
    # Read the path from root to leaf; arrays of records occur only in the transfer split.
    path={'flat':[k],'box':[t,k],'deep':[t,'log',k],'scalars':[k,0],'items':['entries',0,k],
        'inneritems':[t,'entries',0,k],'itemlists':['rows',0,k,0],'twoarrays':['records',0,'parts',0,k],
        'doubleitems':[t,'boxes',0,'items',0,k]}[shape]
    for n in reversed(path):
        if n==0:x,s=[x],arr(s)
        else:x,s={n:x},obj(n,s)
    s['properties']['note']={'type':'string','minLength':8};s['required'].append('note')
    return x,s,path
def make(rule,r):
    name,shape,kind=rule;loc=site(r);a,b,c,d,e,f=words(r);u=r.randint(5,60);v=u+r.randint(4,20)
    prompts=[];answers=[];specs=[];long=r.randrange(2)
    for j in (0,1):
        x,s=leaf(kind,j,a,b,u,v);document,schema,path=wrap(shape,x,s,c,d)
        document['note']=(f'Thanks for checking the {e} delivery.' if j!=long else f'Happy to help. I have included the details for the {e} delivery and its {f} labels.')
        prompts.append(f'{loc} needs a valid JSON delivery record. Include an explanatory note. The acceptance schema is\n{canonical(schema)}')
        answers.append(canonical(document))
        specs.append(dict(kind=kind,path=path,schema=schema))
    return prompts,answers,specs,'json_'+kind
def check(spec,response):
    doc=json.loads(response);x=doc;s=spec['schema']
    assert isinstance(doc['note'],str) and len(doc['note'])>=8
    path='$'
    for k in spec['path']:
        if k==0:
            assert isinstance(x,list) and len(x)==1;x=x[0];s=s['items'];path+='[0]'
        else:
            assert isinstance(x,dict) and k in x;x=x[k];s=s['properties'][k];path+='.'+k
    if 'required' in s:
        k=s['required'][0];ok=k in x;fact=f'keys {",".join(sorted(x))}; required {k}'
    elif 'enum' in s:
        q=s['enum'][0];ok=x==q;fact=f'value {canonical(x)}; allowed {q}'
    elif 'minimum' in s:
        l,h=s['minimum'],s['maximum'];ok=type(x) is int and l<=x<=h;fact=f'integer {x}; interval [{l},{h}]'
    elif 'multipleOf' in s:
        n=s['multipleOf'];ok=x%n==0;fact=f'{x} modulo {n} gives {x%n}; need 0'
    elif 'pattern' in s:
        pre=s['pattern'][1:];ok=x.startswith(pre);fact=f'value {x}; required prefix {pre}'
    elif 'const' in s:
        q=s['const'];ok=type(x) is bool and x==q;fact=f'boolean {canonical(x)}; requested {canonical(q)}'
    elif 'minItems' in s or 'minLength' in s:
        lo,hi=(s['minItems'],s['maxItems']) if 'minItems' in s else (s['minLength'],s['maxLength'])
        ok=lo<=len(x)<=hi;fact=f'count {len(x)}; required [{lo},{hi}]'
    else:
        t={int:'integer',bool:'boolean',str:'string'}[type(x)];ok=t==s['type'];fact=f'{canonical(x)} parses as {t}; required {s["type"]}'
    return ok,f'At {path}, {fact}. '+('Matches.' if ok else 'Differs.'),dict(path=path,fact=fact,violated_independent_tests=int(not ok))
