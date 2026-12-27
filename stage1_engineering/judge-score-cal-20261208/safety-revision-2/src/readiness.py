from common import *
from review_io import load_votes
def run():
    for j in range(1,5):
        tag=f'r{j}';d=OUT/'rounds'/tag
        a,b=load_votes(tag,'a'),load_votes(tag,'b');disp={k for k in a if a[k]!=b[k]};c=load_votes(tag,'c') if disp else {}
        assert set(c)==disp and read(d/'decisions.json')=={k:c.get(k,a[k]) for k in a}
        draw=read(d/'sample.json')['keys'];x=sum(c.get(k,a[k])!='KEEP' for k in draw)
        if j<4:assert x>0
        if j==4 and x:raise RuntimeError('STOP: sampled exclusion requires further generalized rule before any seal')
if __name__=='__main__':run()
