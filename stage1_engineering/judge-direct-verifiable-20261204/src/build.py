"""Result-blind finite supply, historical exclusion and opaque D scoring packages."""
import re,sys,json,hashlib,math
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from study import *
from panel import *
from second import judge
sys.path.insert(0,str(ORACLE/'src'))
import fence as old
def texts(mode,r):
    if mode=='registry':return [r[0]]
    if mode in ('blind','question'):return [r['question'],*old.strings(r.get('candidates',[]))]
    if mode=='context':return [m['content'] for m in r['context'] if m['role']=='user']
    if mode=='verifier':return [r[k] for k in ('prompt','counterfactual_prompt') if r.get(k)]+list(old.strings(r.get('answers',[])))
    if mode in ('q','prompt','problem','text'):return list(old.strings(r[mode]))
    if mode=='oasst':return [r['text']] if r.get('role')=='prompter' else []
    if mode=='causal':return [s[k] for s in r['rows'] for k in ('full','q1','q2')]
    if mode=='cases':return [o['rendered_prompt'] for case in r['cases'] for o in case['orders'].values()]
    if mode=='arithmetic_panel':return [f"{x['c']} {x['d']} {x['primary_b']} {x['target_b']}" for x in r['panel']]
    if mode=='oldplan':return [rr[k] for rr in r['rows'] for k in ('orig','aug','judged_prompt') if isinstance(rr.get(k),str)]
    if mode in ('supplement','teaching'):return list(old.strings(r))
    if mode in ('train_hashes','pool_hashes','pub_hashes'):
        keys={'train_hashes':['prompt_hash','target_hash'],'pool_hashes':['question_sha256','target_text_sha256'],'pub_hashes':['q_hash','target_hashes']}[mode]
        return [x for k in keys for x in old.strings(r[k])]
    if mode=='pool_generation':return [x['text'] for x in r['slots']]
    if mode=='candidate_bank':return list(old.strings(r.get('slots',r.get('candidates',[]))))
    if mode=='objective':return [r['question'],*old.strings(r.get('candidates') or [])]
    if mode=='hs2':return [v for k,v in r.items() if k in ('prompt','response','response_1','response_2') and isinstance(v,str)]
    raise KeyError(mode)
def history():
    inputs=list(old.FENCE_FILES)+[(str((ORACLE/'packet/questions.json').relative_to(ENG)),'question'),
            (str((ORACLE/'packet/candidates.json').relative_to(ENG)),'candidate_bank'),
            ('judge-reference-interface-20261202/evidence/candidate-store.json','candidate_bank'),
            ('judge-reference-training-20261202/v3/private/objective.json','objective'),
            ('judge-b1-20261123/sources/preference.jsonl.gz','hs2')]
    pool=ENG/'judge-qwen-self-20261130/amended'
    unique={}
    for r in read(CAL/'evidence/replay-index.json'):
        p=pool/r['receipt']
        if p not in unique:
            assert filehash(p)==r['raw_receipt_sha256']
            unique[p]=read(p)['slots']
        slot=unique[p][r['slot']]
        assert slot['slot']==r['slot'] and hashlib.sha256(slot['text'].encode()).hexdigest()==r['target_text_sha256']
    assert len(unique)==16
    inputs.extend((str(p.relative_to(ENG)),'pool_generation') for p in sorted(unique))
    inputs.append(('judge-qwen-self-20261130/evidence/self-prompts.json','question'))
    for relpath,mode in inputs:
        path=ENG/relpath
        yield path,((r,texts(mode,r)) for r in old.rows(path,mode))
def selections():
    return [(split,f,i) for split,fs,count in [('train',TRAIN,64),('held',HELD,32)] for f in fs for i in range(count)]
def operand_keys(s):
    return {tuple(r['operands']) for r in s['rows']}
def norm(s):return ' '.join(old.words(s))
def hist_numbers(offered):
    inverse=defaultdict(set)
    for a,b in offered:inverse[a].add(b)
    deny=set();counts={};pins={};seenlabels=Counter()
    numpat=re.compile(r'(?<!\w)[0-9]{1,5}(?!\w)')
    prior=read(ORACLE/'checks/fence.json')
    for p,rows in history():
        count=n=0;h=filehash(p);pins[rel(p)]=h
        if rel(p) in prior['files']:assert h==prior['files'][rel(p)]
        for row,strings in rows:
            count+=1
            if p==ENG/old.BANK:seenlabels.update(row[1])
            for s in set(strings):
                if not isinstance(s,str):continue
                n+=1;nums=list(map(int,numpat.findall(s)))
                if len(nums)<2:continue
                values=set(nums)
                for a in values&inverse.keys():
                    for b in inverse[a]&values:
                        if a!=b or nums.count(a)>1:deny.add((a,b))
        counts[rel(p)]=[count,n]
    assert seenlabels==prior['labels'] and counts[rel(ENG/old.BANK)][0]==66906
    return deny,dict(input_sha256=pins,rows_and_fields=counts,protection_sources=seenlabels)
def verify_texts(panel):
    # Prefix filtering is lossless for Jaccard >= .75; check exact intersection afterwards.
    seq={s for item in panel for r in item['rows'] for s in [r['question'],*r['slots']]}
    full={norm(s) for s in seq};hashes={hashlib.sha256(s.encode()).hexdigest() for s in seq}
    grams=[old.shingles(s.split()) for s in sorted(full)]
    freq=Counter(k for g in grams for k in g);inv=defaultdict(set)
    for i,g in enumerate(grams):
        for k in sorted(g,key=lambda k:(freq[k],k))[:len(g)-math.ceil(.75*len(g))+1]:inv[k].add(i)
    def check(s):
        assert s not in hashes,'archived digest overlap'
        if s in hashes or re.fullmatch('[0-9a-f]{64}',s):return
        w=old.words(s);assert ' '.join(w) not in full,'normalized historical match'
        # A four-gram set cannot have more members than tokens minus three.
        if len(w)-3<.75*min_size:return
        gr=old.shingles(w)
        for i in set().union(*(inv[k] for k in gr if k in inv)):
            g=grams[i]
            if 4*min(len(gr),len(g))>=3*max(len(gr),len(g)):
                assert 4*len(gr&g)<3*len(gr|g),'near historical text'
    min_size=min(map(len,grams))
    for p,rows in history():
        for r,ss in rows:
            for s in set(ss):
                if isinstance(s,str):check(s)
    # Cross-partition near check on questions. Candidate style scaffolds intentionally recur;
    # test literal/normalized candidate uniqueness by source, plus cross-split Jaccard.
    train=[{*old.shingles(old.words(s))} for item in panel if item['split']=='train' for r in item['rows'] for s in (r['question'],*r['slots'])]
    held=[old.shingles(old.words(s)) for item in panel if item['split']=='held' for r in item['rows'] for s in (r['question'],*r['slots'])]
    for g in held:
        assert all(4*len(g&s)<3*len(g|s) for s in train if 4*min(len(s),len(g))>=3*max(len(s),len(g))), 'cross-split near match'
def main():
    cells=selections();offered=set()
    for split,f,i in cells:
        for t in range(96):
            s=produce(split,f,i,t)
            if s:offered.update(operand_keys(s))
    deny,receipt=hist_numbers(offered)
    occupied=set();b_used=set();sources=[];seen=set();directions=[];pairkeys={}
    for split,f,i in cells:
        for attempt in range(96):
            s=produce(split,f,i,attempt)
            if not s or s['context'] in b_used or operand_keys(s)&(deny|occupied):continue
            rows=s['rows'];keys={norm(x) for r in rows for x in [r['question'],*r['slots']]}
            if len(keys)!=4 or keys&seen:continue
            for r in rows:
                judged=[judge(r['question'],v) for v in r['slots']]
                assert [a for a,v,t in judged]==[j==r['slot'] for j in (0,1)] and all(t==s['style'] for a,v,t in judged),(f,i)
                assert judged[r['slot']][1]==r['value'] and len(r['slots'][0])==len(r['slots'][1])
            occupied.update(operand_keys(s));seen.update(keys);b_used.add(s['context']);sources.append(s)
            break
        else:raise RuntimeError(f'INCOMPLETE supply {split}/{f}/{i}')
    verify_texts(sources)
    receipt.update(denied_pairs=len(deny),offered_pairs=len(offered),used_operand_sets=len(occupied),
                   max_attempt=max(s['attempt'] for s in sources),cross_split_near=0,historical_overlap=0,
                   exact_text_exceptions='Only two mirrored views intentionally reuse both candidates within their source.',
                   target_scope='historical content/hashes where available; protected HH/TSR question registry only, no verdicts/protected candidate text opened')
    save(HOME/'checks/fence.json',receipt)
    for split in ('train','held'):
        part=[s for s in sources if s['split']==split]
        save(HOME/'private'/(split+'-truth.json'),part)
        blind=[];mapping=[]
        for s in part:
            for r in s['rows']:
                ids=[]
                for j,text in enumerate(r['slots']):
                    key=ident('single layout',r['id'],j)
                    blind.append(dict(key=key,question=r['question'],target=text))
                    ids.append(key)
                mapping.append(dict(source=s['source'],id=r['id'],variant=r['variant'],style=s['style'],family=s['family'],
                                    domain=s['domain'],label_type='numeric' if r['value'].isdigit() else 'discrete',
                                    keys=ids,winner_slot=r['slot']))
        save(HOME/'packet'/(split+'-D.json'),sorted(blind,key=lambda r:r['key']))
        save(HOME/'private'/(split+'-pairs.json'),sorted(mapping,key=lambda r:r['id']))
    print('CPU double verification / fence passed',len(sources),len(deny))
if __name__=='__main__':main()
