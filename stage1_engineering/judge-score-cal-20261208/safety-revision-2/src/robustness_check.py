"""Independent count-interval and pin checks; no inference."""
from common import *
from stats import ci
from scipy.stats import hypergeom
import math
def run():
    cases=[(200,200,0),(200,200,4),(317,200,1),(4200,200,0),(4200,200,2),(6500,200,6)]
    vals=[]
    for N,n,x in cases:
        v=ci(N,n,x);lo,hi=v['two_sided_95_count'];u=v['one_sided_95_upper_count']
        assert hypergeom.sf(x-1,N,lo,n)>=.025 and (not lo or hypergeom.sf(x-1,N,lo-1,n)<.025)
        for k,a in [(hi,.025),(u,.05)]:
            assert hypergeom.cdf(x,N,k,n)>=a and (k==N or hypergeom.cdf(x,N,k+1,n)<a)
        vals.append([N,n,x,lo,hi,u])
    parent=read(PRE/'protocol-revised.json');pins=parent['safety_revision']['artifacts']
    for k,h in pins.items():assert fh(PRE/k)==h
    from corpus import BLOCKS
    save(OUT/'checks/baseline-and-intervals.json',dict(parent_v1=fh(PRE/'protocol-revised.json'),original=fh(HOME/'protocol.json'),original_blocks=fh(BLOCKS),pinned_v1_artifacts=len(pins),v1_terminal_sha=fh(HOME/'amended-run/summary.json'),interval_verification=vals,logic='Independent scipy hypergeometric CDF at both accepted endpoints and adjacent rejected endpoints.'))
if __name__=='__main__':run()
