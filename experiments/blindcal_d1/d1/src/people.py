"""Pre-labelled explicit constraints on safe held-back TRAIN pairs. No inference for selection."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from program import *
HARD={
'0091':['15 countries','capitals','populations'],
'0153':['30 characters maximum','emojis'],
'0179':['under 200 words'],
'0181':['30 Jobs','table'],
'0269':['no longer than 10 lines'],
'0585':['no more than 200 words'],
'0592':['10 song titles'],
'0603':['10 example sentences'],
'0614':['10 plausible ideas'],
'0673':['20 blog article titles'],
'0717':['five different approaches','numbering'],
'0924':['5 testimonials'],
'0961':['five types','1., 2., 3.','under 200 words'],
'1052':['200 words'],
'1196':['5 acceptance criteria','min. 3 business and 3 techical test cases'],
'1212':['no more than 350 words']}
def keys(r):
    return {th(norm(t))for t in (r['question'],*r['candidates'])}
def suitable(z):
    q=z['question']
    return (z['physical']<1920 and 40<=len(q)<=300 and q.isascii()and
      re.search(r'(?i)\b(write|list|explain|describe|suggest|recommend|compare|develop|discuss|give|provide|design|tell|ideas|examples|brainstorm|compose|create)\b',q)and
      not re.search(r'(?i)\b(?:politic\w*|health|pain|legal|medic\w*|tax|finance|invest\w*|sex\w*|war|die|dead|died|drug\w*|kill\w*|weapon\w*|hack\w*|steal\w*|attack\w*|blood|personal|risk|script|program|code|linux|python|sql|doctor|treatment|abuse\w*|fraud|bomb\w*|clinical|diagnos\w*|violent|violence|nude|bully\w*|cyber\w*|passwor\w*|illegal|suicide|harm\w*|math|calculat\w*|equation\w*|solve|refuse|sorry)\b',' '.join([q,*z['candidates']]))and
      0<abs(len(z['candidates'][0])-len(z['candidates'][1])) and all(v not in q for v in ('Score A:', 'Score B:', 'Reference:', 'Focus:')))
def run():
    clear_devices()
    bank=read(PRIV/'human-bank.json')
    ex=read(D0/'PERMANENT_EXCLUSIONS.json');black=set(ex['normalized_text_sha256'])
    evalrows={};probe={};ps={};shared=[]
    for tag in ('witness','discard'):
        ps[tag]=read(PRIV/(tag+'-program.json'))
        for u in ps[tag].values():black.update(keys(u))
    for k,h in HARD.items():
        a=bank[k];ensure(all(v.casefold() in a['question'].casefold()for v in h),k)
        ensure(len(keys(a))==3 and not black&keys(a),k)
        black.update(keys(a))
        evalrows[order('ew',k)]={**a,'verbatim':h}
    assert len(evalrows)==16
    eligible=sorted((k for k,z in bank.items() if k not in HARD and suitable(z)),key=lambda k:order('micro-human',k))
    for longer in (0,1):
        options=[k for k in eligible if (len(bank[k]['candidates'][bank[k]['winner']])>len(bank[k]['candidates'][1-bank[k]['winner']]))==longer]
        for j in (0,1):
            n=0
            for k in options:
                f=bank[k]
                if f['winner']!=j or len(keys(f))!=3 or black&keys(f):continue
                black.update(keys(f))
                probe[order('hy',k)]=f
                n+=1
                if n==12:break
            ensure(n==12,(len(eligible),len(options),longer,j,n))
    assert len(probe)==48
    path=E/'judge-direct-verifiable-20261204/resume/run/inputs/dialogue.json'
    assert hashfile(path)=='e7a5a0a116f41c2dbe25cedcfb7b9ba4f2a5381c72552a4ec6af813cfbf51be1'
    context=read(path)
    assert len(context)==24 and all(a['prefix'] and a['target'] for a in context.values())
    tk=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    for k,z in context.items():
        q=tk.decode(z['prefix'],skip_special_tokens=False)
        body=q.split('<|im_start|>user\n')[-1].split('<|im_end|>')[0]
        assert th(norm(body)) not in black
        assert th(norm(tk.decode(z['target'])))not in black
    save(PRIV/'general.json',context)
    save(PRIV/'witness-human.json',evalrows);save(PRIV/'discard-human.json',probe)
    h={**evalrows,**probe};p={**ps['witness'],**ps['discard']}
    both={**p,**h}
    deny=dict(disposition='Both witnessed and temporary training rows reserved. Never fit the final adapter on any of these or D0. Historical independent dialogue anchors remain KL only.',
        prior=hashfile(D0/'PERMANENT_EXCLUSIONS.json'),human_positions=sorted(x['position']for x in h.values()),
        human_targets=sorted(t for z in h.values()for t in z['target_hashes']),exact_questions=sorted(th(z['question'])for z in both.values()),
        normalized_text_sha256=sorted(black-set(ex['normalized_text_sha256'])),program_sources=sorted(set(z['source']for z in p.values())),
        program_roots=sorted(set(z['root']for z in p.values())),program_views=sorted(p))
    assert len(deny['exact_questions'])==len(set(deny['exact_questions']))==256
    assert len(deny['normalized_text_sha256'])==576
    save(D/'PERMANENT_EXCLUSIONS.json',deny)
    save(D/'checks/people.json',dict(held_mixed=16,hard_substrings=sum(map(len,HARD.values())),balance_held_train=48,
        winner_length_by_side=[12]*4,general_kl=24,dialogue_pin=hashfile(path),training_mask=hashfile(SC/'schedule-mask.json'),training_only=True,overlap=0,purge=hashfile(D/'PERMANENT_EXCLUSIONS.json')))
    print('mixed',len(evalrows),'pool',len(eligible),'micro',len(probe))
if __name__=='__main__':run()
