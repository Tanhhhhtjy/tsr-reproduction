"""Check what each written explanation actually says against its two visible sources."""
import json,re
from collections import Counter
from fractions import Fraction
from spec import OUT,write,canonical,filehash
from independent import number,judge
def verify_math(q,text,c):
    quoted,math,verdict=c.split('. ',2)
    assert list(map(Fraction,re.findall(r'-?\d+(?:\.\d+)?',quoted)))==list(map(Fraction,re.findall(r'-?\d+(?:\.\d+)?',text)))
    first,second=[s.split('=') for s in math.split('; ')]
    given_first,given_f=[s.split(': ',1)[1] for s in q.splitlines()[-2:]]
    assert first[0]==given_first and number(first[0])==Fraction(first[1])
    assert second[0]==re.sub(r'\bm\b',lambda _:first[1],given_f)
    assert number(second[0])==Fraction(second[1])
def verify_json(q,text,c):
    path,clause=re.fullmatch(r'At (\$[^,]+), (.+)\. (?:Matches|Differs)\.',c).groups()
    v=json.loads(text);schema=json.loads(q.splitlines()[-1])
    for key,index in re.findall(r'\.(\w+)|\[(\d+)\]',path):
        if key:schema=schema['properties'][key];v=v[key]
        else:schema=schema['items'];v=v[int(index)]
    if 'required' in schema:wanted='keys '+','.join(sorted(v))+'; required '+schema['required'][0]
    elif 'enum' in schema:wanted=f'value {canonical(v)}; allowed {schema["enum"][0]}'
    elif 'minimum' in schema:wanted=f'integer {v}; interval [{schema["minimum"]},{schema["maximum"]}]'
    elif 'multipleOf' in schema:
        d=schema['multipleOf'];wanted=f'{v} modulo {d} gives {v%d}; need 0'
    elif 'pattern' in schema:wanted=f'value {v}; required prefix {schema["pattern"][1:]}'
    elif 'const' in schema:wanted=f'boolean {canonical(v)}; requested {canonical(schema["const"])}'
    elif 'minItems' in schema or 'minLength' in schema:
        unit='Items' if isinstance(v,list) else 'Length';wanted=f'count {len(v)}; required [{schema["min"+unit]},{schema["max"+unit]}]'
    else:
        typ={bool:'boolean',int:'integer',str:'string'}[type(v)];wanted=f'{canonical(v)} parses as {typ}; required {schema["type"]}'
    assert clause==wanted
def verify_text(r,text,c):
    q=r['prompt'];p=r['rule'];k=p['kind'];clause=c.rsplit('. ',1)[0];w=re.findall('[a-z]+',text.lower());lines=text.splitlines()
    if k=='fact':
        o,v=re.fullmatch(r'Claim (\w+); the reference gives (\w+)',clause).groups()
        claim=text.rstrip('.').split('. ')[-1].lower()
        assert o in claim.split() and (o==v)==judge(q,text,'text')
        if v in ('prohibited','permitted'):assert ('allows' if v=='permitted' else 'forbids') in p['reference']
        else:assert re.search(r'\b'+v+r'\b',p['reference'],re.I)
    elif k=='multi':
        fieldstr,found=re.fullmatch(r'Requested ([\w/]+); found (.+)',clause).groups()
        assert fieldstr.split('/')==re.findall(r'What is the (\w+)\?',q)
        assert dict(bit.split('=') for bit in found.split(', '))==dict(re.findall(r'The (\w+) is (\w+)\.',text))
    elif k=='case':
        a,b,mode=re.fullmatch(r'Count (\d+) uppercase, (\d+) lowercase; requested (\w+)',clause).groups()
        assert int(a)==sum(x.isupper() for x in text) and int(b)==sum(x.islower() for x in text) and mode in q
    elif k in ('include','exclude','repeat'):
        word,n,count=re.fullmatch(r'Whole word (\w+) occurs (\d+) times; need (.+)',clause).groups()
        assert word in q and int(n)==w.count(word)
        assert count==('at least 1' if k=='include' else '0' if k=='exclude' else str(p['arg'][1]))
    elif k in ('lines','paragraphs','bullets'):
        n,label,v=re.fullmatch(r'Count (\d+) (\w+); the requested count is (\d+)',clause).groups()
        assert int(n)==(len(text.split('\n\n')) if k=='paragraphs' else len(lines)) and label==k and re.search(r'\bas '+v+r'\b',q)
    elif k=='wordrange':
        n,l,h=re.fullmatch(r'Whitespace split yields (\d+) words; requested (\d+) through (\d+)',clause).groups()
        assert int(n)==len(text.split()) and f'between {l} and {h}' in q
    elif k in ('start','end'):
        position,seen,wanted=re.fullmatch(r'The (\w+) word is (\w+); requested (\w+)',clause).groups()
        assert k==position and seen==w[0 if k=='start' else -1] and f'use {wanted} as' in q
    elif k=='ban_sentence_count':
        a,b,n,word=re.fullmatch(r'Count (\d+) sentences \(need (\d+)\) and (\d+) occurrences of banned (\w+)',clause).groups()
        assert int(a)==len(re.findall(r'[.!?](?:\s|$)',text)) and b=='2' and int(n)==w.count(word) and f'omit the whole word {word}' in q
    else:
        ls,cap,word,n=re.fullmatch(r'Line counts (\[[^\]]+\]) meet cap (\d+); requested (\w+) occurs (\d+) times',clause).groups()
        assert json.loads(ls)==[len(s.split()) for s in lines] and cap=='6' and f'mention {word} ' in q and int(n)==w.count(word)
def main():
    counts=Counter()
    for s in ('train','holdout'):
        with (OUT/'raw'/f'{s}.jsonl').open() as f:
            for r in map(json.loads,f):
                for t,c in zip(r['answers'],r['checks']):
                    if r['family']=='arithmetic':verify_math(r['prompt'],t,c)
                    elif r['family']=='json':verify_json(r['prompt'],t,c)
                    else:verify_text(r,t,c)
                    counts[s+'/'+r['family']]+=1
    assert sum(counts.values())==13200
    write('checks/written-traces.json',dict(passed=True,unique_explanations_read_in_place=counts,mirrors_checked_separately='checks/data.json',code_sha256=filehash(__file__)))
if __name__=='__main__':main()
