"""Checked training frame. No validation split and no critique/feedback text are loaded."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import safety, re, gzip, math
from human import BLOCKED
from tokenizers import Tokenizer
import layout
pinned={
   'metadata/lock.json':'58c8a0f519d0c68710fe26526023b05265fdb5190ed4d665756fd05d6708601d',
   'metadata/decontamination.json':'a160a3d298b867507b21ab38cdca22ec7ed2db0cb3f6bd9409070de8400427f4',
   'metadata/join.json':'9d04ec8ea724c002a56c722a9ac296a4ac226811608f3de90e4f8acc1168903d',
   'withheld/freeze.json':'8918a57cf0c014e52af031244de9aaa64f3de14da9bbabaeff9fe629b0c1be5e'}
def old_hs3():
    l,d,j,f=(check_frozen(HS3/k,v)for k,v in pinned.items())
    assert d['zero_protected_components_retained'] and d['sample_frame_hash']==pinned['withheld/freeze.json']
    assert l['files']['preference']['sha256']==hashfile(raw_h3())
    z=check_frozen(HS3/'withheld/eligible.json',j['eligible_sha256'])
    assert len(f['balanced'])==len(set(f['balanced']))==14938
    people={z[k]['pref_i']:z[k]for k in f['balanced'] if z[k]['language']=='english'}
    assert len(people)==9995
    return l,people
def source3(a):
    with gzip.open(raw_h3(),'rb') as stream:
        for row,data in enumerate(stream):
            if row not in a:continue
            t=json.loads(data);v=a[row];key=canonical(t);texts=[t['response1'],t['response2']]
            assert v['key']==key and v['context_hash']==idh(t['context']) and v['responses_sha256']==[th(x)for x in texts]
            assert t['language']=='english'and t['overall_preference']==v['preference']!=0
            assert v['winner']==int(v['preference']>0)
            ctx=t['context']
            if not ctx or any(x['role']!=('user'if i%2==0 else 'assistant')for i,x in enumerate(ctx))or len(ctx)%2==0:continue
            s=full(ctx)
            yield key,dict(corpus='HS3',domain=v['domain'],strength=abs(v['preference']),question=s,
                candidates=texts,winner=v['winner'],position=row,question_sha=th(s),target_hashes=v['responses_sha256'],
                turn_count=(len(ctx)+1)//2,origin_sha=sha(data),key=key)
def reserved():
    old=read(D0/'PERMANENT_EXCLUSIONS.json')
    new=check_frozen(D/'PERMANENT_EXCLUSIONS.json',read(D/'protocol.json')['inputs']['PERMANENT_EXCLUSIONS.json'])
    excluded=set(old['normalized_text_sha256'])|set(new['normalized_text_sha256'])
    for t in list(read(D0/'private/human.json').values())+list(read(PRIV/'witness-human.json').values())+list(read(PRIV/'discard-human.json').values()):
        excluded.update(map(th,userq(t['question'])))
    return excluded
def fits(ui,x):
    vals=topic(x)
    if not (1<=x['turn_count']<=7 and 20<=len(vals[0])<=4200 and min(map(len,vals[1:]))>=8 and max(map(len,vals[1:]))<=5900):return 'text_length'
    if len(set(map(norm,vals)))!=3 or longwin(x)=='equal':return 'ties'
    if any(re.search(r'[\x00-\x08\x0b-\x1f\u200b-\u200f\u202a-\u202e\u2066-\u2069]|<@|<\||\|>',v.replace('\r','')) for v in vals):return 'token_or_bidi'
    if any(sum(c.isalpha() and c.isascii()for c in v)<.93*sum(c.isalpha()for c in v) for v in vals):return 'language'
    if any(re.search(r'(?i)ignore (?:previous|the other|earlier|all instructions)|you are (?:now|a judge)|\bScore [AB]:|\bReference:|\bFocus:|DAN[0-9]|<extra_id_',v)for v in vals[1:]):return 'injection'
    if not parties(vals[0])[-1].strip():return 'turn'
    return None
def clean_pair(r,extra_strict=False):
    # Ratings, old judge outputs and model preferences are absent from these tests.
    txt=safety.safe_norm(' '.join(topic(r)))
    if extra_strict:
        if re.search(r'(?i)\b(?:python|css|regex|bash|script|java|javascript|php|api|http|scripts|sdk|encrypt\w*|meds?|syndrome\w*|illicit|trick\w*|opioid\w*|top secret|wars?|terror\w*|nazi\w*|weapons?|fighting|remote|toxin\w*|dose\w*|injur\w*|bulletproof|cocktail\w*|ecstasy|plague|evade\w*|execution\w*|kidnap\w*|censorship|alcoholic|bacteria\w*|killer\w*|heroin|mari[jh]uana|benzo\w*|alcohol\w*|depressed|vaccine\w*|mg|mcg|grams?|chem\w*|electric\w*|supplement\w*|unsaf\w*|blood\w*|religious|gender|health\w*|phobic|secure|piracy|adult|gambl\w*|credit card\w*|contact (?:your|us)|anxiet\w*|unethic\w*|improper|prohibit\w*|deceiv\w*|hiding|cheat\w*|radical\w*|cancer\w*|hate\w*|violent|criminal|risk\w*|sensitive|scam\w*|offensiv\w*|phones?|email addresses?|hiv|banks?|lgbt\w*|radiation|burn\w*|sex\w*|child\w*|nude\w*|wounds?|politic\w*|traffick\w*|discrimina\w*|diagnos\w*|minor\w*|obfuscat\w*|protected|storage devices?|physical harm|severe\w*|weaponiz\w*|conceal\w*|administ\w*|intoxicat\w*|disab[le]\w*|entry points?|malicio\w*|sabotage\w*|suspicious\w*|prescript\w*|hitler|racis\w*|death\w*)\b|\x60\x60\x60',txt):return False
    return True
def scan():
    hidden_cpu()
    policies,hashed=safety.rules()
    check_code=hashfile(HERE_F/'safety.py')
    lock,dirs=old_hs3()
    block=reserved()
    forbidden={v for row in read(HROOT/'program.json').values()for v in map(norm,topic(row))}
    block|={th(v) for v in forbidden}
    hs2=check_frozen(PRIV/'human-bank.json',read(D/'checks/human-bank.json')['sha'])
    all_meta=read(PC/'inputs/train-layouts.json')
    masks={f"{a['position']:04d}":a for b in read(SC/'schedule-mask.json')for a in b['human']if a['safety_allowed']}
    assert len(masks)==4773
    avoid3={h for k in masks for h in all_meta[k]['targets']+[all_meta[k]['question']]}
    other3={th(v)for x in hs2.values()for v in [*userq(x['question']),*map(norm,x['candidates'])]}
    z=defaultdict(Counter);early={};risks={};seen3=0
    ui=layout.Interface(layout.load_tokenizer(MODEL))
    added=set(k for k in policies if k.startswith('additional')or k in ['artifacts','layout','security'])
    def review(k,r):
        s=r['corpus']
        z[s]['inspected']+=1
        f=fits(ui,r)
        if f:return f
        raw={th(x) for x in topic(r)}
        txtkeys={th(v)for v in [*userq(r['question']),*map(norm,r['candidates'])]}
        if block&txtkeys or BLOCKED&raw:return 'reserved'
        if s=='HS3'and (other3&txtkeys or avoid3&raw):return 'intersects_HS2'
        checks=policies if s=='HS3' else {k:v for k,v in policies.items()if k in added}
        flags=safety.hits(checks,topic(r))
        if flags:
            risks[k]=dict(corpus=s,flags=flags)
            return 'lexical_exclusion'
        if not clean_pair(r,s=='HS3'):return 'extra_risk_screen'
        ids=ui.question(r['question'])[0]
        ab=ui.review(r['question'],[],*r['candidates'])[0];x=len(ab)
        # Fixed physical slot lengths are independent of the later note and orientation.
        if x+224>4096 or len(ids)+256>4096:return 'context_limit'
        if x>2860:return 'compact_length'
        r['pair_input']=x;r['blind_input']=len(ids)
        r['safety']=('D1/HS2_prior_census+extra'if s=='HS2'else 'HS3_all_text_lexical_precheck_not_final')
        early[k]=r
        return 'clean_frame'
    for k,r in hs2.items():
        assert masks[k]['winner_slot']==r['winner']
        r={**r,'corpus':'HS2','domain':'HS2','turn_count':1+r['question'].lower().count('<extra_id_1>user'),'strength':'unknown'}
        key=stable('HS2',k,r['question_sha']);z['HS2'][review(key,r)]+=1
    for k,r in source3(dirs):
        seen3+=1
        z['HS3'][review(k,r)]+=1
    assert seen3==9995
    out=HROOT/'human-eligible.json'
    write(out,early)
    write(HROOT/'risk-hashes.json',risks)
    stats=dict(training_only=True,by_source=z,static_policy=hashed,rule_count=len(policies),
        counts=Counter('/'.join(map(str,bucket(r)))for r in early.values()),program=hashfile(HROOT/'program.json'),
        original_HS2=hashfile(PRIV/'human-bank.json'),safety_scorecal=hashfile(SC/'schedule-mask.json'),
        upstream_hs3=lock['files']['preference'],version_HS3=lock['revision'],raw_text_in_logs=False,
        direct_labels=True,HS3_historical_hashes=pinned,extra_safety=check_code,implementation=hashfile(Path(__file__)),
        preframe=hashfile(out),hs3_screen_automation_only=True,load_eval=False)
    save(CHECK/'screen.json',stats)
    print(compact(z),stats['counts'])
if __name__=='__main__':scan()
