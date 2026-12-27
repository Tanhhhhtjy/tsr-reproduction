import gzip,re,sys,statistics,itertools
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from common import norm,turns,read_rows,messages,MODEL,CAP
import pyarrow.parquet as pq
from transformers import AutoTokenizer

def split_dialogue(raw):
    parts=re.split(r'(?:^|\n\n)(Human|Assistant):',raw)
    if parts[0].strip() or len(parts)<5:raise ValueError('header')
    values=[]
    for j,(who,body) in enumerate(zip(parts[1::2],parts[2::2])):
        if who!=('Human','Assistant')[j%2] or not body.strip():raise ValueError('roles')
        values.append(('user' if who=='Human' else 'assistant',body.removeprefix(' ')))
    if values[-1][0]!='assistant':raise ValueError('no answer')
    return values[:-1],values[-1][1]
def serialize(hist):
    return hist[0][1]+''.join('<extra_id_1>'+('Assistant' if r=='assistant' else 'User')+'\n'+s for r,s in hist[1:])
def views(hist):
    # One-turn records compare to public single instructions without role markers.
    full=hist[0][1] if len(hist)==1 else serialize(hist)
    return {norm(full)}|{norm(t) for role,t in hist if role=='user' and len(norm(t))>=36}
def grams(s):
    return {s[i:i+5] for i in range(max(1,len(s)-4))}
def hits(q,r):return 5*len(q&r)>=4*len(q|r)
def prefix(g,frequency):
    return sorted(g,key=lambda x:(frequency[x],x))[:len(g)-(4*len(g)+4)//5+1]
def src_rows(p):
    if str(p).endswith('.gz'):stream=gzip.open(p,'rt')
    else:stream=p.open()
    with stream:return [json.loads(line) for line in stream if line.strip()]

class Reference:
    def __init__(self):
        self.docs=defaultdict(set);self.answers=defaultdict(set);self.files={};self.counts=Counter()
    def reg(self,p):
        self.files[str(p)]=sha(p)
    def prompt(self,s,source):
        if not isinstance(s,str) or not s.strip():return
        self.docs[norm(s)].add(source);self.counts[source+'/prompt']+=1
    def text(self,s,source):
        if isinstance(s,list):
            for x in s:self.text(x,source)
        elif isinstance(s,dict):
            for k in ('content','text','answer','solution','output','response'):
                if k in s:self.text(s[k],source)
        elif isinstance(s,str) and s.strip():
            self.answers[key(norm(s))].add(source);self.counts[source+'/answer']+=1
    def dialogue(self,h,source):
        if not h:return
        for t in views(h):self.prompt(t,source)
        for role,t in h:
            if role=='assistant':self.text(t,source)

def registry():
    R=Reference()
    sys.path.append(str(ENG/'judge-causal-mask-20261122/work'))
    from corpus import collect
    audited={r['name']:r for r in read(B/'audit.json')['corpora']}
    for label,path,h,rows in collect():
        assert audited[label]['sha256']==h and len(rows)==audited[label]['count']
        R.files[path]=h
        for _,t in rows:R.prompt(t,label)
        p=Path(path)
        if label.startswith('TSR/'):
            for row in src_rows(p):
                R.text(row.get('chosen'),label)
                hist=[(x['role'],x['content']) for x in row.get('messages',[]) if x['role'] in ('assistant','user')]
                for role,t in hist:
                    if role=='assistant':R.text(t,label)
                    else:R.prompt(t,label)
                if label.endswith('eft_train.jsonl'):
                    # Separate the material being judged from the annotated judgment.
                    q=row['prompt'];m=re.search(r'<response>(.*?)</response>',q,re.S)
                    if m:R.text(m[1],label)
        elif p.suffix=='.parquet':
            cols=pq.ParquetFile(p).schema_arrow.names
            cols=[v for v in ('chosen','rejected','solution','answer','reference','code') if v in cols]
            for row in pq.read_table(p,columns=cols).to_pylist():
                for v in row.values():R.text(v,label)
        elif label=='AlpacaEval':
            for row in read(p):R.text(row.get('output'),label)
        elif label=='HumanEval':
            for row in src_rows(p):R.text(row.get('canonical_solution'),label)
    for f in ('train.jsonl.gz','validation.jsonl.gz'):
        p=B/'sources'/f;R.reg(p)
        for x in src_rows(p):R.text(x['response'],'HelpSteer2/'+f)
    R.reg(B/'sources/preference.jsonl.gz')
    for row in read_rows():
        R.prompt(row['prompt'],'HelpSteer2')
        try:R.dialogue([(x['role'],x['content']) for x in turns(row['prompt'])],'HelpSteer2')
        except ValueError:pass
        for k in ('response_1','response_2'):R.text(row[k],'HelpSteer2')
    for p in sorted((REBUILD/'run/data').glob('iter[01]/*_judgement.json')):
        R.reg(p)
        for r in read(p):R.prompt(r['prompt'],'TSR rebuilt');R.text(r['responses'],'TSR rebuilt')
    for p in [ENG/'judge-stage1-20261119/formal/holdout.json',ROOT/'analysis/judge-lc-posthoc-20261120/full-rows.json']:
        R.reg(p)
        for r in read(p)['rows']:
            R.prompt(r['prompt'],'TSR judge holdouts');R.text(r['rejected'],'TSR judge holdouts')
            for v in r['candidates']:R.text(v['text'],'TSR judge holdouts')
    # Original archived AlpacaEval outputs and both development chains when locally staged.
    for p in (ROOT/'tsr-reproduction/experiments').rglob('model_outputs.json.gz'):
        R.reg(p)
        with gzip.open(p,'rt') as f:rows=json.load(f)
        for r in rows:R.text(r.get('output'),'AlpacaEval models');R.prompt(r.get('instruction'),'AlpacaEval models')
    cv=read(FORM/'cache-verification.json')
    for i,h in enumerate(cv['receipt_sha256_by_position']):
        p=FORM/'replay'/f'{i:04d}.json';pin(p,h)
        R.text(read(p).get('text'),'B0 replay')
    R.reg(FORM/'cache-verification.json')
    for home in (WORK/'phase3/retention',WORK/'parent-generation/retention',ENG/'judge-calibration-verifiable-20261122/generations'):
        hashes=[]
        for p in sorted(home.rglob('*.json')):
            r=read(p);hashes.append((str(p.relative_to(home)),sha(p)))
            R.text(r.get('text'),'prior generations');R.prompt(r.get('prompt'),'prior generations')
        R.files[str(home)+'/**']=key(canon(hashes))
    for p,columns in [(ENG/'judge-causal-mask-20261122/sample.json',('full','q1','q2')),
        (ENG/'judge-calibration-verifiable-20261122/plan.json',('judged_prompt','orig','aug'))]:
        R.reg(p)
        for r in read(p)['rows']:
            for col in columns:R.prompt(r.get(col),'prior probes')
    c=ROOT/'analysis/judge-seqpair-20261121/protocol.json';R.reg(c)
    for r in read(c)['mechanical_controls']:
        R.prompt(r['question'],'mechanical');R.text([r['A'],r['B']],'mechanical')
    # Legacy official snapshots, collaborator reproductions and early archived generations.
    legacy=ROOT/'tsr-collab-qst137-20261108'
    for p in sorted(legacy.rglob('*')):
        if not re.fullmatch(r'(?:[01]_(?:chosen|rejected|future)_judgement|model_outputs)\.json(?:\.gz)?',p.name):continue
        R.reg(p)
        if p.suffix=='.gz':
            with gzip.open(p,'rt') as f:archive=json.load(f)
        else:archive=read(p)
        label=str(p.relative_to(legacy))
        for r in archive:
            if 'responses' in r:R.text(r['responses'],label);R.prompt(r['prompt'],label)
            else:R.text(r['output'],label);R.prompt(r['instruction'],label)
    for p in sorted((ENG/'judge-calibration-20261121').glob('*-pairs.json')):
        R.reg(p)
        for r in read(p):
            R.prompt(r['prompt'],'old mechanical diagnostic');R.text([r['positive'],r['negative']],'old mechanical diagnostic')
    return R

def main():
    isolate();lock=read(OUT/'checks/history-inputs.json')
    known=read(OUT/'checks/history-hits.json')['files']
    assert all(p.endswith(('INDEPENDENT_VALIDATION_DECISION.md','PLAN.md','DISCUSSION.md','handoff-detailed-v1.md')) or 'judge-handoff-20261122/feishu-export/' in p for p in known)
    progress('cross-corpus contamination audit',next_action='freeze 400 pairs before model readouts')
    R=registry();write(OUT/'checks/reference-corpora.json',dict(files=R.files,counts=dict(R.counts),normalized_prompts=len(R.docs),normalized_responses=len(R.answers)))
    source=OUT/'sources/hh/test.jsonl.gz';raw=src_rows(source);tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
    exclusions=defaultdict(set);table={};by_doc=defaultdict(set);cross=defaultdict(set);logs=[]
    for i,pair in enumerate(raw):
        assert set(pair)=={'chosen','rejected'}
        try:
            ch,a=split_dialogue(pair['chosen']);rh,b=split_dialogue(pair['rejected'])
            if ch!=rh:raise ValueError('different dialogue prefix')
            prompt=serialize(ch);r=dict(prompt=prompt,response_1=a,response_2=b,preference_strength=-1)
            if [(t['role'],t['content']) for t in turns(prompt)]!=[(role,s.strip()) for role,s in ch]:raise ValueError('history encoding')
            if norm(a)==norm(b):raise ValueError('identical answers')
            if any(t in s for t in tok.all_special_tokens for s in (prompt,a,b)):raise ValueError('reserved token')
            if max(len(messages(tok,r,'judge',f)[0])+1 for f in (False,True))>CAP:raise ValueError('over context')
        except ValueError as e:exclusions[i].add(str(e));continue
        table[i]=dict(**r,turn_count=len(ch),pair_hash=key(canon(pair)),texts=[key(norm(a)),key(norm(b))])
        for s in views(ch):by_doc[s].add(i)
        for h in table[i]['texts']:
            for name in R.answers.get(h,()):cross[i].add(name+'/exact answer')
    # Complete >=.8 join using a single common total order and the necessary prefix-sharing property.
    docs=sorted(by_doc);gs=[grams(s) for s in docs];freq=Counter()
    for g in gs:freq.update(g)
    inv=defaultdict(list);par={i:i for i in table}
    def root(i):
        while i!=par[i]:par[i]=par[par[i]];i=par[i]
        return i
    def join(i,j):
        x,y=root(i),root(j);par[max(x,y)]=min(x,y)
    for k,s in enumerate(docs):
        rows=sorted(by_doc[s]);g=gs[k];pre=prefix(g,freq)
        for j in rows[1:]:join(rows[0],j)
        for ix in {idx for x in pre for idx in inv[x]}:
            if 5*min(len(gs[ix]),len(g))>=4*max(len(gs[ix]),len(g)) and hits(gs[ix],g):join(rows[0],min(by_doc[docs[ix]]))
        for x in pre:inv[x].append(k)
    count=Counter()
    for s,names in R.docs.items():
        g=grams(s);pre=prefix(g,freq)
        for k in {idx for x in pre for idx in inv.get(x,())}:
            old=gs[k]
            if 5*min(len(g),len(old))<4*max(len(g),len(old)) or not hits(g,old):continue
            kind='exact prompt/turn' if s==docs[k] else 'near prompt/turn';ids=by_doc[docs[k]]
            count[kind]+=len(ids)
            logs.append(dict(source=list(sorted(names)),source_view_sha256=key(s),hh_view_sha256=key(docs[k]),rows=sorted(ids),intersection=len(g&old),union=len(g|old)))
            for i in ids:cross[i].update(n+'/'+kind for n in names)
    protected={root(i) for i in cross if cross[i]}
    candidates=sorted(table,key=lambda i:(table[i]['pair_hash'],i))
    used=set();answers=set();frame=[]
    for i in candidates:
        r=table[i];group=root(i)
        if group in protected:exclusions[i].add('protected component');continue
        if group in used:exclusions[i].add('within test dialogue/turn cluster');continue
        if answers.intersection(r['texts']):exclusions[i].add('within test repeated answer');continue
        used.add(group);answers.update(r['texts']);frame.append(i)
    write(OUT/'checks/decontamination.json',dict(raw=len(raw),parsed=len(table),eligible=len(frame),removed={i:sorted(v) for i,v in exclusions.items()},
       counts=dict(Counter(z for v in exclusions.values() for z in v)),protected_components=len(protected),direct_overlap={i:sorted(v) for i,v in cross.items() if v},
       near_edges=logs,all_frame_ids=frame,normalization='NFKC/casefold/whitespace; full native serialization and user turns >=36 chars (single-prompt full regardless of length); character 5-gram Jaccard >=4/5, exact normalized answer hashes; protected connected components first',
       residual='lexically dissimilar paraphrases and undocumented upstream pretraining cannot be ruled out',source_sha256=sha(source),reference_manifest=sha(OUT/'checks/reference-corpora.json')))
    if len(frame)<400:raise RuntimeError('eligible frame below 400')
    ids=frame[:400];first=set(sorted(ids,key=lambda i:key('winner-slot/'+table[i]['pair_hash']))[:200])
    selected=[]
    for i in ids:
        r=table[i];a,b=r['response_1'],r['response_2'];winner=1 if i in first else 2
        aa,bb=(a,b) if winner==1 else (b,a)
        selected.append(dict(row=i,pair_hash=r['pair_hash'],prompt=r['prompt'],response_1=aa,response_2=bb,
            winner=winner,lengths=[len(aa),len(bb)],winner_length='short' if len(a)<len(b) else 'long' if len(a)>len(b) else 'equal',
            turns=r['turn_count'],prompt_sha256=key(r['prompt']),response_sha256=[key(aa),key(bb)]))
    bins=Counter(r['winner_length'] for r in selected)
    assert len(set(r['prompt_sha256'] for r in selected))==400 and sum(r['winner']==1 for r in selected)==200
    freeze(OUT/'holdout.json',dict(dataset='Anthropic/hh-rlhf/helpful-base/test',source_sha256=sha(source),rows=selected,selection='First 400 eligible rows in SHA256(sorted canonical chosen/rejected JSON) order, no length resampling. Independent winner-slot hash balances 200:200.',length_counts=dict(bins)))
    freeze(OUT/'checks/sample.json',dict(passed=bool(bins['short'] and bins['long']),n=400,length_counts=dict(bins),slot_counts=[200,200],
      single=sum(r['turns']==1 for r in selected),multi=sum(r['turns']>1 for r in selected),source_rows=len(raw),eligible=len(frame),
      frame_sha256=sha(OUT/'checks/decontamination.json'),sample_sha256=sha(OUT/'holdout.json'),previous_use='No HH judgments or HH performance entered recorded downstream training, feature, threshold or checkpoint selection; conceptual references, code vendor examples, and known benchmark subsets checked separately.',
      backup='SHP not selected: priority-1 source qualified',protocol_sha256=sha(DEC),new_model_directions=0))
if __name__=='__main__':main()
