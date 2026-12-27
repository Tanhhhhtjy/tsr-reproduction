"""Exact and normalized exposure checks only; no sealed banks or model loading."""
import sys,gzip,unicodedata,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
def normalized(t):return hashstr(' '.join(unicodedata.normalize('NFKC',t).casefold().split()))
blocks=load(SINGLE/'amended/audit/masked-schedule.json')
train={x['row'] for b in blocks for x in b['pairs'] if x['mask']}
pub={int(i[4:]) for i in load(A/'inputs/ids.json') if i.startswith('hs2-')}
groups=load(SELF/'evidence/self-prompts.json')
sets={s:{k:set() for k in ('q','text','q_text','pair')} for s in ('train','public','self')}
def add(s,q,answers):
    v=sets[s];p=normalized(q);ts=[normalized(t) for t in answers];v['q'].add(p);v['text'].update(ts);v['q_text'].update((p,z) for z in ts);v['pair'].add((p,*sorted(ts)))
with gzip.open(B/'sources/preference.jsonl.gz','rt') as f:
    for i,b in enumerate(f):
        if i in train or i in pub:
            x=json.loads(b);add('train' if i in train else 'public',x['prompt'],[x['response_1'],x['response_2']])
for g in groups:
    raw=load(A/'raw/Qwen/unique'/g['id']/'generation/receipt.json')
    add('self',g['question'],[x['text'] for x in raw['slots']])
pairs={}
for s,t in (('train','public'),('train','self'),('public','self')):
    pairs[s+'_'+t]={k:len(sets[s][k]&sets[t][k]) for k in ('q','text','q_text')}
pairs['train_public']['exact_normalized_triples']=len(sets['train']['pair']&sets['public']['pair'])
put(E/'split-check.json',dict(normalization='NFKC casefold whitespace collapse; set counts',overlaps=pairs,replay_pool_identical_slots=112,near_duplicate_and_pretraining_independence_tested=False))
