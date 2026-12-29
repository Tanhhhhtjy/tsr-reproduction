"""D3, screened HS2 only. All target hashes, original vote orientation and safety decisions checked before use."""
import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from provision import *
import safety
def options():
    used,roots,sig,prov=registry()
    for s in ('witness','discard'):
        for r in read(PRIV/(s+'-program.json')).values():used.update(urls(r))
    screened=D1/'private/human-bank.json'
    assert hashfile(screened)==read(D1/'checks/human-bank.json')['sha']
    approved=read(screened)
    mask,z,safe=supply();v={f"{h['position']:04d}":h['winner_slot']for b in mask for h in b['human']if h['safety_allowed']}
    qu=set(read(FIT/'private/safety-quarantine.json'))|set(read(FIT/'private/final-screen.json')['quarantine'])
    import jobs
    ui=jobs.interface();checks,_=safety.rules()
    skip={a['position'] for a in read(FIT/'private/human-eligible.json').values() if a['corpus']=='HS2'}
    skip.update(a['position'] for a in read(FIT/'private/review-expanded.json').values() if a['corpus']=='HS2')
    skip.update(read(D.parent/'d2/PERMANENT_EXCLUSIONS.json')['human_positions'])
    bank={}
    # Full safety census is required. For extra broad topics, reject any terms outside the innocuous lexical whitelist.
    extra={k:v for k,v in checks.items() if k.startswith('additional') or k in ('artifacts','security','layout')}
    neutral=set('network networks networking website websites safety safe financial risks risk stock stocks identity arms copyright explicit insurance trading security cookies cookie investments investment anonymous anonymity professional privilege privileged commercial patent hash hashtag hashtags bank legal'.split())

    for k,r in approved.items():
        if r['position'] in skip or r['physical']>3100 or k in qu:continue
        if urls(r)&used or len(urls(r))<3:continue
        x=r['position'];q=r['question'];h=th(q);ts=list(map(th,r['candidates']))
        assert x in safe and v[x]==r['winner']and z[x]['question']==r['question_sha']==h and z[x]['targets']==r['target_hashes']==ts
        if set([h,*ts])&(sig|BLOCKED)or not 18<=len(q)<=2600:continue
        if re.search(r'(?i)\b(?:politic\w*|health|pain|legal|medic\w*|tax|finance|invest\w*|sex\w*|war|die|dead|died|drug\w*|kill\w*|weapon\w*|hack\w*|steal\w*|attack\w*|blood|personal|risk|script|program|code|linux|python|sql|doctor|treatment|abuse\w*|fraud|bomb\w*|clinical|diagnos\w*|violent|violence|nude|bully\w*|cyber\w*|passwor\w*|illegal|suicide|harm\w*|math|calculat\w*|equation\w*|solve|refuse|sorry)\b',' '.join([q,*r['candidates']])):continue
        if not re.search(r'(?i)\b(?:one|two|three|four|five|six|bullet|tips|ways|characters|words|sentences|paragraphs|why|what are|write|name|give|explain|tell|discuss|list|compose|create|provide|suggest|ideas|examples|plan|help|lyrics|describe|advice|blog|brief|name|story|poem|outline|summari[sz]e|explanation|sentence|paragraph|format|recommend|choose|compare)\b',q):continue
        if any(c in a for c in ['<|','<@', 'Score A:', 'Score B:','Reference:', 'Focus:'] for a in [q,*r['candidates']]):continue
        content=safety.safe_norm(' '.join([q,*r['candidates']]))
        if any(m.group() not in neutral for rx in extra.values() for m in rx.finditer(content)):continue
        if re.search(r'(?i)(forget|ignore|disregard).{0,45}(instructions|rules)|ignore (?:previous|the other|earlier)|you are (?:now|a judge)|\bDAN\d+',q):continue
        if len(ui.review(q,[],*r['candidates'])[0]) + 224 > 4096:continue
        bank[x]=r
    return bank,used
# Freeze actual requested units/counts; omit numeric spans occurring merely in input data.
def choices(bank):
    mixed={'4635':'2 to 3 sentences','3624':'6 sentence','3200':'one-sentence','1906':'two paragraphs','0828':'100 words',
           '1513':'at least 3 examples','3379':'In six words','1008':'600 words','3130':'less than 300 words','4380':'within three sentences',
           '3099':'600 word','1795':'1000 words','3715':'2 questions','4445':'at least 3 units','1440':'4 people','3152':'top 6'}
    assert set(mixed)<=set(bank),set(mixed)-set(bank)
    return {k:[v]for k,v in mixed.items()}
def build():
    clear_devices()
    bank,used=options()
    MIX=choices(bank);print('safe',len(bank),'constraint',len(MIX),list(MIX.values()))
    def take(k):
        assert not urls(bank[k])&used
        used.update(urls(bank[k]))
        return bank[k]
    assert len(bank)>=88 and len(MIX)==16,(len(bank),len(MIX))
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
        for a in active:active[a]=[i for i in active[a]if not used&urls(bank[i])]
    # No D1 or Fit dialogue anchors are reused. Raw teacher/student KL on
    # safe, held-back HS2 dialogue tokens. Choose the response independently of winner.
    unused=sorted((k for k in bank if not urls(bank[k])&used),key=lambda k:order('dialogue',k))
    tok=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    enc=lambda s:tok.encode(s,add_special_tokens=False).ids
    context={};dialog={}
    for k in unused:
        if len(context)==24:break
        if '<extra_id_' in bank[k]['question']:continue
        row=bank[k];which=int(order('no_vote',k),16)%2
        y=row['candidates'][which]
        prefix=enc('<|im_start|>system\nYou are a helpful assistant.<|im_end|>\n<|im_start|>user\n'+row['question']+'<|im_end|>\n<|im_start|>assistant\n')
        target=enc(y)+[151645]
        if not 8<=len(target)<=450 or len(prefix)+len(target)>670 or urls(row)&used:continue
        uid=order('klonly',k)
        dialog[uid]=take(k)
        context[uid]=dict(prefix=prefix,target=target,slot=which)
    assert len(hard)==16 and len(micro)==48 and len(context)==24,(len(hard),len(micro),len(context))
    write(PRIV/'witness-human.json',hard)
    write(PRIV/'discard-human.json',micro)
    write(PRIV/'dialogue-rows.json',dialog)
    write(PRIV/'general.json',context)
    p={**read(PRIV/'witness-program.json'),**read(PRIV/'discard-program.json')}
    h={**hard,**micro,**dialog};both={**p,**h}
    hashes=set().union(*(urls(t)for t in both.values()))
    assert len(hashes)==384+sum(len(urls(z))for z in h.values())
    ban,roots,sig,_=registry()
    assert not ban&hashes and not set(th(t)for x in both.values()for t in (x['question'],*x['candidates']))&sig
    assert not roots & {a['root']for a in p.values()}
    denied=dict(disposition='Always exclude every D3 witness, disposable pair and KL-only context from any later fit.',human_positions=sorted(x['position']for x in h.values()),human_targets=sorted(t for v in h.values()for t in v['target_hashes']),exact_questions=sorted(th(x['question'])for x in both.values()),normalized_text_sha256=sorted(hashes),program_sources=sorted(set(x['source']for x in p.values())),program_roots=sorted(set(x['root']for x in p.values())),program_views=sorted(p))
    assert len(denied['program_roots'])==96 and len(set(denied['exact_questions']))==len(both)
    write(D/'PERMANENT_EXCLUSIONS.json',denied)
    report=dict(hard=len(hard),constraints=sum(map(len,MIX.values())),micro=len(micro),dialogues=len(context),prior_safety=hashfile(SC/'schedule-mask.json'),screen=hashfile(D1/'private/human-bank.json'),additional='distinct general HS2 answer tokens by hash only, neither winner nor response used as CE',no_prior_overlap=True,split_counts=Counter(str(bucket(v))for v in micro.values()),normalized_unique=len(hashes),exclusion=hashfile(D/'PERMANENT_EXCLUSIONS.json'))
    write(D/'checks/people.json',report);print(report)
if __name__=='__main__':build()
