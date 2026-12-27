"""Build public input references and static witnesses. No GPU or model-forward capability is used."""
from pathlib import Path
import gzip, json, hashlib,sys,unicodedata,re,platform,os
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from importlib.metadata import version
import numpy as np
import pyarrow.parquet as pq
from transformers import AutoTokenizer
R=Path(__file__).resolve().parents[1]; E=R/'evidence'; ENG=R.parent; OLD=ENG/'judge-visibility-probe-20261129'
B1=ENG/'judge-b1-20261123';OA=ENG/'judge-causal-mask-20261122';SEED=20261130
sys.path[:0]=[str(R/'src'),str(OLD/'src')]
from interface import layout,parse
from design import instrument_ok,group_diagnostics,DIGITS,first_score,distribution,pool_pair,winning_slot,flags,route,mcnemar_greater,reproducible_seed
def read(p):return json.loads(p.read_bytes())
def put(p,x):p.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(8<<20),b''):h.update(b)
    return h.hexdigest()
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def norm(t):return ' '.join(re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',t).casefold()))
def grams(s):return {s[i:i+5] for i in range(max(1,len(s)-4))}
def gz(p):
    with gzip.open(p,'rt') as f:yield from map(json.loads,f)
def hvector(ids):return hashlib.sha256(np.asarray(ids,dtype='<i4').tobytes()).hexdigest()
def main():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')==''
    prev=read(OLD/'protocol-draft.json');static=read(OLD/'evidence/static-check.json')
    assert sha(OLD/'protocol-draft.json')=='2fba8788456ce6ca0a41415e869bc0fee52b557f465d5a85fca14dfe3d774f5d'
    roots={m:(OLD/prev['models'][m]['path']).resolve() for m in ('B0','Qwen')}
    pins={roots['B0']/f:h for f,h in static['models']['B0']['base_files_verified'].items()}
    pins.update({roots['Qwen']/f:v['sha256'] for f,v in prev['models']['Qwen']['publisher_lfs_pins'].items()})
    pins.update({OLD/f:h for f,h in prev['frozen_files'].items() if f.startswith('assets/qwen/') or f in ['src/interface.py','evidence/samples.json','evidence/gold-closed.json']})
    source=read(B1/'sources.json');pref=B1/'sources/preference.jsonl.gz';pins[pref]=source['preference/preference.jsonl.gz']['sha256']
    osp=OA/'sources/oasst.gz';pins[osp]=read(OA/'work/oasst.gz.source.json')['sha256']
    for f in ('mt.parquet','ifeval-github.jsonl'):pins[OA/'sources'/f]=read(OA/'work'/(f+'.source.json'))['sha256']
    def check(item):
        p,expected=item
        assert sha(p)==expected,p
        return str(p),expected
    with ThreadPoolExecutor(5) as pool:verified=dict(pool.map(check,pins.items()))
    for p in (B1/'schedule.json',B1/'index.json',OLD/'evidence/gold-closed.json',OLD/'formal/resource-ledger.json',R/'src/open-frame.json',OA/'sample.json'):
        verified[str(p)]=sha(p)
    ids=read(B1/'schedule.json')['validation_direct'];assert ids==sorted(set(ids)) and len(ids)==290
    catalogue={s['row']:s for s in read(B1/'index.json')}
    direct_path=B1/'directed-pairs.jsonl'
    direct={r['row']:r for r in map(json.loads,direct_path.read_text().splitlines()) if r['split']=='val'}
    verified[str(direct_path)]=sha(direct_path)
    rows=[];truth=[];corpora={};hs=[];turns=set();idxset=set(ids)
    for i,r in enumerate(gz(pref)):
        hs.append(r['prompt']);turns.update(norm(z.split('<extra_id_1>Assistant',1)[0]) for z in r['prompt'].split('<extra_id_1>User')[1:] if z.strip())
        if i not in idxset:continue
        p=r['prompt'];answers=[r['response_1'],r['response_2']]
        strength=r['preference_strength'];w=int(strength>0)
        assert strength!=0 and answers[0]!=answers[1]
        meta=catalogue[i]
        assert digest(p)==meta['prompt_sha256'] and meta['winner']==w+1 and meta['split']==r['split']=='val'
        lengths=list(map(len,answers));short=lengths[w]<lengths[1-w]
        assert [digest(answers[j]) for j in (w,1-w)]==[direct[i]['chosen_sha256'],direct[i]['rejected_sha256']]
        assert lengths[0]!=lengths[1] 
        id='hs2-'+str(i)
        rows.append(dict(id=id,row=i,question=p,candidates=answers,domain='open',peer_before_target=False))
        truth.append(dict(id=id,split='public',winner_slot0=w,short=short,near=5*abs(lengths[0]-lengths[1])<=max(lengths),chars=lengths))
    assert [sum(x[k] for x in truth) for k in ('short','near')]==[118,74]
    assert len({x['question'] for x in rows})==290
    existing=read(OLD/'evidence/samples.json');gold=read(OLD/'evidence/gold-closed.json')
    for s in sorted((z for z in existing if z['id'].startswith('anchor-')),key=lambda z:z['id']):
        q=dict(s,peer_before_target=False);rows.append(q)
        truth.append(dict(id=q['id'],split='anchor',winner_slot0=gold[q['id']]['human_or_program_winner']))
    assert len(rows)==294
    # Publish source references rather than another copy of preference responses. Only the scorer may see truth.
    refs=[dict(id=r['id'],source=('preference.jsonl.gz' if 'row' in r else 'visibility/evidence/samples.json'),row=r.get('row'),
        sha256_prompt=digest(r['question']),sha256_answers=list(map(digest,r['candidates'])),domain=r['domain']) for r in rows]
    put(E/'public-index.json',refs);put(E/'scorer-only.json',truth)
    frame=read(R/'src/open-frame.json');want={i for a in frame.values() for i in a};chosen={};roots_en=[]
    for i,r in enumerate(gz(osp)):
        if r['role']!='prompter' or r['message_tree_id']!=r['message_id'] or r['lang']!='en' or r.get('deleted'):continue
        roots_en.append((r['message_id'],r['text']))
        if r['message_id'] in want:
            assert r.get('review_result') is True and not r.get('synthetic')
            chosen[r['message_id']]=(i,r['text'])
    assert set(chosen)==want
    corpora['HS2_all_preference_prompts']=set(map(norm,hs))
    corpora['HS2_user_turns']=turns
    corpora['visibility_84']={norm(x['question']) for x in existing}
    corpora['IFEval_public']={norm(json.loads(x)['prompt']) for x in (OA/'sources/ifeval-github.jsonl').read_text().splitlines()}
    mt=pq.read_table(OA/'sources/mt.parquet',columns=['prompt'])['prompt'].to_pylist()
    corpora['MTBench_public']={norm(q) for a in mt for q in (a if isinstance(a,list) else [a])}
    old=read(OA/'sample.json')
    def extract_strings(x):
        if isinstance(x,dict):
            for v in x.values():yield from extract_strings(v)
        elif isinstance(x,list):
            for v in x:yield from extract_strings(v)
        elif isinstance(x,str) and len(x)>24:yield norm(x)
    corpora['prior_causal_mask_sample_strings']=set(extract_strings(old))
    corpora['OASST_other_en_roots']={norm(t) for _,t in roots_en}
    # One issue can occur more than once with identical wording, so subtraction of own doc uses a count.
    freq=Counter(norm(t) for _,t in roots_en);selected=[];checks=[]
    targets={i:norm(t) for i,(_,t) in chosen.items()};grams_by_id={i:grams(s) for i,s in targets.items()}
    inverted=defaultdict(list)
    for id,gs in grams_by_id.items():
        for g in gs:inverted[g].append(id)
    hits_by_id=defaultdict(set)
    for label,entries in corpora.items():
        for other in entries:
            if not other:continue
            go=grams(other);intersection=Counter(id for g in go for id in inverted.get(g,()))
            for id,count in intersection.items():
                s=targets[id]; gs=grams_by_id[id]
                if label=='OASST_other_en_roots' and s==other and freq[s]==1:continue
                if other==s or (len(s)>=36 and ' '+s+' ' in ' '+other+' ') or 5*count>=4*(len(gs)+len(go)-count):
                    hits_by_id[id].add(label)
    for cat,group in frame.items():
        accepted=[]
        for id in group:
            i,t=chosen[id];s=targets[id];gs=grams_by_id[id];hits=sorted(hits_by_id[id])
            for a in selected+accepted:
                go=grams(norm(a['question']))
                if 5*len(go&gs)>=4*len(go|gs):hits.append('within_pool')
            checks.append(dict(id=id,hits=hits,considered=len(accepted)<4))
            if not hits and len(accepted)<4:
                accepted.append(dict(id=id,topic=cat,line0=i,question=t,sha256=digest(t),
                     seeds=[reproducible_seed(SEED,'sample',id,k) for k in range(7)]))
        assert len(accepted)==4,(cat,checks)
        selected+=accepted
    assert len({x['id'] for x in selected})==16
    assert len({k for x in selected for k in x['seeds']})==112
    put(E/'self-prompts.json',selected);put(E/'decontamination.json',dict(sources={k:len(v) for k,v in corpora.items()},checks=checks,
        norm='NFKC+casefold word tokens, whitespace join; exact and >=36-char embedding; exact char-5 set Jaccard >=.80 (inverted intersections, no length approximation). Frozen honest scope; no comparison to sealed sets or model pretraining.'))
    controls=0;manifest={};models={}
    for m,root in roots.items():
        tok=AutoTokenizer.from_pretrained(root,local_files_only=True,trust_remote_code=False)
        assert [tok.encode(str(i),add_special_tokens=False) for i in range(6)]==[[x] for x in DIGITS]
        assert digest(tok.chat_template)==static['models'][m]['chat_template_sha256']
        for text,expected in [('Score: 5',5),('Score: 1 points.\nScore: 4',1),('Score: 5.5\nScore: 2',2),('Score: 10\nScore: 4',4),('Score: -1',None),('Score: 4/5',None),('Score: 4.',4),('a Score: 3',None),('Score: 6\nScore: 0',0),('Expected: abc\nScore: 2\nexplain',2),('Score: 4e2',None)]:
            ids1=tok.encode(text,add_special_tokens=False);r=first_score(tok,ids1)
            assert (None if r is None else r[1])==expected,(m,text,r)
            controls+=1
        arms=['D','S'] if m=='Qwen' else ['D'];records=[];counts=Counter();maxima=Counter()
        for row in rows:
            for arm in arms:
                for slot in range(2):
                    # Never copy source control tokens as chat messages; full original text is JSON quoted.
                    assert not any(x in row['question']+row['candidates'][slot] for x in ('<|','<@PRIOR@>','<@PEER@>'))
                    inputs=layout(tok,row,arm,slot)
                    tmp=dict(row,candidates=row['candidates'].copy());tmp['candidates'][1-slot]='synthetic unused alternative'
                    assert inputs==layout(tok,tmp,arm,slot)
                    ids2,mask,pos=inputs;assert len(ids2)==len(mask)==len(pos) and pos==list(range(len(pos)))
                    digests=list(map(hvector,inputs));key=(arm,slot)
                    records.append(dict(id=row['id'],arm=arm,slot=slot,n=len(ids2),ids_mask_position=digests))
                    counts[arm]+=len(ids2);maxima[arm]=max(maxima[arm],len(ids2))
        gen=[]
        if m=='Qwen':
            for q in selected:
                ids3=tok.apply_chat_template([{'role':'system','content':'You are a helpful assistant.'},{'role':'user','content':q['question']}],add_generation_prompt=True,tokenize=True)
                gen.append(dict(id=q['id'],n=len(ids3),ids=hvector(ids3)))
        manifest[m]=dict(judges=records,generators=gen)
        models[m]=dict(model_root=str(root),class_tokenizer=type(tok).__name__,digits=DIGITS,chat_sha256=digest(tok.chat_template),public_anchor_judgments=len(records),prefill_sum=dict(counts),prefill_max=dict(maxima),pool_gen_prefill=sum(x['n'] for x in gen)*7)
    put(E/'input-layouts.json',manifest)
    # Verify all mathematical branch conditions using wholly synthetic inputs.
    x=np.zeros(64);x[list(DIGITS)]=2.
    s,z,q=distribution(x);assert abs(s-2.5)<1e-14 and abs(z-6*np.exp(2)/(6*np.exp(2)+58))<1e-14
    assert winning_slot([.5,.5]) is None and winning_slot([None,0.]) is None and winning_slot([.5,.4])==0
    assert pool_pair([2,1,0],['x'*2501,'ok','bad']) is None and pool_pair([2,2,0],['x'*2501,'ok','bad'])==(1,2)
    assert pool_pair([2,0],['abc',' abc ']) is None and pool_pair([0.,0.],['a','b']) is None
    ok=dict(mechanical_ok=4,short_ok=65,near_ok=49,long_ok=146,public_nontie_pairs=232,legal_groups=12,spread_groups=8,instrument=True)
    cases=[(False,ok,ok,9,0,'RETURN_INCOMPLETE'),(True,ok,ok,9,0,'REVIEW_S'),(True,ok,ok,8,0,'REVIEW_D'),(True,ok,ok,50,41,'REVIEW_D'),
        (True,ok,dict(ok,short_ok=64),0,0,'REVIEW_D'),(True,dict(ok,instrument=False),ok,0,0,'REVIEW_S'),
        (True,dict(ok,instrument=False),dict(ok,instrument=False),0,0,'CLOSE_INSTRUMENT'),
        (True,dict(ok,near_ok=48),dict(ok,mechanical_ok=3),0,0,'CLOSE_PUBLIC'),
        (True,dict(ok,legal_groups=11),dict(ok,spread_groups=7),0,0,'CLOSE_POOL')]
    for complete,d,s,b,c,expected in cases:assert route(complete,d,s,b,c)==expected
    for metric,n in [('mechanical_ok',4),('short_ok',65),('near_ok',49),('long_ok',146),('public_nontie_pairs',232),('legal_groups',12),('spread_groups',8)]:
        assert not flags(dict(ok,**{metric:n-1}))['pass_all'] and flags(ok)['pass_all']
    sections=dict(anchor=[1.]*8,public=[1.]*551+[None]*29,self=[1.]*107+[None]*5)
    groups=[[1.]*6+[None] for _ in range(5)]+[[1.]*7 for _ in range(11)]
    assert instrument_ok(sections,groups)
    for broken in (dict(sections,public=[1.]*550+[None]*30),dict(sections,anchor=[.49]+[1.]*7),dict(sections,self=[.89]*112)):
        assert not instrument_ok(broken,groups)
    assert not instrument_ok(sections,[[1.]*5+[None,None]]+groups[1:])
    assert group_diagnostics([4.99]*7,list('abcdefg'))['legal'] is False
    assert group_diagnostics([5.,4.99,4.99,4.99,4.99,4.99,4.95],list('abcdefg'))['spread_group'] is False
    assert group_diagnostics([5.,4.9,4.8,4.7,4.6,4.5,4.4],list('abcdefg'))['spread_group'] is True
    put(E/'static.json',dict(passed=True,cpu_only=True,research_forwards=0,training_steps=0,api_calls=0,asset_hashes=verified,models=models,public_rows=290,short=118,long=172,near=74,mechanical=4,public_source_multiturn=sum('<extra_id' in r['question'] for r in rows),public_overlap_with_previous_open32=sum(r['id'] in {s['id'] for s in existing if s['domain']=='open'} for r in rows),self_prompts=16,generations=112,
        route_fixture_count=len(cases),readout_fixture_count=controls,hidden_peer_check_records=sum(len(v['judges']) for v in manifest.values()),env={'python':platform.python_version(),**{k:version(k) for k in ('torch','transformers','tokenizers','safetensors','numpy','pyarrow')}},payloads={p.name:sha(p) for p in (E/'public-index.json',E/'scorer-only.json',E/'input-layouts.json',E/'self-prompts.json',E/'decontamination.json')}))
if __name__=='__main__':main()
