from collections import Counter
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
sys.path.insert(0,str(OLD/'src'))
from contracts import schedule
def blocks(obj,op,dialogue,score):
    if len(set(obj+op+dialogue+score))!=488 or len(score)!=24:raise ValueError('overlap or count')
    result=schedule(obj,op,dialogue)
    score=sorted(score,key=lambda s:h('20261202/score-KL/'+s))
    for i,b in enumerate(result):
        b['dialogue_KL']=b.pop('KL');b['score_KL']=score[i%24]
    for field in ('dialogue_KL','score_KL'):assert Counter(Counter(b[field] for b in result).values())=={3:16,4:8}
    return result

def objective_loss(closed_ce,open_ce,dialogue_kl,score_kl):
    if len(closed_ce)!=6 or len(open_ce)!=5:raise ValueError('wrong CE denominators')
    return .4*sum(closed_ce)/6+.4*sum(open_ce)/5+.1*dialogue_kl+.1*score_kl
