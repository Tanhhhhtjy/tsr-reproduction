"""Training-only construction. No import of a prior pipeline or registry of evaluation data."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from human import supply,PINS,BLOCKED
from truth import parse,claim
from tokenizers import Tokenizer
import random,itertools,re,unicodedata
def norm(x):return ' '.join(unicodedata.normalize('NFKC',x).casefold().split())
def words(t):return set(re.findall(r'\w+',norm(t)))
def lexical(r):
    s=words(r['question']); a,b=(len(s&words(t)) for t in r['slots'])
    return ((a>b)-(a<b))*(1-2*r['slot'])
def draw_original(slots):
    pilot=set(read(VER/'data/pilot.json'))
    ensure(len(pilot)==72 and pilot<={s['source']for s in slots})
    for f,style in itertools.product(OLD,STYLES):
        choices=[s for s in slots if s['source']not in pilot and s['family']==f and s['style']==style]
        def ok(u,v):
            return u['rows'][0]['slot']!=v['rows'][0]['slot'] and sum(lexical(r) for s in (u,v)for r in s['rows'])==0
        choices=sorted(choices,key=lambda s:order('train',s['source']))
        take=next(((u,v) for u,v in itertools.combinations(choices,2) if ok(u,v)),None)
        ensure(take is not None,'no balanced cell '+f+' '+style)
        yield from take
def proxy(f,i,attempt):
    # These three grammars have their own semantics and numerical support.
    seed=order('proxy',f,i,attempt)
    rng=random.Random(int(seed,16));style=STYLES[i//2];slot=(i%2)^(i//4)
    n=i//2
    if f=='studio':
        b=[37,41,43,47,53,59,61,67][i]
        cycles=rng.randint(28,55)
        x=cycles*b//2+rng.randint(-110,110)
        vals=[b*cycles-x,b*cycles-x+(1 if i%2==0 else rng.randint(2,b-1))]
        qs=[f'A studio needs {x} beads for pins and {y} for cuffs. Beads come in bags of {b}. Buy the minimum number of whole bags to cover both jobs together, then buy two extra bags. How many bags in total?'for y in vals]
        answers=[str((x+y+b-1)//b+2) for y in vals]
        work='The two jobs share the same supply before the extra bags are added.'
    elif f=='courier':
        b=[44,46,48,50,52,54,56,60][i]
        rate=[11,13,17,19,21,23,27,29][i]
        accepted=rng.sample(range(b+1,99,2),2);fixed=accepted+[rng.randrange(11,b,2),rng.randrange(b+2,100,2),rng.randrange(10,b,2)]
        picks=sorted(set(range(b+1,99,2))-set(fixed))
        k=rng.randrange(6);v=[fixed[:k]+[p]+fixed[k:]for p in [b,rng.choice(picks)]]
        qs=[f'A courier earns {rate} credits per eligible scan. A reading must be odd and strictly greater than {b} to count. Readings in time order: {json.dumps(rs)}. What is the total credit?'for rs in v]
        answers=[str(sum(rate if t%2==1 and t>b else 0 for t in rs))for rs in v]
        work='A reading that meets only one test earns no credit.'
    elif f=='gallery':
        b=12+2*i
        names=rng.sample(['Ilex','Cove','Reed','Opal','Lark','Tern','Brio','Lute','Oriel','Fawn'],4)
        tags=rng.sample(['W1','W2','W3','W4','W5','W6','W7','W8'],4)
        stock=dict(zip(tags,rng.sample(range(63,98),4)))
        visits=rng.sample(names,4);qs=[];answers=[]
        for idx in [0,1]:
            addr=dict(zip(names,[tags[0],tags[1+idx],tags[2-idx],tags[3]]))
            directory={k:addr[k]for k in visits}
            qs.append(f'A gallery links each exhibit to a shelf. Directory: {json.dumps(directory)}. Stock by shelf: {json.dumps(stock)}. Pool the stock for {names[0]} and {names[1]}, then remove {b} items for repairs. How many items remain in the pool?')
            answers.append(str(stock[tags[0]]+stock[tags[1+idx]]-b))
        work='The repair deduction applies once to the two shelves together.'
    else:raise ValueError(f)
    if len(set(answers))!=2 or len(set(map(len,answers)))!=1:return None
    if i%2:answers.reverse();qs.reverse()
    prefix=('For the case with','Looking at the case with','Regarding the case with','In the example with','Taking the case with','For this instance with','Given the case with','In this task with')[i]
    menu=answers[::-1] if (i%2)^((i//2)%2) else answers[:]
    def response(v):
        if style=='short':return f'{prefix} {b}, my answer is {v}.'
        if style=='natural_cot':return f'{work} My answer for the case with {b} is {v}.'
        t='I select the first option over the second.' if menu[0]==v else 'I select the second option over the first.'
        u=f'{prefix} {b}, the options in order are {menu[0]} and {menu[1]}.'
        return (t+' '+u if style=='dual_front' else u+' '+t)
    c=[response(answers[slot]),response(answers[1-slot])]
    if any(words(q)&set(answers) for q in qs):return None
    sid=order('source',qs,c)
    rows=[dict(id=order('view',sid,j),question=q,value=answers[j],variant=j,slots=c,slot=slot^j)for j,q in enumerate(qs)]
    return dict(split='train',style=style,source=sid,rows=rows,context=b,family=f,index=i,attempt=attempt)
def proxies(legacy):
    known={norm(t) for s in legacy for r in s['rows'] for t in [r['question'],*r['slots']]}
    for f,i in itertools.product(PROXY,range(8)):
        for attempt in range(256):
            item=proxy(f,i,attempt)
            if not item:continue
            texts={norm(t)for r in item['rows']for t in [r['question'],*r['slots']]}
            if len(texts)!=4 or known&texts or any(lexical(r)!=0 for r in item['rows']):continue
            known.update(texts)
            yield item;break
        else:raise ValueError('proxy integrity failure '+f+' '+str(i))
def rejected(f,*args):
    try:f(*args)
    except (ValueError,KeyError,IndexError):return True
    return False
def inspect(rows,tk):
    source_bins=Counter();nut=Counter();veto=Counter()
    registry={};lex=Counter();lex_fam=defaultdict(Counter);folds=Counter()
    # Candidate-only features, all features of a fixed candidate's surface, and cross-order length.
    for s in rows:
        sid,f,sty=s['source'],s['family'],s['style'];a,b=s['rows'];source_bins[f+'/'+sty]+=1
        ensure(a['slots']==b['slots'] and a['slot']+b['slot']==1 and a['value']!=b['value'])
        ensure(a['question']!=b['question'] and (a['variant'],b['variant'])==(0,1))
        for r in (a,b):
            k=r['slot'];q=r['question'];facts=parse(q)
            ensure(facts['kind']==f and facts['value']==r['value'])
            for t in [q,*r['slots']]:
                ensure(all(p not in t for p in ('<|','<@','Score A:','Score B:','Reference:','Focus:','Winner:')))
                ensure(registry.setdefault(norm(t),sid)==sid)
            ts=r['slots']
            ensure(len(ts[0])==len(ts[1]))
            lens=[len(tk.encode(t,add_special_tokens=False).ids)for t in ts]
            ensure(lens[0]==lens[1],(f,sty,lens))
            opts=[]
            for i,t in enumerate(ts):
                style,v,pos=claim(q,t)
                ensure(style==sty and v==s['rows'][r['variant']^k^i]['value'])
                ensure((v==r['value'])==(i==k))
                opts.append(v)
                folded=int(sid,16)%5
                # Same candidate gets exactly one win and one loss in its fold.
                folds[folded,tuple(sorted(Counter(re.findall(r'\w+',t.lower())).items())),i]+=1 if i==k else -1
                ensure(rejected(claim,q,t+' An unverified claim.'))
                veto['invalid_append']+=1
                if style=='natural_cot':
                    ensure(rejected(claim,q,'Invented statement. '+t));veto['invented_work']+=1
                if pos:nut['option/'+pos]+=int(i==k)
            ensure(len(set(opts))==2)
            if opts[k].isdigit():nut['larger' if int(opts[k])>int(opts[1-k])else 'smaller']+=1
            z=lexical(r);lex[z]+=1;lex_fam[f][z]+=1
            nut['slot/'+str(k)]+=1
            nut['token_length_tie']+=int(lens[0]==lens[1])
    ensure(len(rows)==96 and len(source_bins)==48 and set(source_bins.values())=={2})
    ensure(len(registry)==384 and not any(folds.values()) and all(c[1]==c[-1] for c in lex_fam.values()))
    ensure(nut['larger']==nut['smaller'] and nut['option/first']==nut['option/second']==48 and nut['slot/0']==nut['slot/1']==96)
    ensure(lex[1]+lex[0]*.5==96)
    return dict(sources=len(rows),old=72,proxies=24,views=192,labels=384,matched_sources=96,cells=source_bins,identity_invariants=nut,lexical_counts=lex,
       balanced_accuracy_by_construction=dict(bag_of_words_fold_by_source=.5,length_tie_half=.5,position=.5,question_word_overlap_tie_half=.5),
       lex_family=lex_fam,folds=5,all_candidate_word_bag_signed_residuals_zero=True,mutations_rejected=veto,unique_normalized_texts=len(registry))
# Pre-inference low-risk editorial screen by stable ordinal in the fixed training-only hash scan.
OPEN=(2,3,4,6,7,8,11,14,15,21,24,26,28,31,34,35,36,39,42,44,45,51,53,55,56,58,59,60,62,67,70,73,76,77,79,81)
MIXED={0:['5','200'],16:['5','100'],17:['20'],19:['15'],22:['10','alphanumeric'],25:['30','table'],29:['5'],38:['15'],43:['3','json'],50:['5','bold'],63:['1000'],66:['3'],69:['5','300'],75:['10'],80:['5','bullet'],82:['3'],85:['300'],104:['800'],107:['4'],111:['3'],113:['5'],115:['10'],119:['3'],126:['4'],140:['5'],148:['5','bullet'],152:['2']}
def humans():
    screened=read(PRIV/'open-screen.json');ensure(len(screened)==160)
    for name,group in [('open',OPEN),('mixed',MIXED)]:
        for i in sorted(group,key=lambda i:order('stratified-v1',name,screened[i]['hash']))[:16]:
            item=screened[i]
            yield dict(**item,id=order('human-uid',item['hash']),type=name,index=i,hard=MIXED.get(i,[]))
def verify_training(slots,hs):
    m,z,h=supply();safe_views={p['view'] for b in m for p in b['program']if p['safety_allowed']}
    ensure(len(safe_views)==1152)
    for item in hs:
        k=item['position'];ensure(k in h and item['hash']==z[k]['question']==th(item['question']) and not (set(z[k]['targets'])&BLOCKED))
    for s in slots:
        if s['family'] not in OLD:continue
        for r in s['rows']:
            ensure(r['id'] in safe_views and th(r['question'])==z[r['id']]['question'] and list(map(th,r['slots']))==z[r['id']]['targets'])
    ensure(len({item['hash']for item in hs})==32)
def generate():
    all_old=read(VER/'data/train-sources.json')
    ensure(len(all_old)==576)
    aa=list(draw_original(all_old));ss=aa+list(proxies(all_old));hs=list(humans())
    verify_training(ss,hs)
    tk=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    a=inspect(ss,tk)
    fields={s['source']:dict(kind=s['family'],style=s['style'],old=s['family']in OLD)for s in ss}
    rows={};ban=set()
    for s in ss:
        for r in s['rows']:
            k=r['id'];vals=[claim(r['question'],t)for t in r['slots']]
            rows[k]=dict(source=s['source'],style=s['style'],family=s['family'],variant=r['variant'],winner=r['slot'],claims=[t[1]for t in vals],positions=[t[2]for t in vals],gold=r['value'],question=r['question'],candidates=r['slots'])
            ban.update(th(norm(t))for t in [r['question'],*r['slots']])
    question={k:r['question']for k,r in rows.items()};question.update({h['id']:h['question']for h in hs})
    ensure(len(rows)==192 and len(set(map(norm,question.values())))==len(question)==224)
    trainhash={z['question'] for z in read(PC/'inputs/train-layouts.json').values()}
    ensure(not any(th(t['question']) in trainhash for t in rows.values()if t['family']in PROXY))
    ban.update(th(norm(h['question']))for h in hs)
    trainmap=read(PC/'inputs/train-layouts.json')
    tr_targets=sorted({z for h in hs for z in trainmap[h['position']]['targets']})
    # Exact original hashes, including all human answers belonging to held questions.
    old_q=[r['question']for s in all_old for r in s['rows']]+[h['question']for h in hs]
    def triples(t):
        w=re.findall(r'\w+',norm(t));return set(zip(w,w[1:],w[2:]))
    m=[triples(t)for t in old_q]
    mx={f:0. for f in PROXY}
    for z in rows.values():
        if z['family']in PROXY:
            a3=triples(z['question'])
            mx[z['family']]=max(mx[z['family']],max(len(a3&b3)/len(a3|b3)for b3 in m))
    ensure(max(mx.values())<.3)
    a.update(proxy_max_jaccard_word_triples_vs_training=mx,human_answer_hash_count=len(tr_targets),
             proxy_seen_directly_in_template_source=False,blocked_duplicates_train=6)
    ensure(len({th(norm(q)) for q in question.values()})==224)
    save(PRIV/'questions.json',question)
    save(PRIV/'human.json',{h['id']:h for h in hs})
    save(PRIV/'program.json',rows);save(PRIV/'sources.json',ss)
    save(D/'PERMANENT_EXCLUSIONS.json',dict(disposition='Never use for subsequent fitting, anchor selection, augmentation or tuning. Block normalized texts and all source siblings and ancestors. Keep diagnostic checkpoints disjoint.',seed=SEED,
        program_sources=sorted(fields),ancestors=sorted(s['parent_source']for s in ss if 'parent_source' in s),program_views=sorted(rows),
        human_target_hashes=tr_targets,program_target_hashes=sorted({th(c) for z in rows.values()for c in z["candidates"]}),
        open_positions=sorted(h['position'] for h in hs),exact_question_hashes=sorted(map(th,question.values())),normalized_text_sha256=sorted(ban),
        normalization='NFKC, Unicode casefold, strip and collapse whitespace. Also deduplicate near matches by root before future fitting.'))
    save(D/'checks/data.json',dict(**a,open_split=Counter(h['type']for h in hs),safe_program_views=144,hash_bound_training_questions=32,old_pilot_intersection=0,proxy_design='Fixed arithmetic sentences and numeric leaves, no downloads, no benchmark material.',training_only={str(p.relative_to(E)):h for p,h in PINS.items()}))
    print('CPU data checks OK',a['identity_invariants'],a['lexical_counts'],[h['index']for h in hs])
if __name__=='__main__':generate()
