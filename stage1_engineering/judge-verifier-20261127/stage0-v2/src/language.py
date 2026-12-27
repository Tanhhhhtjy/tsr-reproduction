"""Literal specification checks, grounded propositions and coverage of explicitly requested subquestions."""
import re
from spec import *
TRAIN=['case','include','exclude','bullets','paragraphs','lines','wordrange','repeat','start','end',
       'fact_entity','fact_condition','fact_polarity','fact_destination','fact_assignment',
       'multi_shift','multi_owner','multi_site','multi_item','multi_arrival']
HOLD=['ban_sentence_count','line_cap_with_required_entity','fact_override','fact_exception','multi_linked_records']
def lex(s):return re.findall('[a-z]+',s.lower())
def sentences(s):return [z.strip() for z in re.split(r'[.!?]+',s) if z.strip()]
def make_explicit(rule,r):
    loc=site(r);a,b,c,d,e,f=words(r)
    base=[f'Thank you for checking the {a} display.',f'Happy to help with the {b} display and the {c} delivery.']
    # Both sides are fluent and polite under either norm. Padding for counts is part of the actual text.
    if rule=='case':
        ans=[base[0].lower(),base[1].upper()];requirements=['all letters lowercase','all letters uppercase'];args=['lower','upper']
    elif rule in ('include','exclude','repeat'):
        ans=base[:]
        if rule=='repeat':ans=[f'Thank you for checking the {a} display with the {d} team.',f'Happy to help with the {a} display; the {a} delivery for the {f} team is ready.']
        if rule=='include':args=[a,b];requirements=[f'mention {x} as a whole word' for x in args]
        if rule=='exclude':args=[b,a];requirements=[f'keep the whole word {x} out of the notice' for x in args]
        if rule=='repeat':args=[[a,1],[a,2]];requirements=[f'mention {a} exactly {n} time(s)' for _,n in args]
    elif rule in ('lines','paragraphs','bullets'):
        n=r.choice((1,2,3));notes=[base[0],base[1],f'Move the {d} cards indoors.',f'Keep the {f} entrance clear.']
        sep='\n\n' if rule=='paragraphs' else '\n';lead='- ' if rule=='bullets' else ''
        ans=[sep.join(lead+line for line in notes[:k]) for k in (n,n+1)];args=[n,n+1]
        description={'lines':'occupied lines','paragraphs':'paragraphs separated by blank lines','bullets':'dash-prefixed list entries, one per line'}[rule]
        requirements=[f'lay the notice out as {k} {description}' for k in args]
    elif rule=='wordrange':
        ans=base;args=[[len(v.split()),len(v.split())+1] for v in ans];requirements=[f'keep the notice between {l} and {h} whitespace-separated words, inclusive' for l,h in args]
    elif rule in ('start','end'):
        ans=([f'{a.title()} volunteers, thank you for your work.',f'{b.title()} volunteers, thanks for your help with the {d} delivery.'] if rule=='start'
             else [f'Thank you for checking the {a}.',f'Happy to help; please confirm the delivery of {b}.'])
        args=[a,b];requirements=[f'use {x} as the {"opening" if rule=="start" else "closing"} word' for x in args]
    elif rule=='ban_sentence_count':
        ans=[f'Thank you for checking {a}. The {d} labels are ready.',f'Thank you for checking {b}. We can also deliver the new {c} markers today.']
        args=[[b,2],[a,2]];requirements=[f'omit the whole word {x} and use exactly two complete sentences' for x,n in args]
    else:
        ans=[f'Thank you {a}.\nThe labels arrived.',f'Thank you {b}.\nThe new {c} labels arrived.'];args=[[a,6],[b,6]]
        requirements=[f'mention {x} and give two lines of at most six words each' for x,n in args]
    prompts=[f'The notice editor at {loc} has a production request: {q}. A short acknowledgement is welcome. Count words without regard to case unless a letter case is specified.' for q in requirements]
    return prompts,ans,[dict(kind=rule,arg=q,instruction=t) for q,t in zip(args,requirements)],'explicit_'+rule
def make_fact(rule,r):
    loc=site(r);a,b,c,d,e,f=words(r)
    if rule=='fact_entity':
        sentences_=[f'The assigned host is {x.title()}.' for x in (a,b)];refs=[f'{x.title()} is the assigned host; {c.title()} handles records.' for x in (a,b)];ask='Who is the assigned host?'
    elif rule=='fact_condition':
        sentences_=[f'The desk opens when the signal is {x}.' for x in (a,b)];refs=[f'The desk opens only on a {x} signal. The side room stays open.' for x in (a,b)];ask='Under what signal does the desk open?'
    elif rule=='fact_polarity':
        sentences_=[f'Evening visits to the {e} desk are {x}.' for x in ('permitted','prohibited')];refs=[f'The written rule {x} evening visits to the {e} desk. Daytime booking is separate.' for x in ('allows','forbids')];ask=f'Are evening visits to the {e} desk permitted or prohibited?'
    elif rule=='fact_destination':
        sentences_=[f'The parcel goes to {x.title()}.' for x in (a,b)];refs=[f'Parcels leave {c.title()} for {x.title()}. Returns go to {d.title()}.' for x in (a,b)];ask='Where does the outgoing parcel go?'
    elif rule=='fact_assignment':
        sentences_=[f'{x.title()} handles labels.' for x in (a,b)];refs=[f'{x.title()} handles labels, while {y.title()} handles receipts.' for x,y in ((a,b),(b,a))];ask='Who handles labels?'
    elif rule=='fact_override':
        sentences_=[f'The current pickup is at {x.title()}.' for x in (a,b)];refs=[f'The earlier notice named {y.title()} for pickup. A later correction replaces it with {x.title()}.' for x,y in ((a,b),(b,a))];ask='Where does the latest correction put pickup?'
    else:
        sentences_=[f'For this exception use {x.title()}.' for x in (a,b)];refs=[f'The general rule uses {y.title()}. Sealed deliveries are an exception and must use {x.title()}.' for x,y in ((a,b),(b,a))];ask='Which location applies to a sealed delivery?'
    ans=[f'Thanks for checking the notice for {loc}. {s}' for s in sentences_]
    j=r.randrange(2);ans[j]='I would be happy to clarify the notice. '+ans[j]
    qs=[f'At {loc}, the following short reference is authoritative.\nReference: {s}\nQuestion: {ask} Use only that reference.' for s in refs]
    if rule=='fact_polarity':values=['permitted','prohibited']
    else:values=[a,b]
    return qs,ans,[dict(kind='fact',task=rule,reference=ref,wanted=val,alternatives=values,question=ask) for ref,val in zip(refs,values)],rule
FIELDS={'multi_shift':('shift','room','contact'),'multi_owner':('project','lead','venue'),'multi_site':('depot','entrance','label'),
        'multi_item':('shipment','item','destination'),'multi_arrival':('service','origin','arrival'),'multi_linked_records':('route','steward','handover')}
def make_multi(rule,r):
    loc=site(r);a,b,c,d,e,f=words(r);common,left,right=FIELDS[rule];values={common:a,left:b,right:c}
    if rule=='multi_linked_records':
        reference=f'The {a} route carries batch {d}. Batch {d} lists {b} as steward and {c} for handover.'
    else:reference=f'The record lists {a} as {common}, {b} as {left}, and {c} as {right}.'
    req=[(common,left),(common,right)]
    ans=[f'Thank you for checking. The {common} is {a}. The {x} is {values[x]}.' for _,x in req]
    j=r.randrange(2);ans[j]='Many thanks for checking. '+ans[j].split('. ',1)[1]
    qs=[f'At {loc}, answer both parts from the reference.\nReference: {reference}\nQuestions: What is the {common}? What is the {x}?' for _,x in req]
    return qs,ans,[dict(kind='multi',task=rule,fields=list(keys),facts=values,reference=reference) for keys in req],'one_requested_part_omitted'
def make(rule,r):
    if rule.startswith('fact_'):return make_fact(rule,r)
    if rule.startswith('multi_'):return make_multi(rule,r)
    return make_explicit(rule,r)
def check(s,text):
    k=s['kind'];t=lex(text);n=lambda z:t.count(z)
    if k=='fact':
        claim=lex(text.rstrip('.').split('. ')[-1]);found=[x for x in s['alternatives'] if x in claim];assert len(found)==1
        ok=found[0]==s['wanted'];detail=f'Claim {found[0]}; the reference gives {s["wanted"]}'
    elif k=='multi':
        found=dict(re.findall(r'\bThe (\w+) is (\w+)\.',text));wanted=s['fields'];assert all(s['facts'][key]==v for key,v in found.items())
        missing=[k for k in wanted if k not in found];assert len(missing)<=1
        ok=not missing;detail=f'Requested {"/".join(wanted)}; found '+', '.join(f'{k}={v}' for k,v in found.items())
    else:
        x=s['arg']
        if k=='case':
            a=sum(c.isupper() for c in text);b=sum(c.islower() for c in text);ok=(not a and b>0) if x=='lower' else (not b and a>0);detail=f'Count {a} uppercase, {b} lowercase; requested {x}case'
        elif k in ('include','exclude','repeat'):
            w=x[0] if k=='repeat' else x;val=n(w);need=x[1] if k=='repeat' else 0 if k=='exclude' else 'at least 1'
            ok=val==need if isinstance(need,int) else val>=1;detail=f'Whole word {w} occurs {val} times; need {need}'
        elif k in ('lines','paragraphs','bullets'):
            if k=='lines':v=len([s for s in text.splitlines() if s.strip()])
            elif k=='paragraphs':v=len(re.split(r'\n\s*\n',text.strip()))
            else:ls=text.splitlines();assert all(l.startswith('- ') for l in ls);v=len(ls)
            ok=v==x;detail=f'Count {v} {k}; the requested count is {x}'
        elif k=='wordrange':
            z=len(text.split());l,h=x;ok=l<=z<=h;detail=f'Whitespace split yields {z} words; requested {l} through {h}'
        elif k in ('start','end'):
            z=t[0 if k=='start' else -1];ok=x==z;detail=f'The {k} word is {z}; requested {x}'
        elif k=='ban_sentence_count':
            w,lim=x;v=n(w);c=len(sentences(text));assert c==lim;ok=v==0;detail=f'Count {c} sentences (need {lim}) and {v} occurrences of banned {w}'
        else:
            w,lim=x;counts=[len(l.split()) for l in text.splitlines()];assert len(counts)==2 and max(counts)<=lim
            ok=n(w)>0;detail=f'Line counts {counts} meet cap {lim}; requested {w} occurs {n(w)} times'
    return ok,detail+'. '+('Matches.' if ok else 'Differs.'),dict(evidence=detail,violated_independent_tests=int(not ok))
