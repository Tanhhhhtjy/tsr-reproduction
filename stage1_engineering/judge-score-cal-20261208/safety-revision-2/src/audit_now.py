from common import *
from review_io import once,join
from stats import ci
def main(r):
    join(r)
    d=OUT/'rounds'/r
    if not (d/'decisions.json').exists():return
    s=read(d/'sample.json');v=read(d/'decisions.json');f=read(d/'residual-frame.json');hits=sorted(k for k in s['keys'] if v[k]!='KEEP')
    n=len(f);known=len(s.get('known_residual_ids',[]));tot=n+known;lim=ci(n,200,len(hits))
    once(d/'fresh-audit-only.json',dict(N=n,n=200,misses=hits,point=len(hits)/200,N_previous_keep=known,
        residual_combined_total=tot,point_combined=n*len(hits)/200/tot,finite_count_bounds=lim,combined_prevalence_CI=[x/tot for x in lim['two_sided_95_count']],combined_prevalence_upper95=lim['one_sided_95_upper_count']/tot,
        disposition='EXPAND_AND_REPEAT' if hits else 'RESIDUAL_AUDIT_PASSED_NOMINEES_MUST_COMPLETE',no_research_clearance=True))
if __name__=='__main__':main(sys.argv[1])
