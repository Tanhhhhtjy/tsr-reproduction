"""Descriptive, never changes the endpoint. No text or ratings rendered."""
from pathlib import Path
import json,itertools,sys,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def prefix(a,b):
 assert a['id']==b['id']
 n=min(len(a['token_ids']),len(b['token_ids']))
 i=next((k for k,(x,y) in enumerate(zip(a['token_ids'],b['token_ids'])) if x!=y),n)
 return i
def summary(pair):
 counts=[prefix(a,b) for a,b in pair]
 return dict(n=len(counts),median=statistics.median(counts),same_first=sum(v>0 for v in counts),common_10=sum(v>=10 for v in counts),common_32=sum(v>=32 for v in counts),common_64=sum(v>=64 for v in counts),identical=sum(a['output_hash']==b['output_hash'] for a,b in pair))
a={k:read(receipt(k))['rows'] for k in A}
out={}
for k,j in itertools.combinations(A,2):
 assert all(l['seed']==r['seed'] for l,r in zip(a[k],a[j]))
 z=summary(list(zip(a[k],a[j])))
 foil=summary([(l,a[j][i//7*7+(i+1)%7]) for i,l in enumerate(a[k])])
 out[k+'_'+j]=dict(matched=z,cyclic_one_slot_shift=foil)
write(R/'checks/prefix.json',dict(scope='Descriptive, after generation before votes joined. Inputs matched by question and request seed or one-slot cyclic offset. No inference from lexical differences to quality.',counts=out))
print(out)

