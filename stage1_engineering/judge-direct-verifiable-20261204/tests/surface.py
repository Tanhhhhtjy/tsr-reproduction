"""Analytic, no-fit candidate-only linear nuisance audit. Five held-source folds."""
import sys,re,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from study import *
C=collections.Counter
def features(a,b):
    words=lambda s:re.findall(r"\w+|[^\w\s]",s.lower())
    x=C()
    for side,s in enumerate((a,b)):
        w=words(s);x[(side,'charlen',len(s))]+=1;x[(side,'lines',s.count('\n'))]+=1
        for n in (1,2,3):
            x.update((side,tuple(w[i:i+n])) for i in range(len(w)-n+1))
    return x
def main():
    result={}
    for part in ['train','held']:
        ss=read(HOME/'private'/(part+'-truth.json'));audit={};overlap=C();deltas=C();shells=collections.defaultdict(set)
        for s in ss:
            for r in s['rows']:
                q=set(re.findall(r'\w+',r['question'].lower()));slots=r['slots'];w=r['slot']
                a,b=[len(q&set(re.findall(r'\w+',t.lower()))) for t in slots]
                overlap['tie' if a==b else 'right' if (a>b)==(w==0) else 'wrong']+=1
                if r['value'].isdigit():deltas[str(abs(int(s['rows'][0]['value'])-int(s['rows'][1]['value'])))]+=1
                if s['style']!='natural_cot':
                    text=next((p for p in slots[0].split('. ') if str(s['context']) in p),None)
                    shells['dual' if s['style'].startswith('dual') else 'short'].add(text.split(str(s['context']))[0])
        for kind,subset in [('all',ss),('natural_cot',[s for s in ss if s['style']=='natural_cot'])]:
            folds=[[] for _ in range(5)]
            for s in subset:folds[int(s['source'],16)%5].extend(s['rows'])
            for tr in range(5):
                grad=C()
                for i,fold in enumerate(folds):
                    if i==tr:continue
                    for r in fold:
                        delta=features(*r['slots']);(grad.update if r['slot']==1 else grad.subtract)(delta)
                assert all(x==0 for x in grad.values()) and folds[tr]
            audit[kind]={'fold_sizes':list(map(len,folds)),'max_abs_zero_point_gradient':0,'linear_logistic_L2_optimum':'zero weights incl bias from sign-balanced identical rows in every training fold; tie->slot0','accuracy':sum(r['slot']==0 for fold in folds for r in fold)/sum(map(len,folds))}
            assert audit[kind]['accuracy']==.5
        acc=(overlap['right']+.5*overlap['tie'])/sum(overlap.values())
        assert abs(acc-.5)<=.05 and all(len(shells[t])>=12 for t in ('short','dual'))
        result[part]=dict(candidate_only=audit,question_target_overlap=dict(counts=overlap,accuracy=acc),numeric_abs_delta_counts=deltas,
                          shells={k:len(v) for k,v in shells.items()},scope='one classifier family; lexical shortcuts conditional on the question can remain')
    save(HOME/'checks/surface.json',result);print('surface checks passed')
if __name__=='__main__':main()
