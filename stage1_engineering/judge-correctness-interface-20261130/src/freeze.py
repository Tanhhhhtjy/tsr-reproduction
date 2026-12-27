"""Deterministic CPU-only export. --check compares bytes instead of writing."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from samples import build,digest,FAMILIES
from check_truth import solve
from contract import HERE,ENG,VIS,SELF,CAL
import re, unicodedata, gzip, json, hashlib
from collections import Counter
from fractions import Fraction

E=HERE/'evidence'
def read(p):return json.loads(p.read_text())
def emit(name,obj):
    data=(json.dumps(obj,indent=2,ensure_ascii=False)+'\n').encode()
    if '--check' in sys.argv:assert (E/name).read_bytes()==data,name
    else:(E/name).write_bytes(data)
def norm(s):
    return ' '.join(re.findall(r'\w+|[^\w\s]',unicodedata.normalize('NFKC',s).casefold().replace('−','-')))
def skeleton(s):return re.sub(r'\d+','#',norm(s))
def astkeys(s):
    out=set()
    for a,op,b in re.findall(r'(?<![\d.])(\d+)\s*(\+|-|−|%|mod\b)\s*(\d+)(?![\d.])',s,re.I):
        op={'+':'add','-':'subtract','−':'subtract','%':'remainder','mod':'remainder'}[op.lower()]
        nums=(int(a),int(b));out.add((op,*(sorted(nums) if op=='add' else nums)))
    for a,b in re.findall(r'\bgcd\s*\(\s*(\d+)\s*,\s*(\d+)\s*\)',s,re.I):out.add(('gcd',*sorted([int(a),int(b)])))
    return out
def words(s):return re.findall(r'\w+',s.casefold())
def grams(s):
    w=words(s);return set(tuple(w[i:i+4]) for i in range(len(w)-3))
def main():
    layout=read(CAL/'evidence/training-layouts.json')
    safe={row['row']:row['prompt_hash'] for row in layout};assert len(safe)==5105
    history=[]
    with gzip.open(ENG/'judge-b1-20261123/sources/preference.jsonl.gz','rt') as fh:
        for i,line in enumerate(fh):
            if i in safe:
                s=json.loads(line)['prompt'];assert digest(s)==safe[i];history.append(s)
    visibility=read(VIS/'evidence/samples.json');history += [x['question'] for x in visibility]
    ids=read(SELF/'amended/inputs/ids.json');assert len(ids)==291
    assert not set(ids)&{'hs2-8789','hs2-8974','hs2-8981'}
    public=[]
    for uid in ids:
        x=read(SELF/'amended/inputs'/uid/'0.json');y=read(SELF/'amended/inputs'/uid/'1.json')
        assert y['id']==x['id']==uid and x['question']==y['question'] and x['domain']==y['domain']
        history.append(x['question'])
        public.append(dict(id=uid,source_dirs=[str((SELF/'amended/inputs'/uid/(str(slot)+'.json')).relative_to(ENG.parent)) for slot in (0,1)],
                           q_hash=digest(x['question']),target_hashes=[digest(s['target']) for s in (x,y)]))
    unique=set(history)
    numeric_sets=[set(map(int,re.findall(r'(?<!\d)\d{1,5}(?!\d)',s))) for s in unique]
    inputs,truth,meta=build(numeric_sets);byid={x['id']:x for x in inputs};groups={x['source']:x for x in meta}
    observed=Counter(); keys=set()
    for row in truth:
        inp=byid[row['id']]; q=inp['question']; value=solve(q)
        assert value==row['value'] and inp['candidates'][row['slot']].endswith(' '+value+'.')
        assert len(set(map(len,inp['candidates'])))==1 and len(set(inp['candidates']))==2
        observed[row['source']]+=1
        f=groups[row['source']]['family']
        if f in FAMILIES[:4]:
            nums=list(map(int,re.findall(r'\d+',q))); assert len(nums)==2
            key=(f,*(sorted(nums) if f in ('gcd','add') else nums));assert key not in keys
            keys.add(key)
    assert len(byid)==96 and len(observed)==48 and set(observed.values())=={2}
    for m in meta:
        group=sorted((v for v in truth if v['source']==m['source']),key=lambda x:x['variant'])
        assert {v['slot'] for v in group}=={0,1}
        assert byid[group[0]['id']]['candidates']==byid[group[1]['id']]['candidates']
    for f in FAMILIES:
        sub=[m for m in meta if m['family']==f]
        assert Counter(m['style'] for m in sub)=={'prose':4,'formal':4}
        a=[v for v in truth if v['source'] in {m['source'] for m in sub} and v['variant']==0]
        assert sum(v['slot'] for v in a)==4
    texts={norm(s) for s in unique};templates={skeleton(s) for s in unique}
    hv=set().union(*(astkeys(s) for s in unique))
    nco=sum(any({a,b}<=n for n in numeric_sets) for f,a,b in keys)
    assert nco==0
    # A conservative near-duplicate audit: exact 4-word shingles, Jaccard >=0.75; compare only intersecting sets.
    past=[grams(s) for s in unique];peak=0.
    for x in inputs:
        q=x['question']; assert norm(q) not in texts and skeleton(q) not in templates
        g=grams(q)
        for h in past:
            if not g or min(len(g),len(h))<.75*max(len(g),len(h)):continue
            overlap=len(g&h)
            if overlap:peak=max(peak,overlap/(len(g)+len(h)-overlap))
    assert not (hv & keys) and peak<.75
    assert len({norm(x['question']) for x in inputs})==96
    emit('new-inputs.json',inputs);emit('new-truth.json',truth);emit('new-sources.json',meta)
    repeats={f:min((m['source'] for m in meta if m['family']==f),key=lambda s:digest(s)) for f in FAMILIES}
    emit('repeat-sources.json',repeats);emit('public-bindings.json',public)
    prompts=read(SELF/'evidence/self-prompts.json')
    assert len(prompts)==16 and all(x['sha256']==digest(x['question']) for x in prompts)
    emit('open-questions.json',[{k:x[k] for k in ('id','question','sha256')} for x in prompts])
    emit('source-audit.json',dict(independent_truth_questions=96,opposite_gold_sources=48,equal_char_pair_questions=96,
         per_family=dict(Counter(m['family'] for m in meta)),seed=20261201,training_rows=len(safe),visibility=len(visibility),
         public_anchor=len(public),unique_comparison_prompts=len(unique),normalized_collisions=0,number_masked_template_collisions=0,
         parsed_arithmetic_AST_collisions=0,shared_untyped_operand_sets_count=nco,maximum_comparable_fourgram_jaccard=peak,
         near_duplicate_threshold=.75,provenance='Project-local screen. Unrelated prose can mention the same numbers; semantic and pretraining non-exposure are unidentifiable.'))
if __name__=='__main__':main()
