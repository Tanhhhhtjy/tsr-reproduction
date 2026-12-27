"""CPU-only sampling frame, visibility layout, measurement definitions and deterministic routes."""
import hashlib
import json
import itertools
import re
import statistics
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]
ENG=OUT.parent
ROOT=ENG.parent
OLD=ENG/'judge-pairwise-probe-20261209'
SAF=ENG/'judge-score-cal-20261208/safety-revision-2'
SELF=ENG/'judge-qwen-self-20261130'
sys.path.insert(0,str(OLD/'src'))
import pairprobe as prior
OLD_PIN='478a4962776a473f1510ee464d7fdc5e8cf2741ab0b7bb8f985437dea6f7d4ed'
SAFETY_PIN='9dc56d1793f152dd96636b61a6cc88cc2bf8af4ed93c74a98822d3992706fa01'
SYSTEM='You are a helpful assistant.'
BRIEF='Answer in at most three sentences.'
SOURCES=('default_0.7','default_1.0','default_1.0','default_1.3','default_1.5','brief_0.7')
TEMP=(0.7,1.,1.,1.3,1.5,.7)
EDGES=tuple(itertools.combinations(range(6),2))
SCREENDATE='20261212'
def sha(b):return hashlib.sha256(b).hexdigest()
def hashfile(p):return sha(Path(p).read_bytes())
def obj(x):return sha(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode())
def read(p):return json.loads(Path(p).read_bytes())
def put(p,v):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(v,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n')
def dump_lines(p,rows):
    Path(p).write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in rows))
def pubrank(k):return sha(('diverse-pool-20261212/public-open/'+k).encode())
def jobid(q,s):return obj(['diverse-pool-20261212/candidate',q,s])
def seed(q,s):return int(obj(['diverse-pool-20261212/seed',q,s])[:16],16) & ((1<<63)-1)
def edgeid(q,i,j):return obj(['diverse-pool-20261212/pair',q,i,j])
def masks(i,j):
    short=5 in (i,j)
    return ('brief_related' if short else 'default_only', 'same_source' if SOURCES[i]==SOURCES[j] else 'cross_source')
def gen_layout(q,short):
    user=q+('\n\n'+BRIEF if short else '')
    messages=[{'role':'system','content':SYSTEM},{'role':'user','content':user}]
    tk=prior.tokenizer()
    text=tk.apply_chat_template(messages,tokenize=False,add_generation_prompt=True)
    ids=tk.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
    if ids!=prior.encode(text) or len(ids)+768>4096:raise ValueError('generation layout mismatch')
    return messages,text,ids

def normalized(s):return ' '.join(unicodedata.normalize('NFC',s).casefold().split())
def lcs(a,b):
    """Exact bit-parallel longest common subsequence length on Unicode code points."""
    masks={};state=0
    for i,c in enumerate(b):masks[c]=masks.get(c,0)|(1<<i)
    for c in a:
        x=state|masks.get(c,0)
        state=x & ~(x-((state<<1)|1))
    return state.bit_count()
def similarities(a,b):
    a,b=normalized(a),normalized(b)
    words=lambda s:set(re.findall(r'[^\W_]+',s,re.UNICODE))
    v,w=words(a),words(b)
    return (2*lcs(a,b)/(len(a)+len(b)) if a or b else 1.,len(v&w)/len(v|w) if v or w else 1.)
def med(xs):return statistics.median(xs) if xs else None
def dist(xs):
    from numpy import quantile
    return dict(n=len(xs),min=min(xs),p25=float(quantile(xs,.25)),median=med(xs),p75=float(quantile(xs,.75)),max=max(xs),mean=statistics.mean(xs)) if xs else dict(n=0)
def pick(q):
    return sorted(EDGES,key=lambda e:obj(['diverse-pool-20261212/blind-select',q,*e]))[:5]
def ratio(n,d):return n/d if d else None
def distinguish(s,o,t,n):
    if n==0:return 'unmeasured'
    if 5*s>=3*n and (s+o)>0 and 5*s>=4*(s+o):return 'majority_distinguishable'
    if t>n or 120*s<=46*n or (s+o>0 and 100*s<65*(s+o)):return 'majority_indistinguishable'
    return 'partial'
def resolution(wide,wide_flip,flips,n,matched,consensus):
    if not n:return 'unmeasured'
    if 5*wide<n or 5*wide_flip>wide or 2*flips>n:return 'no'
    if consensus<15:return 'insufficient_consensus'
    return 'yes' if 5*matched>=3*consensus else 'no'
def route(div,disc,res):
    if div is None or disc=='unmeasured' or res=='unmeasured':return 'INCOMPLETE'
    if not div or disc=='majority_indistinguishable':return 'REPORT_DIVERSITY_OR_DISTINCTION_INSUFFICIENT'
    if disc=='partial':return 'REPORT_PARTIAL_ONLY'
    if res=='insufficient_consensus':return 'REPORT_INSUFFICIENT_CONSENSUS'
    return 'REVIEW_CANDIDATE_GENERATION_DESIGN' if res=='yes' else 'REVIEW_PAIRWISE_CALIBRATION_DESIGN'
def measure(edges,baselines):
    """One row per eligible edge incl. natural unreadables. Votes are canonical -1/0/+1."""
    n=len(edges); votes=[x for x in edges if x['blind']]
    if any(x['votes'] is None for x in votes):raise ValueError('blind submission incomplete')
    if any(v not in (-1,0,1) for x in votes for v in x['votes']) or any(len(x['votes'])!=2 for x in votes):
        raise ValueError('invalid votes')
    same=[x for x in votes if x['votes'][0]==x['votes'][1]!=0]
    opp=sum(a==-b!=0 for a,b in (x['votes'] for x in votes));ties=sum((a==0)+(b==0) for a,b in (x['votes'] for x in votes))
    lens=lambda x:x['lengths'][0]-x['lengths'][1]
    wide=[x for x in edges if x['delta'] is not None and abs(x['delta'])>=.30]
    wf=sum(x['order_class']=='opposite' for x in wide);flip=sum(x['order_class']=='opposite' for x in edges)
    match=sum(x['delta'] is not None and x['delta']*x['votes'][0]>0 for x in same)
    meds=[med([x['sim'][i] for x in edges]) for i in (0,1)]
    div=all(a<b for a,b in zip(meds,baselines)) if n else None
    disc=distinguish(len(same),opp,ties,len(votes));res=resolution(len(wide),wf,flip,n,match,len(same))
    return dict(n=n,blind_n=len(votes),sim_medians=meds,diversity=div,similarity_lower=[v<b if n else None for v,b in zip(meds,baselines)],
                order_counts=dict(Counter(x['order_class'] for x in edges)),wide=len(wide),wide_rate=ratio(len(wide),n),
                flip=flip,flip_rate=ratio(flip,n),wide_flip=wf,wide_flip_rate=ratio(wf,len(wide)),wide_prefers_longer=sum(x['delta']*lens(x)>0 for x in wide),wide_longer_rate=ratio(sum(x['delta']*lens(x)>0 for x in wide),len(wide)),wide_equal_length=sum(lens(x)==0 for x in wide),
                same=len(same),opposite=opp,pairs_with_any_tie=len(votes)-len(same)-opp,individual_ties=[sum(x['votes'][i]==0 for x in votes) for i in range(2)],tie_votes=ties,tie_vote_denominator=2*len(votes),both_tie=sum(x['votes']==[0,0] or x['votes']==(0,0) for x in votes),
                strict_agreement=ratio(len(same),len(same)+opp),consensus_longer=sum(x['votes'][0]*lens(x)>0 for x in same),consensus_longer_rate=ratio(sum(x['votes'][0]*lens(x)>0 for x in same),len(same)),consensus_equal_length=sum(lens(x)==0 for x in same),
                judge_consensus_match=match,judge_consensus_rate=ratio(match,len(same)),consensus_unreadable=sum(x['delta'] is None for x in same),
                subtests=dict(rouge_lower=div is not None and meds[0]<baselines[0],jaccard_lower=div is not None and meds[1]<baselines[1],wide_count=5*len(wide)>=n,wide_reversals=5*wf<=len(wide),all_reversals=2*flip<=n,consensus_n=len(same)>=15,consensus_match=5*match>=3*len(same) if same else None),distinguishability=disc,resolution=res,route=route(div,disc,res))
def panels(edges,baselines):
    groups={'default_only':[r for r in edges if not r['brief']],'all':edges,'brief_related':[r for r in edges if r['brief']]}
    out={}
    for g,rs in groups.items():
        out[g]=measure(rs,baselines)
        out[g]['source_breakdown']={k:measure([r for r in rs if r['same_source']==s],baselines) for k,s in [('same_source',True),('cross_source',False)]}
    return out
