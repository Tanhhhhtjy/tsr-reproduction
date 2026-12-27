"""Exact finite-population inversion. No normal or zero-event approximation."""
from math import comb
def ci(N,n,x,alpha=.05):
    assert 0<n<=N and 0<=x<=n
    den=comb(N,n)
    def cdf(k,m):
        lo=max(0,n-N+k); hi=min(m,n,k)
        return sum(comb(k,i)*comb(N-k,n-i) for i in range(lo,hi+1))/den
    def first(test):
        lo,hi=0,N
        while lo<hi:
            mid=(lo+hi)//2
            if test(mid):hi=mid
            else:lo=mid+1
        return lo
    def last(test):
        lo,hi=0,N
        while lo<hi:
            mid=(lo+hi+1)//2
            if test(mid):lo=mid
            else:hi=mid-1
        return lo
    return dict(two_sided_95_count=[first(lambda k:1-cdf(k,x-1)>=alpha/2),last(lambda k:cdf(k,x)>=alpha/2)],one_sided_95_upper_count=last(lambda k:cdf(k,x)>=alpha))
def report(N,n,x,pos):
    limits=ci(N,n,x);project=N*x/n
    def fnr(k):return k/(k+pos) if k+pos>0 else None
    return dict(nonnominated_population=N,uniform_sample=n,confirmed_sample_exclusions=x,estimated_unflagged_prevalence=x/n,
        finite_population_limits=limits,prevalence_CI95=[k/N for k in limits['two_sided_95_count']],prevalence_one_sided_upper95=limits['one_sided_95_upper_count']/N,
        nominated_exclusions_on_same_pair_frame=pos,estimated_exclusions_in_residual=project,estimated_false_negative_fraction_among_all_exclusions=fnr(project),
        FNR_CI95=[fnr(k) for k in limits['two_sided_95_count']],FNR_one_sided_upper95=fnr(limits['one_sided_95_upper_count']),
        scope='Finite population of in-frame two-candidate human, program, public & anchor units and the specified review policy. Excludes legacy, seven-slot groups and sealed research inputs. One unbiased prevalence estimate conditional on the frozen screen. FNR is a plug-in ratio with count limits monotonically transformed. No assumption that the adjudicators have perfect sensitivity outside this study.')
