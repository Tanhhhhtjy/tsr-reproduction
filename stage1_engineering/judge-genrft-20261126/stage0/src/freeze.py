import gzip,json,sys
from collections import Counter
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup_env import *
from rules import PROMPT,tests
from common import turns,MODEL
from runtime import digest
from transformers import AutoTokenizer
def freeze(stage):
    guard();tests()
    if stage=='B':assert load(OUT/'checks/A.json')['passed']
    source=B1/'sources/preference.jsonl.gz';audit=load(B1/'audit.json')
    pin(source,audit['preference_file_sha256']);model=load(B1/'model-integrity.json')
    previous=ENG/'judge-srkl-20261126/prefix-intervention'
    pin(previous/'results.json',load(previous/'verification.json')['results_sha256'])
    if stage=='A':
        for n,h in model['verified'].items():pin(MODEL/n,h)
        assert not any(MODEL.glob('adapter*')) and MODEL.resolve()==Path(model['path']).resolve()
        code={n:sha(SRC/n) for n in ['rules.py','freeze.py','generate.py','score.py','run_stage.py','setup_env.py']}
        seal(OUT/'inputs/lock.json',dict(stage='Gen-RFT Stage 0',protocol=str(DEC),protocol_sha256=sha(DEC),system_prompt=PROMPT,system_sha256=key(PROMPT),
            seed=SEED,code=code,base=model,api_calls=0,prior_gpu_hours=load(previous/'verification.json')['cumulative_gpu_hours'],
            source_sha256=sha(source),format='exact unique terminal Answer line; >=40 stripped review chars; no first-sentence premature verdict. 120 words in prompt; separately report word compliance.',
            mechanical_rule='both terminal verdicts must match the known answer; additionally report both correct and format-legal',
            gate_counts=dict(mechanical=4,legal_real=36,yield_total=39,yield_short=13),
            batch_plan='A: one greedy direction per call. B: one prompt/direction and four independent rows sampled together; one CUDA RNG stream seeded 20261123 with before/after states for restart.',
            subset='first 64 short-win and first 64 long-win in the original training hash order sha256(train:20261123:<row>); Unicode character lengths, ties excluded',
            A=dict(temperature=0,greedy=True,max_new_tokens=192),B=dict(temperature=.6,top_p=.9,top_k=0,max_new_tokens=192,K=4)))
    lock=load(OUT/'inputs/lock.json')
    pin(DEC,lock['protocol_sha256'])
    tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True,verbose=False)
    hidden={};items=[]
    if stage=='A':
        p=HIST/'sample.json';pin(p,load(previous/'verification.json')['sample_sha256']);s=load(p)
        for ix,x in enumerate(s['controls'],1):
            uid=f'control-{ix}';items.append((uid,dict(prompt=x['question'],response_1=x['A'],response_2=x['B'])))
            hidden[uid]=dict(group='mechanical',winner=x['correct'])
        wanted={r['row']:r for r in s['real']};raw={}
        with gzip.open(source,'rt') as f:
            for i,line in enumerate(f):
                if i in wanted:raw[i]=json.loads(line)
        for x in s['real']:
            i=x['row'];r=raw[i];assert r['split']=='val'
            assert [key(r[k]) for k in ('prompt','response_1','response_2')]==[x[k] for k in ('prompt_sha256','A_sha256','B_sha256')]
            uid=f'row-{i}';items.append((uid,r));hidden[uid]=dict(group='real',winner=('A' if r['preference_strength']<0 else 'B'))
        assert len(items)==24 and len(raw)==20
    else:
        pairs=PRE/'inputs/pairs.json';pin(pairs,load(PRE/'checks/data-independent.json')['pairs_sha256'])
        schedule=[r['row'] for r in load(pairs)]
        assert len(schedule)==len(set(schedule))==5108 and schedule==sorted(schedule,key=lambda i:key(f'train:{SEED}:{i}'))
        ids=set(schedule);raw={}
        with gzip.open(source,'rt') as f:
            for i,line in enumerate(f):
                if i in ids:raw[i]=json.loads(line)
        groups=Counter()
        for i in schedule:
            r=raw[i];assert r['split']=='train' and r['preference_strength']!=0
            w='A' if r['preference_strength']<0 else 'B';a,b=(len(r[k]) for k in ('response_1','response_2'))
            if a==b:continue
            g='short' if (w=='A')==(a<b) else 'long'
            if groups[g]>=64:continue
            uid=f'row-{i}';items.append((uid,r));hidden[uid]=dict(group=g,winner=w,lengths=[a,b],selection_hash=key(f'train:{SEED}:{i}'))
            groups[g]+=1
            if len(items)==128:break
        assert groups=={'short':64,'long':64}
    cases=[]
    for uid,r in items:
        a,b=r['response_1'],r['response_2'];chat=turns(r['prompt']);orders={}
        for order,(x,y) in [('AB',(a,b)),('BA',(b,a))]:
            payload=json.dumps(dict(conversation=chat,A=x,B=y),ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e')
            assert set(json.loads(payload))=={'conversation','A','B'} and json.loads(payload)['A']==x
            text=tok.apply_chat_template([dict(role='system',content=PROMPT),dict(role='user',content=payload)],tokenize=False,add_generation_prompt=True)
            prefix=tok.encode(text,add_special_tokens=True);orders[order]=dict(prefix=prefix,prefix_sha256=digest(prefix),rendered_prompt=text,rendered_sha256=key(text))
        cases.append(dict(id=uid,source_hashes=[key(r[k]) for k in ('prompt','response_1','response_2')],orders=orders))
    seal(OUT/'withheld'/(stage+'.json'),hidden)
    seal(OUT/'inputs'/(stage+'.json'),dict(stage=stage,lock_sha256=sha(OUT/'inputs/lock.json'),cases=cases))
    progress('frozen_'+stage,0,len(cases)*2*(4 if stage=='B' else 1),next_action='blind_generation')
if __name__=='__main__':freeze(sys.argv[1])
