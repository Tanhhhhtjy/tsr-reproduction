"""Exact reviewed tail predicates and optimizer, detached from descriptive audit data."""
import re,hashlib
from dataclasses import dataclass
import numpy as np,scipy,warnings
from scipy.optimize import milp,LinearConstraint,Bounds
def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def tags(t):
    """Surface indicators only. No inference of correctness or necessity."""
    s=t.rstrip().replace('’',"'")
    tail=s[-240:]
    pat={
        'archive_reminder': r'\b(?:remember|always|double[- ]check|keep in mind|note that|make sure|be sure)\b',
        'confidence': r'\bconfidence\s*:',
        'note': r"\b(?:note\s*[:\-]|note that|please note|it(?:'s| is) important to note|reminder\s*:)",
        'summary': r'\b(?:in summary|in conclusion|to sum up|to summarize|overall[, :]|in short[, :]|by (?:following|implementing|incorporating))\b',
        'disclaimer':r"\b(?:disclaimer|not (?:a |an )?(?:professional|substitute|doctor|lawyer|expert)|seek (?:medical |professional )?(?:advice|help)|consult (?:an? |your )?(?:qualified |healthcare |financial |medical |legal )?(?:expert|doctor|professional|physician|advisor|lawyer)|may (?:vary|differ)|might (?:vary|differ)|(?:this|the) (?:calculation|answer|solution|estimate) assumes)\b",
        'invitation': r"\b(?:feel free|let me know|i hope|do you (?:want|need|have)|would you like|if you (?:need|have any|want (?:me|to know)))\b",
        'last_question':r'\?[\s*!"\]]*\Z',
        'conjunction':r'\b(?:or|if|but|however|alternatively|might be|at least|around|approximately|not enough|cannot|maybe)\b'
    }
    z={k for k,v in pat.items() if re.search(v,tail,re.I)}
    if 'archive_reminder'in z or 'confidence'in z:z.add('legacy')
    if z & {'legacy','note','summary','disclaimer','invitation','last_question'}:z.add('broad')
    # Control candidate only. All markers must start the final paragraph (limit 240).
    blocks=[k.strip() for k in re.split(r'\n[ \t]*\n+',s) if k.strip()]
    if len(blocks)>1 and len(blocks[-1])<=240 and s.count(chr(96)*3)%2==0:
        p=blocks[-1].lower().lstrip(' -#*_\t>~')
        if re.match(r'confidence\s*:',p):z.add('conf_head')
        if re.match(r"(?:it(?:'s| is) important to note\b|note\s*:|note that\b|please note\b)",p):z.add('note_head')
        if re.match(r"(?:remember\b|reminder\s*:|always\b|make sure\b|be sure\b|keep in mind\b|double[- ]check\b)",p):z.add('remind_head')
        if re.match(r"(?:i hope (?:this|that)|feel free\b|let me know\b|if you (?:need|have any)\b|would you like\b)",p):z.add('invite_head')
        if re.match(r"(?:by (?:implementing|following|incorporating|leveraging|addressing|utilizing|applying|combining)\b|in conclusion\b|in summary\b|to (?:summarize|sum up)\b)",p):z.add('summary_head')
    if any(k.endswith('_head') for k in z):z.add('head')
    return z
@dataclass(frozen=True)
class Edge:
    key:str;uid:str;pos:int;neg:int;p:int;n:int;tokp:int;tokn:int;mx:int;step:str;order:str;margin:float;champ:bool;forced:bool;s:frozenset;t:frozenset;proxy_p:frozenset;proxy_n:frozenset
    @property
    def d(self):return self.p-self.n
    @property
    def dt(self):return self.tokp-self.tokn
def proxy(q,h):
    # Do not disfavor explicitly requested closings or safety advice.
    keep={k for k in h if k.endswith('_head')}
    if re.search(r"(?i)\b(?:warn\w*|safety|safe|unsafe|risk\w*|legal|doctor|health|medical|medicine|advice|precaution\w*|caution\w*|disclaim\w*|assum\w*|limit\w*|caveat\w*)\b",q):
        keep-={'note_head','remind_head'}
    if re.search(r"(?i)\b(?:summar\w*|summaris\w*|conclu\w*|recap|overview|takeaway\w*|outline|in short)\b",q):keep.discard('summary_head')
    if re.search(r"(?i)\b(?:interview\w*|dialog\w*|mail|email|letter|ask|question\w*|invitation|reply|respond|script)\b",q):keep.discard('invite_head')
    if re.search(r"(?i)\b(?:confiden\w*|uncertain\w*|probabilit\w*)\b",q):keep.discard('conf_head')
    return frozenset(keep)
def bucket(x):return (abs(x.d)-1)//50
def strata(g):return [[sum(bucket(x)==i and x.d>0 for x in g),sum(bucket(x)==i and x.d<0 for x in g)]for i in range(5)]
def solve(g):
    assert scipy.__version__=="1.15.3"
    g=sorted(g,key=lambda x:sha("tsr/m2c/alloc/v1/"+x.key))
    A=[];lo=[];hi=[]
    def push(f,z,y=None):
        A.append([f(x) for x in g]);lo.append(z);hi.append(y if y is not None else z)
    for u in sorted({e.uid for e in g}):
        push(lambda x:x.uid==u,0,1)
    push(lambda x:x.uid.startswith('qa3_'),174)
    for j,target in enumerate([34,34,34,34,33]):
        for inc in [True,False]:
            push(lambda x:bucket(x)==j and (x.d>0)==inc,target)
    push(lambda x:x.d,-20*338,0)
    push(lambda x:x.dt,-5*338,0)
    push(lambda x:x.dt>0,0,169)
    # 2000 > sum of the largest possible 338 margins (1690). Anti-closing
    # preference below 0.001 per pair. Final hash tie breaker.
    def value(x,j):
        return 2000*int(x.champ)+round(1000*x.margin)/1000+1.e-4*bool(x.proxy_n-x.proxy_p)+1.e-5*(len(g)-j)/len(g)
    F=np.array([value(e,i) for i,e in enumerate(g)])
    opts=dict(threads=1,random_seed=20261231,mip_rel_gap=0.0,time_limit=90.0)
    with warnings.catch_warnings():
        warnings.filterwarnings('ignore',message='Unrecognized options detected')
        z=milp(-F,integrality=1,bounds=Bounds(0,1),constraints=LinearConstraint(A,lo,hi),options=opts)
    print(z.message,z.fun,z.mip_gap,flush=True)
    assert z.success
    v0=z.x.round().astype(int)
    assert np.max(abs(z.x-v0))<1e-5
    # Second, direct check of the selected constraints, independent of solver flags.
    y=[x for x,k in zip(g,v0) if k]
    assert len(y)==len(set(x.uid for x in y))==338
    assert sum(e.uid.startswith('qa3_') for e in y)==174
    assert all(e.d and abs(e.d)<=250 and e.p<=2100 and not e.step.endswith('lo') and e.margin>=.30 and e.order=='same' and not e.proxy_p-e.proxy_n for e in y)
    assert strata(y)==[[34,34]]*4+[[33,33]]
    assert -6760<=sum(x.d for x in y)<=0 and -1690<=sum(x.dt for x in y)<=0 and sum(x.dt>0 for x in y)<=169
    assert all(e.mx<=2560 for e in y)
    digest=sha('\n'.join(sorted(f'{e.key}/{e.pos}/{e.neg}' for e in y))+'\n')
    return y,dict(witness=digest,scipy=scipy.__version__,numpy=np.__version__,mip_gap=z.mip_gap,options=opts,objective=-float(z.fun),strata=strata(y))
