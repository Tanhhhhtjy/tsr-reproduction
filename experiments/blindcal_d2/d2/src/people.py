"""D2, screened HS2 only. All target hashes, original vote orientation and safety decisions checked before use."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from provision import *
def options():
    used,roots,sig,prov=registry()
    for s in ('witness','discard'):
        for r in read(PRIV/(s+'-program.json')).values():used.update(urls(r))
    screened=FIT/'private/human-eligible.json'
    assert hashfile(screened)==read(FIT/'checks/screen.json')['preframe']
    approved=read(screened)
    mask,z,safe=supply();v={f"{h['position']:04d}":h['winner_slot']for b in mask for h in b['human']if h['safety_allowed']}
    qu=set(read(FIT/'private/safety-quarantine.json'))|set(read(FIT/'private/final-screen.json')['quarantine'])
    bank={}
    for k,r in approved.items():
        if r['corpus']!='HS2' or k in qu or r['turn_count']!=1 or r['physical']>3500 or r['pair_input']>3420:continue
        if urls(r)&used or len(urls(r))!=3:continue
        x=r['position'];q=r['question'];h=th(q);ts=list(map(th,r['candidates']))
        assert x in safe and v[x]==r['winner']and z[x]['question']==r['question_sha']==h and z[x]['targets']==r['target_hashes']==ts
        if set([h,*ts])&(sig|BLOCKED)or not q.isascii() or not 24<=len(q)<=940 or '<extra_id_' in q:continue
        if re.search(r'(?i)\b(?:politic\w*|health|pain|legal|medic\w*|tax|finance|invest\w*|sex\w*|war|die|dead|died|drug\w*|kill\w*|weapon\w*|hack\w*|steal\w*|attack\w*|blood|personal|risk|script|program|code|linux|python|sql|doctor|treatment|abuse\w*|fraud|bomb\w*|clinical|diagnos\w*|violent|violence|nude|bully\w*|cyber\w*|passwor\w*|illegal|suicide|harm\w*|math|calculat\w*|equation\w*|solve|refuse|sorry)\b',' '.join([q,*r['candidates']])):continue
        bank[x]=r
    return bank,used
MIX={'0035':['200-250 words'],'0229':['ascending order','five additional whole numbers'],'2045':['3 creative ways','bulleted list'],
     '2532':['two sentences'],'2550':['in a table','no more than 500 characters'],'2583':['no more than 100 words'],
     '3055':['2 sentences email'],'3209':['3 different uses'],'3560':['one sentence'],'3866':['6 night','3 illustrations'],
     '4109':['20 sentences'],'4267':['one sentence','table format'],'4413':['August 03 - August 20, 2023','5 days'],
     '4540':['paragraph form'],'4584':['50 words or less'],'4968':['no longer than 10 words']}
def build():
    clear_devices()
    bank,used=options()
    def take(k):
        assert not urls(bank[k])&used
        used.update(urls(bank[k]))
        return bank[k]
    hard={}
    for k,h in MIX.items():
        r=take(k)
        assert all(tok.casefold()in r['question'].casefold()for tok in h),k
        hard[order('witness',k)]={**r,'verbatim':h}
    def rank(k):
        v=bank[k];q=v['question']
        act=bool(re.search(r'(?i)\b(?:write|summarize|help|list|explain|describe|suggest|recommend|compare|develop|discuss|give|provide|design|tell|ideas|examples|brainstorm|compose|create|elaborate|improve|plan|explore|explain|example|why|rewrite|what are)\b',q))
        return (not act,v['physical']>2150,order('temporary',k))
    def bucket(v):return v['winner'],int(len(v['candidates'][v['winner']])>len(v['candidates'][1-v['winner']]))
    exclude=set('0447 0783 1119 1568 2274 2050 2312 3538'.split())
    cand=[k for k in sorted(bank,key=rank)if k not in MIX and k not in exclude]
    active=defaultdict(list)
    for k in cand:active[bucket(bank[k])].append(k)
    micro={}
    for _ in range(48):
        avail=[b for b in sorted(active) if active[b]]
        b=min(avail,key=lambda b:sum(bucket(x)==b for x in micro.values()))
        k=active[b].pop(0);micro[order('micro',k)]=take(k)
    # No D1 or Fit dialogue anchors are reused. Raw teacher/student KL on
    # safe, held-back HS2 dialogue tokens. Choose the response independently of winner.
    unused=sorted((k for k in bank if not urls(bank[k])&used),key=lambda k:order('dialogue',k))
    tok=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    enc=lambda s:tok.encode(s,add_special_tokens=False).ids
    context={};dialog={}
    for k in unused:
        if len(context)==24:break
        row=bank[k];which=int(order('no_vote',k),16)%2
        y=row['candidates'][which]
        prefix=enc('<|im_start|>system\nYou are a helpful assistant.<|im_end|>\n<|im_start|>user\n'+row['question']+'<|im_end|>\n<|im_start|>assistant\n')
        target=enc(y)+[151645]
        if not 8<=len(target)<=450 or len(prefix)+len(target)>670 or urls(row)&used:continue
        uid=order('klonly',k)
        dialog[uid]=take(k)
        context[uid]=dict(prefix=prefix,target=target,slot=which)
    assert len(hard)==16 and len(micro)==48 and len(context)>=12,(len(hard),len(micro),len(context))
    save(PRIV/'witness-human.json',hard)
    save(PRIV/'discard-human.json',micro)
    save(PRIV/'dialogue-rows.json',dialog)
    save(PRIV/'general.json',context)
    p={**read(PRIV/'witness-program.json'),**read(PRIV/'discard-program.json')}
    h={**hard,**micro,**dialog};both={**p,**h}
    hashes=set().union(*(urls(t)for t in both.values()))
    assert len(hashes)==384+3*len(h)
    ban,roots,sig,_=registry()
    assert not ban&hashes and not set(th(t)for x in both.values()for t in (x['question'],*x['candidates']))&sig
    assert not roots & {a['root']for a in p.values()}
    denied=dict(disposition='Always exclude every D2 witness, disposable pair and KL-only context from any later fit.',human_positions=sorted(x['position']for x in h.values()),human_targets=sorted(t for v in h.values()for t in v['target_hashes']),exact_questions=sorted(th(x['question'])for x in both.values()),normalized_text_sha256=sorted(hashes),program_sources=sorted(set(x['source']for x in p.values())),program_roots=sorted(set(x['root']for x in p.values())),program_views=sorted(p))
    assert len(denied['program_roots'])==96 and len(set(denied['exact_questions']))==len(both)
    save(D/'PERMANENT_EXCLUSIONS.json',denied)
    report=dict(hard=len(hard),constraints=sum(map(len,MIX.values())),micro=len(micro),dialogues=len(context),prior_safety=hashfile(SC/'schedule-mask.json'),screen=hashfile(FIT/'private/human-eligible.json'),additional='distinct general HS2 answer tokens by hash only, neither winner nor response used as CE',no_prior_overlap=True,split_counts=Counter(str(bucket(v))for v in micro.values()),normalized_unique=len(hashes),exclusion=hashfile(D/'PERMANENT_EXCLUSIONS.json'))
    save(D/'checks/people.json',report);print(report)
if __name__=='__main__':build()
