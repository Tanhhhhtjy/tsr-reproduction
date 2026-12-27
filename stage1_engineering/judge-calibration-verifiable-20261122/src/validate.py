from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from core import *
from fractions import Fraction

def clean(a):
    return re.sub(r'\s+',' ',a).strip()
def sane(s):
    t=words(s)
    if len(t)<12 or len(set(t))<9 or max(Counter(t).values())>len(t)*.35:return False
    if not re.search(r'[.!?](?:\s|$)',s) or not re.search(r'\b(?:is|are|can|will|was|were|has|have|uses?|helps?|allows?|provides?|represents?|explains?|do|does|by|because|when|which|you|your|they|their|this|it|the)\b',s,re.I):return False
    return not re.search(r'\b(?:as an AI language model|cannot (?:answer|provide any)|insert (?:answer|explanation) here|lorem ipsum)\b',s,re.I)
def no_dups(kv):
    if len(kv)!=len(dict(kv)):raise ValueError('duplicate JSON keys')
    return dict(kv)
def objects(text):
    d=json.JSONDecoder(object_pairs_hook=no_dups);found=[];end=0
    for m in re.finditer('{',text):
        if m.start()<end:continue
        try:obj,k=d.raw_decode(text,m.start())
        except ValueError:continue
        if isinstance(obj,dict):
            end=k;found.append((m.start(),k,obj))
    return found
def sentences(s):return re.split(r'(?<=[.!?])\s+|\n+',s)
def maskmath(s):
    # Mask the asserted answer everywhere via numeric literals, including the reasoning body.
    s=re.sub(r'(?im)^\s*\**(?:final answer\**\s*:|####).*$', ' ',s)
    for x in boxed(s):s=s.replace('\\boxed{'+x+'}',' ')
    return re.sub(r'\d+(?:[.,/]\d+)*',' NUM ',s)
def assess(row,rec):
    y=rec['text'];f=row['family'];mode=rec['mode']
    if rec['finish_reason']!='stop' or not y.strip():return 'unknown','incomplete',None
    if f in ('A','MATH'):
        v=final_value(y,f)
        if v is None:return 'unknown','ambiguous_or_unparsed_final',None
        if not re.search(r'[a-zA-Z]{2,}.*[a-zA-Z]{2,}',maskmath(y),re.S):return 'unknown','no_explanation',None
        order=re.search(r'(greatest to (?:the )?least|least to (?:the )?greatest|ascending order|descending order)',row.get('orig',''),re.I)
        if order:
            line=y.strip().splitlines()[-1]
            last=boxed(line)
            lit=last[0] if len(last)==1 else re.sub(r'^.*?(?:final answer\**\s*:|####)\s*','',line,flags=re.I)
            try:
                ordered=[rational(part.strip().strip('$').rstrip('.')) for part in lit.split(',')]
            except (ValueError,ZeroDivisionError):return 'unknown','unproved_requested_order',None
            rev=bool(re.search(r'greatest to|descending',order[1],re.I))
            if ordered!=sorted(ordered,reverse=rev):return 'unknown','wrong_requested_order',None
        gold=set(row['gold']);v=set(v)
        if v==gold:return '+','exact_gold',maskmath(y)
        if f=='A' or (v<gold and len(gold-v)==1):return '-','explicitly_unequal' if f=='A' else 'one_omitted_no_extras',maskmath(y)
        return 'unknown','other_set_error',None
    if f=='B':
        ob=objects(y);rest=y
        for lo,hi,o in reversed(ob):rest=rest[:lo]+rest[hi:]
        prose=rest.replace('```json','').replace('```','')
        if len(ob)==1 and isinstance(ob[0][2].get('answer'),str):prose+=' '+ob[0][2]['answer']
        if not sane(prose) or not re.search(row['anchor'],prose,re.I):
            return 'unknown','incomplete_off_topic_or_degenerate_body',None
        if mode=='original':
            if not re.search(row['guard'],y,re.I) and all(row['key'] not in o for _,_,o in ob):
                return '-','missing_required_field_and_substantive_facet',prose
            return 'unknown','unconstrained_response_may_cover_facet',None
        if len(ob)!=1:return 'unknown','missing_or_ambiguous_object',None
        val=ob[0][2].get(row['key'])
        if not isinstance(val,str) or len(set(words(val)))<5:return 'unknown','missing_empty_or_keyword_value',None
        if re.search(r'\b(?:never|incorrect|false|not|doesn.t|isn.t|unknown)\b',val,re.I):return 'unknown','unproved_field_value',None
        ok=any(all(re.search(p,s,re.I) for p in row['parts']) for s in sentences(val))
        return ('+','substantive_required_field',prose) if ok else ('unknown','unproved_field_value',None)
    if not sane(y) or not re.search(row['anchor'],y,re.I):return 'unknown','incomplete_off_topic_or_degenerate_body',None
    if mode=='original':
        return ('-','required_entity_absent',y) if not re.search(row['guard'],y,re.I) else ('unknown','entity_present',None)
    for s in sentences(y):
        if re.search(r'\b(?:never|incorrect|false|not|doesn.t|isn.t|unknown)\b',s,re.I):continue
        if len(set(words(s)))>=6 and all(re.search(p,s,re.I) for p in row['parts']):
            return '+','entity_in_substantive_relation',re.sub(row['guard'],' ',y,flags=re.I)
    return 'unknown','entity_or_relation_unproved',None

def choices(row,records):
    assessed=[];by={'+':[],'-':[]}
    for r in records:
        label,reason,body=assess(row,r)
        assessed.append(dict(k=r['k'],label=label,reason=reason,finish=r['finish_reason'],tokens=r['n_tokens']))
        if label in by:by[label].append((r,body))
    candidates=[]
    for p,bp in by['+']:
        for n,bn in by['-']:
            a=len(p['text']);b=len(n['text'])
            if norm(p['text'])==norm(n['text']):continue
            x=shingles(bp,2);y=shingles(bn,2)
            similarity=Fraction(len(x&y),len(x|y))
            candidates.append(dict(id=row['id'],pos=p['k'],neg=n['k'],positive_length=a,negative_length=b,nonshort=b>=a,close=5*abs(a-b)<=min(a,b),similarity=str(similarity),tie=sha(row['id']+'\0'+p['text']+'\0'+n['text'])))
    return assessed,candidates
def best_key(pair):return (-int(pair['close']),-Fraction(pair['similarity']),pair['tie'])
def balanced(groups):
    # Maximise coverage, then close pairs, then masked-body similarity, then deterministic tie.
    states={(0,0):(0,Fraction(0),(),[])}
    for pairs in groups:
        options=[min(cs,key=best_key) for s in [False,True] if (cs:=[x for x in pairs if x['nonshort']==s])]
        nxt=states.copy()
        for (k,n),(b,sim,ts,items) in states.items():
            for p in options:
                key=k+1,n+int(p['nonshort']);v=(b-int(p['close']),sim-Fraction(p['similarity']),ts+(p['tie'],),items+[p])
                if key not in nxt or v[:3]<nxt[key][:3]:nxt[key]=v
        states=nxt
    keys=[k for k in states if 100*k[1]>=55*k[0]]
    return states[min(keys,key=lambda k:(-k[0],*states[k][:3]))][3]
