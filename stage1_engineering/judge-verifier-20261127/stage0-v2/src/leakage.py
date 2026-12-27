"""Fixed candidate-only sparse logistic model. One evaluation unit per independent original pair."""
import hashlib,re,json,string,zlib,itertools
from functools import lru_cache
from collections import Counter,defaultdict
import numpy as np
from scipy import sparse
from scipy.optimize import minimize
from spec import *
D=32768
@lru_cache(maxsize=200000)
def bucket(s):return zlib.crc32(s.encode())%D
def levenshtein(a,b):
    if not a:return len(b)
    mask=(1<<len(a))-1;top=1<<(len(a)-1);pv=mask;mv=0;dist=len(a);peq=defaultdict(int)
    for i,c in enumerate(a):peq[c]|=1<<i
    for c in b:
        eq=peq[c];xv=eq|mv;xh=(((eq&pv)+pv)^pv)|eq;ph=mv|~(xh|pv);mh=pv&xh
        dist+=int(bool(ph&top))-int(bool(mh&top));ph=((ph<<1)|1)&mask;mh=(mh<<1)&mask;pv=(mh|~(xv|ph))&mask;mv=ph&xv
    return dist
def features(s):
    t=s.casefold();tokens=re.findall(r"\w+|[^\s\w]",t);ng=Counter()
    def add(k):ng[bucket(k)]+=1
    for n in (1,2):
        for i in range(len(tokens)-n+1):add('W'+str(n)+':'+str(tokens[i:i+n]))
    for n in (2,3,4):
        for i in range(len(t)-n+1):add('C'+str(n)+':'+t[i:i+n])
    nums=re.findall(r'-?\d+(?:\.\d+)?',s);precisions=[len(x.split('.')[1]) if '.' in x else 0 for x in nums]
    scalars={'chars':len(s),'words':len(s.split()),'lines':s.count('\n')+1,'punctuation':sum(c in string.punctuation for c in s),
             'uppercase':sum(c.isupper() for c in s),'digits':sum(c.isdigit() for c in s),'numbers':len(nums),
             'decimal_places':sum(precisions),'max_precision':max(precisions,default=0),'json_keys':0,'json_strings':0,
             'json_integers':0,'json_booleans':0,'polite_terms':len(re.findall(r'\b(thank you|thanks|happy|please)\b',t))}
    for name,p in [('colon',':'),('period','.'),('quote','"'),('hyphen','-'),('space',' ')]:scalars[name]=s.count(p)
    def walk(v,path):
        if isinstance(v,dict):
            scalars['json_keys']+=len(v)
            for k,w in v.items():add('key:'+k);walk(w,path+'/'+k)
        elif isinstance(v,list):
            for w in v:walk(w,path+'[]')
        else:
            typ=type(v).__name__;add('json-type:'+path+':'+typ);add('json-value:'+canonical(v));add('json-kv:'+path+'='+canonical(v))
            if typ in ('str','int','bool'):scalars[{'str':'json_strings','int':'json_integers','bool':'json_booleans'}[typ]]+=1
    if s.startswith('{'):walk(json.loads(s),'$')
    denom=sum(x*x for x in ng.values())**.5
    return {k:v/denom for k,v in ng.items()},scalars
def main():
    assert [levenshtein(a,b) for a,b in [('kitten','sitting'),('a',''),('Sunday','Saturday'),('ab','ba')]]==[3,1,3,2]
    rows=[];meta=[];y=[];raw=[];folds=[];outrows=[];groups=defaultdict(list)
    for split in ('train','holdout'):
        with (OUT/'raw'/f'{split}.jsonl').open() as f:
            for r in map(json.loads,f):
                a,b=r['answers'];fa,sa=features(a);fb,sb=features(b);dist=levenshtein(a,b)/max(len(a),len(b))
                vec=Counter(fa);vec.subtract(fb);single={k:sa[k]-sb[k] for k in sa}
                for j,k in enumerate(sa):
                    value=single[k]/max(1,sa[k],sb[k])
                    vec[D+2*j]=value;vec[D+2*j+1]=value*dist
                row=sparse.csr_matrix(([v for v in vec.values()],([0]*len(vec),list(vec))),shape=(1,D+2*len(sa)))
                rows.append(row);raw.append(single);y.append(1 if r['winner']==0 else -1);folds.append(-1)
                meta.append([r['id'],split,r['family'],r['structure']])
                if split=='train':groups[(r['structure'],)].append(len(rows)-1)
    for ids in groups.values():
        ids.sort(key=lambda i:stable('fold',meta[i][0]))
        for j,i in enumerate(ids):folds[i]=j%5
    X=sparse.vstack(rows,format='csr');Y=np.array(y);F=np.array(folds);pred=np.zeros(len(Y))
    def fit_predict(tr,te):
        xx=X[tr];yy=Y[tr]
        def obj(w):
            from scipy.special import expit
            z=yy*(xx@w);return np.logaddexp(0,-z).sum()+.5*(w@w),w-xx.T@(yy*expit(-z))
        fit=minimize(obj,np.zeros(X.shape[1]),jac=True,method='L-BFGS-B',options={'maxiter':300,'ftol':1e-9,'gtol':1e-5})
        assert fit.success,fit.message
        pred[te]=X[te]@fit.x
        return dict(train=int(sum(tr)),test=int(sum(te)),iterations=int(fit.nit),optimizer_message=str(fit.message))
    details=[fit_predict((F>=0)&(F!=i),F==i) for i in range(5)]
    final=fit_predict(F>=0,F<0)
    def accuracy(val,labels):return float(np.mean((1+np.sign(val)*labels)/2))
    stats={}
    for name,ix in [('all',np.ones(len(F),bool)),('train_oof',F>=0),('held_transfer',F<0)]+[(v,np.array([m[2]==v for m in meta])) for v in ('arithmetic','json','text')]:
        ss={k:accuracy(np.array([r[k] for r in raw])[ix],Y[ix]) for k in raw[0]};ss['always_A']=float(np.mean(Y[ix]==1))
        stats[name]=dict(n=int(sum(ix)),classifier=accuracy(pred[ix],Y[ix]),single=ss,max_single_deviation=max(abs(v-.5) for v in ss.values()))
    write('checks/anti-template.json',dict(passed=all(stats[s]['classifier']<=.55 and stats[s]['max_single_deviation']<=.03 for s in ('all','train_oof')),
        heldout_descriptive=stats['held_transfer'],metrics=stats,folds=details,transfer_fit=final,optimizer='ridge logistic lambda=1, no intercept, pair differences (mirror implicit)',
        inputs='A/B only; hashed word/character ngrams, shape, punctuation, numeric precision, JSON keys and values, normalized exact Levenshtein times oriented surface differences',
        split='5-fold grouped by unique counterfactual draw, balanced across structures. Held examples excluded from all fits.',source_sha256=filehash(__file__)))
    with (OUT/'raw/anti-template-oof.jsonl').open('w') as f:
        for i,(rid,split,_,_) in enumerate(meta):f.write(canonical(dict(id=rid,fold=int(F[i]),score_A=float(pred[i]),label_A=bool(Y[i]==1)))+'\n')
if __name__=='__main__':main()
