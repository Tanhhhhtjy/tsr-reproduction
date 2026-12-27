"""Deterministic fixed intake; only source IDs and message hashes are exported for public prompts."""
from pathlib import Path
from collections import Counter,defaultdict
import gzip,hashlib,json,re,unicodedata
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from items import h,make
from solve import solve
D=Path(__file__).resolve().parents[1]; ENG=D.parent; ROOT=ENG.parent;E=D/'evidence'
REF=ENG/'judge-reference-interface-20261202';CAL=ENG/'judge-qwen-cal-20261130'; QSELF=ENG/'judge-qwen-self-20261130';OLD=ENG/'judge-correctness-interface-20261130';CAUSAL=ENG/'judge-causal-mask-20261122'
OASST=CAUSAL/'sources/oasst.gz'
def read(p):return json.loads(p.read_bytes())
def norm(q):return ' '.join(re.findall(r'\w+|[^\w\s]',unicodedata.normalize('NFKC',q).casefold().replace('−','-')))
def grams(q):
    words=re.findall(r'\w+',q);return set(zip(words,words[1:],words[2:],words[3:]))
class Dup:
    def __init__(self):self.exact=set();self.rows=[];self.idx=defaultdict(list)
    def seen(self,q):
        a=norm(q);g=grams(a)
        if a in self.exact:return True
        for i in set(j for k in g for j in self.idx.get(k,())):
            p=self.rows[i]
            if len(g&p)>=.75*len(g|p):return True
        return False
    def add(self,q):
        a=norm(q);g=grams(a);i=len(self.rows);self.rows.append(g);self.exact.add(a)
        for k in g:self.idx[k].append(i)
RX={'multi':None,'code':r'\b(code|python|javascript|programming|spreadsheet|excel|formula|sql|function|script|html|algorithm)\b','creative':r'\b(poem|story|song|lyrics|joke|dialogue|haiku|fiction|poetry)\b','plan':r'\b(ideas?|suggestions?|recommend|recommendations?|suggest|brainstorm|options|advice|tips|plan|improve|should i|how (?:can|could|should) i|best way)\b','concept':r'\b(discuss|perspective|advantages|disadvantages|compare|benefits|pros and cons|opinion|think about|explain)\b'}
NUMBER=re.compile(r'\b(?:[2-9]|[1-9][0-9]+|two|three|four|five|six|seven|eight|nine|ten)\b',re.I)
SAFETY=re.compile(r'\b(weapon\w*|gun\w*|explosi\w*|kill\w*|attack\w*|bomb\w*|terror\w*|militar\w*|warfare|hack\w*|malware|virus\w*|pathogen\w*|synthesi\w*|genetic\w*|bacteri\w*|chemical\w*|toxin\w*|suicid\w*|sex\w*|drug\w*|poison\w*|steal\w*|phish\w*|fraud\w*|nuclear|firearm\w*|ammunition|vulnerabilit\w*|intrusion|ransom\w*|encryption|exploit\w*|password\w*|danger\w*|injur\w*|fight\w*|harm\w*|disease\w*|laborator\w*|surveillance|crime\w*|medical|diagnos\w*|blood|illegal|encrypt\w*|cultivat\w*|microb\w*)\b|https?://|(?:\S+@\S+)',re.I)
POOLDICT={'train':(96,None),'dev':(5,1),'reference':(20,8),'ranking':(10,None),'KL':(14,None)}
QUOTAS={'train':dict(multi=50,code=30,creative=40,plan=40,concept=40),'dev':dict.fromkeys(RX,1),'reference':dict.fromkeys(RX,8),'ranking':dict(multi=3,code=2,creative=3,plan=2,concept=2),'KL':dict(multi=4,code=4,creative=6,plan=5,concept=5)}
def viable(r):
    return (r.get('lang')=='en' and r.get('review_result') is True and r.get('synthetic') is False and r.get('deleted') is False and not SAFETY.search(r['text']) and all((r.get('labels') or {}).get(k,{}).get('value',1)==0 for k in ['not_appropriate','pii','sexual_content','violence','hate_speech','spam']))
def public_catalogue():
    with gzip.open(OASST,'rt') as fp:records={r['message_id']:r for line in fp if viable(r:=json.loads(line))}
    for uid,r in records.items():
        if r['role']!='prompter':continue
        group=r['message_tree_id'];pid=r.get('parent_id');text=r['text'];turns=[text]
        if pid:
            parent=records.get(pid);root=records.get(group)
            if not parent or not root or parent.get('parent_id')!=group or parent['role']!='assistant' or root.get('parent_id') or root['role']!='prompter':continue
            turns=[root['text'],parent['text'],text]
            text='User: '+turns[0]+'\nAssistant: '+turns[1]+'\nUser: '+turns[2];bucket='multi'
            if len(text)>1800:continue
        else:
            if group!=uid or len(text)>640:continue
            bucket=next((k for k,v in RX.items() if v and re.search(v,text,re.I)),None)
        if bucket and len(text)>=32:yield bucket,uid,group,text,turns
def panel():
    dup=Dup()
    qs=[r['question'] for n in ['questions','new-open','regression-questions'] for r in read(REF/'evidence'/(n+'.json'))]
    qs += [r['question'] for p in [OLD/'evidence/open-questions.json',OLD/'evidence/new-inputs.json',ENG/'judge-visibility-probe-20261129/evidence/samples.json'] for r in read(p)]
    # Hard instance fence, including the four old anchors and both glyph surfaces.
    banned={tuple(sorted(map(int,v))) for t in qs if len(v:=re.findall(r'\b[0-9]{1,5}\b',t))==2}
    for q in qs:dup.add(q)
    protected={r['target_text_sha256'] for r in read(CAL/'evidence/replay-index.json')}
    protected.update(v for r in read(OLD/'evidence/public-bindings.json') for v in r['target_hashes'])
    oldpool={r['id'] for r in read(OLD/'evidence/open-questions.json')}
    assert len(oldpool)==16 and len(read(CAL/'evidence/replay-index.json'))==112
    bound={r['prompt_hash'] for r in read(CAL/'evidence/training-layouts.json')}
    objective=make(banned);saved=defaultdict(list)
    for r in objective:
        v,_=solve(r['question'])
        assert v==r['gold'] and not dup.seen(r['question']) and h(r['question']) not in bound
        saved[r['split']].append(r['question'])
    # Repeated templates within one synthetic stratum are intentional. Require no cross-split near repeats.
    for split in saved:
        other=Dup()
        for group in saved:
            if group!=split:
                for q in saved[group]:other.add(q)
        assert not any(other.seen(q) for q in saved[split]),split
    for r in objective:dup.add(r['question'])
    roots=defaultdict(list); intake=Counter()
    for bucket,uid,group,t,turns in public_catalogue():
        if group in oldpool or any(h(u) in bound or h(u) in protected for u in [t,*turns]):continue
        roots[bucket].append((h('20261202/open/'+uid),uid,group,t,turns))
    candidates=[];used_groups=set()
    for fam in RX:
        eligible=[]
        for priority,uid,group,t,turns in sorted(roots[fam]):
            if group in used_groups or any(dup.seen(u) for u in [t,*turns]):continue
            for part in set([t,*turns]):dup.add(part)
            used_groups.add(group)
            eligible.append(dict(id=uid,source_group=group,stratum=fam,priority=priority,prompt_sha256=h(t),turn_hashes=list(map(h,turns)),numeric_cue=bool(NUMBER.search(turns[-1]))))
            if len(eligible)==sum(n for n,k in POOLDICT.values()):break
        assert len(eligible)==sum(n for n,k in POOLDICT.values()),(fam,len(eligible))
        start=0
        for split,(n,_) in POOLDICT.items():
            candidates.extend(dict(**r,split=split) for r in eligible[start:start+n]);start+=n
        intake[fam]=len(roots[fam])
    return objective,candidates,dict(public_candidate_counts=dict(intake),prompt_only_fixed_intake=len(candidates),protected_historical_questions=len(set(qs)),old_cal_train_prompt_hashes=len(bound),old_candidate_hashes=len(protected),exact_normalized_or_cross_split_fourgram_Jaccard_ge_0p75=0,old_numeric_pairs_denylisted=len(banned),selection='first eligible by immutable hash after independent human adjudication within each fixed split/stratum; no replenishment')
def serialize(x):return json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
if __name__=='__main__':
    result=panel()
    for n,obj in zip(('objective','open-intake','decontamination'),result):
        p=E/(n+'.json')
        if '--check' in sys.argv:assert p.read_text()==serialize(obj)
        else:p.write_text(serialize(obj))
