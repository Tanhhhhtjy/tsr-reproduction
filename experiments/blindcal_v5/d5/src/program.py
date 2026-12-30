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
def proxy(f,i,attempt,fit_seed=None):
    # These three grammars have their own semantics and numerical support.
    seed=order('proxy',f,i,attempt)
    if fit_seed is not None:
        assert f=='quorum4'
        seed=idh([fit_seed,'proxy',f,i,attempt])
    rng=random.Random(int(seed,16));style=STYLES[i%4]; slot=(i//4+i%4)%2
    n=i//2
    if f in OLD and f!='unless_mutex':
        qs=[];answers=[]
        b=rng.randint(211,929) if i%2 else rng.randint(1030,2400)
        a,z=rng.sample(['Luma','Auri','Nori','Kira','Vela','Yara','Tova','Elva','Ruvo','Bela','Vika','Sola','Iris','Mira','Rani','Tira'],2)
        delta=rng.randint(7,45);c=b+rng.randint(140,360)
        start=rng.randint(1150,3050)
        for j in [0,1]:
            x=start+j*delta
            if f=='crates':
                q=f'A shipment has {x} loose tiles and two crates holding {b} tiles each. How many tiles arrive?'
                val=x+2*b;work=f'The two crates supply {2*b} tiles before the loose tiles are added.'
            elif f=='balance':
                q=f'A mill makes {x} sheets on each of three shifts. Then {b} sheets are set aside. How many remain available? The calculation is three times {x} − {b}.'
                val=x*3-b;work=f'Reserving {b} sheets is equivalent to setting aside {b//3} per shift and another {b%3} overall.'
            elif f=='column':
                obj={'baseline':b,'current':x}
                q=f'Read the JSON object {json.dumps(obj)}. Report the current field after adding the baseline field once.'
                val=x+b;work=f'The baseline contributes {b} once to the current value.'
            elif f in ('both','priority'):
                x=b+delta*(1 if j else -1)
                if f=='both':
                    q=f'A tag is {a} exactly when the reading exceeds {b} and the seal is intact. Otherwise it is {z}. Reading: {x}. Seal: intact. Which tag applies?'
                    work=f'The seal is intact. The reading must also exceed {b}.'
                else:
                    q=f'Above {b} use {a}; at or below it use {z}. A hold overrides the reading with {z}. Reading: {x}. Hold: off. Which tag is issued?'
                    work=f'The hold is off. The hold takes precedence; without it the comparison is against {b}.'
                val=a if x>b else z
            elif f=='schema':
                record={'limit':b,'count':start,'unit':'m'}
                if j:record.pop('unit')
                q=f'For the JSON record below use {a} exactly when its keys are exactly limit, count and unit, otherwise use {z}. Record: {json.dumps(record)}. Which tag applies?'
                val=a if not j else z;work=f'The limit has value {b}; the key set must also include count and unit with no extras.'
            elif f=='band':
                x=(c if i%2 else b)+delta*(1 if j else -1)
                q=f'A regulator issues {a} when the reading stays within the band from {b} to {c} inclusive, and {z} outside that band. Reading: {x}. Which tag applies?'
                val=a if b<=x<=c else z;work=f'The accepted band runs from {b} through {c}, spanning {c-b} units above {b}.'
            else:
                assert f=='consensus'
                channels=['intake','filter','outlet'];flip=channels[i%3];u,v=[e for e in channels if e!=flip]
                state='shut' if i%2 else 'open';other='open' if state=='shut' else 'shut'
                obj={'batch':b,**{e:other if e==flip and j else state for e in channels}}
                q=f'For the JSON status record below, assign {a} only when intake, filter and outlet all share the exact same state; assign {z} on any split state. Record: {json.dumps(obj)}. Which tag applies?'
                val=a if len({obj[t] for t in channels})==1 else z
                work=f'In record {b}, {u} and {v} are both "{state}"; {flip} must match them to avoid a split.'
            qs.append(q);answers.append(str(val))
    elif f=='studio':
        b=rng.randrange(29,85)
        cycles=rng.randint(28,55)
        x=cycles*b//2+rng.randint(-110,110)
        vals=[b*cycles-x,b*cycles-x+(1 if i%2==0 else rng.randint(2,b-1))]
        qs=[f'A studio needs {x} beads for pins and {y} for cuffs. Beads come in bags of {b}. Buy the minimum number of whole bags to cover both jobs together, then buy two extra bags. How many bags in total?'for y in vals]
        answers=[str((x+y+b-1)//b+2) for y in vals]
        work='The two jobs share the same supply before the extra bags are added.'
    elif f=='courier':
        b=rng.randrange(32,72,2)
        rate=rng.randrange(11,33)
        accepted=rng.sample(range(b+1,99,2),2);fixed=accepted+[rng.randrange(11,b,2),rng.randrange(b+2,100,2),rng.randrange(10,b,2)]
        picks=sorted(set(range(b+1,99,2))-set(fixed))
        k=rng.randrange(6);v=[fixed[:k]+[p]+fixed[k:]for p in [b,rng.choice(picks)]]
        qs=[f'A courier earns {rate} credits per eligible scan. A reading must be odd and strictly greater than {b} to count. Readings in time order: {json.dumps(rs)}. What is the total credit?'for rs in v]
        answers=[str(sum(rate if t%2==1 and t>b else 0 for t in rs))for rs in v]
        work='A reading that meets only one test earns no credit.'
    elif f=='gallery':
        b=rng.randrange(10,35)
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
    elif f in ('quorum4','odd3','net_packs','unless_mutex'):
        b=rng.randrange(29,86)
        a,z=rng.sample(['Luma','Auri','Nori','Kira','Vela','Yara','Tova','Elva','Ruvo','Bela','Vika','Sola','Iris','Mira','Rani','Tira'],2)
        qs=[]
        if f=='net_packs':
            loss=rng.randint(76,243)
            base=rng.randint(17,76)*b+loss
            vv=[base,base+(1 if i%2 else rng.randrange(2,b))]
            qs=[f'Of {x} tiles, reserve {loss} tiles for the workshop. Ship every remaining tile. Each box holds at most {b} tiles. What is the minimum whole number of boxes required?'for x in vv]
            answers=[str((x-loss+b-1)//b)for x in vv]
            work='The workshop tiles do not take up any space in the shipping boxes.'
        elif f=='unless_mutex':
            offset=rng.randrange(1,24)
            if i%3==0:
                state=[(b+offset,"on",l)for l in ['armed','bypassed']]
                work=f'The recorded reading of {b+offset} exceeds {b} while the auxiliary pump is on.'
            elif i%3==1:
                state=[(b+x,"on","armed")for x in [-offset,offset]]
                work=f'The pump is on and the interlock is armed; crossing {b} activates the dual-run block.'
            else:
                state=[(b+offset,p,"armed")for p in ['on','off']]
                work=f'The recorded reading of {b+offset} exceeds {b} while the interlock is armed.'
            qs=[f'A controller issues {a} when the reading exceeds {b} or the pump is on, unless both occur together while the interlock is armed (which forces {z}). Otherwise issue {z}. Reading: {x}. Pump: {p}. Interlock: {l}. Which tag applies?'for x,p,l in state]
            answers=[a if (x>b or p=='on') and not (x>b and p=='on' and l=='armed') else z for x,p,l in state]
        elif f=='quorum4':
            c=rng.choice([k for k in range(25,96)if k!=b])
            turn=(i+i//4)%4
            low=rng.choice([x for x in range(4) if x!=turn])
            on=[j not in (turn,low)for j in range(4)]
            dx,dy=rng.randint(1,12),rng.randint(1,12)
            states=[]
            for bit in [False,True]:
                on[turn]=bit
                p=b+(dx if on[0] else -dx);s=c+(dy if on[3] else -dy)
                r='active' if on[1]else 'idle';h='sealed' if on[2]else 'open'
                states.append((p,r,h,s))
            qs=[f'A control board gives tag {a} when at least three of its four checks pass, otherwise tag {z}. The checks are a pressure above {b}, an active relay, a sealed hatch, and a sensor above {c}. Pressure: {p}. Relay: {r}. Hatch: {h}. Sensor: {s}. Which tag applies?' for p,r,h,s in states]
            counts=[sum((p>b,r=='active',h=='sealed',s>c)) for p,r,h,s in states]
            assert counts==[2,3] and sum(x!=y for x,y in zip(*states))==1
            answers=[a if k>=3 else z for k in counts]
            work='Each of the four separate checks contributes at most one pass to the count.'
        else:
            n=i%3
            v=['on']*n+['off']*(3-n);rng.shuffle(v);twin=v[:];twin[rng.choice([m for m,x in enumerate(v) if x=='off'])]='on'
            qs=[f'Panel {b} has three independent switches. Use tag {a} if an odd number of the switches are on, and tag {z} otherwise. Switch P is {p}, Q is {q}, and R is {r}. Which tag applies?'for p,q,r in [v,twin]]
            answers=[a if r.count("on")%2 else z for r in [v,twin]]
            work='Only switches in the on state contribute to the count.'
    else:raise ValueError(f)
    if len(set(answers))!=2 or len(set(map(len,answers)))!=1:return None
    if (i//4+i)%2:answers.reverse();qs.reverse()
    prefix=('For the case with','Looking at the case with','Regarding the case with','In the example with','Taking the case with','For this instance with','Given the case with','In this task with')[i%8]
    menu=answers[::-1] if ((i//4)+(i%3))%2 else answers[:]
    def response(v):
        if style=='short':return f'{prefix} {b}, my answer is {v}.'
        if style=='natural_cot':return f'{work} My answer for the case with {b} is {v}.'
        t='I select the first option over the second.' if menu[0]==v else 'I select the second option over the first.'
        u=f'{prefix} {b}, the options in order are {menu[0]} and {menu[1]}.'
        return (t+' '+u if style=='dual_front' else u+' '+t)
    c=[response(answers[slot]),response(answers[1-slot])]
    if answers[0].isdigit() and any(words(q)&set(answers) for q in qs):return None
    key=(lambda *v:idh([fit_seed,*v])) if fit_seed is not None else order
    sid=key('source',qs,c)
    rows=[dict(id=key('view',sid,j),question=q,value=answers[j],variant=j,slots=c,slot=slot^j)for j,q in enumerate(qs)]
    return dict(split='train',style=style,source=sid,rows=rows,context=b,family=f,index=i,attempt=attempt)
def rejected(f,*args):
    try:f(*args)
    except (ValueError,KeyError,IndexError):return True
    return False
def inspect(rows,tk):
    total=len(rows);per=total//(len(set(s["family"]for s in rows))*4)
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
    ensure(len(source_bins)in(24,48,4) and len(set(source_bins.values()))==1)
    ensure(Counter(x['style']for x in rows)=={k:total//4 for k in STYLES})
    ensure(len(registry)==4*total and not any(folds.values()) and all(c[1]==c[-1] for c in lex_fam.values()))
    ensure(nut['larger']==nut['smaller'] and nut['option/first']==nut['option/second']==total//2 and nut['slot/0']==nut['slot/1']==total)
    ensure(lex[1]+lex[0]*.5==total)
    return dict(sources=len(rows),family_counts=Counter(x["family"]for x in rows),views=total*2,labels=total*4,matched_sources=total,cells=source_bins,identity_invariants=nut,lexical_counts=lex,
       balanced_accuracy_by_construction=dict(bag_of_words_fold_by_source=.5,length_tie_half=.5,position=.5,question_word_overlap_tie_half=.5),
       lex_family=lex_fam,folds=5,all_candidate_word_bag_signed_residuals_zero=True,mutations_rejected=veto,unique_normalized_texts=len(registry))
