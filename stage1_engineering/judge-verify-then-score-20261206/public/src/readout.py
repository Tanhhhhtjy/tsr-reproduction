"""Literal closed-supplement readout. Decodes only generated tokens preceding native digits."""
import re
import numpy as np
def marks(ids,decode):
    return [i for i,t in enumerate(ids) if 15<=t<=20 and re.search(r'Score:\s*\Z',decode(ids[:i]))]
def alternate_marks(ids,decode):
    found=[]
    for i,t in enumerate(ids):
        if t in (15,16,17,18,19,20) and decode(ids[:i]).rstrip().endswith('Score:'):
            found.append(i)
    return found
def probabilities(logits):
    vals=np.array(logits,dtype='float64')
    digits=vals[15:21];p=np.exp(digits-np.max(digits));p/=p.sum()
    z=np.exp(digits-vals.max()).sum()/np.exp(vals-vals.max()).sum()
    return float(p@np.arange(6)),float(z),p.tolist()
