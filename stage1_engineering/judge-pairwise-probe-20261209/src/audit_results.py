"""Secondary check of the lexical screen: design-weighted, per panel x screen polarity."""
from paths import *
from collections import defaultdict
def main():
    packet=read(RUN/'text-audit-packet.json');links=read(RUN/'text-audit-map.json')
    cases=read(RUN/'text-audit-codes.json')
    assert {r['blind_id'] for r in packet}==set(cases)
    groups=defaultdict(list);pop={}
    for row in links:
        s=(row['panel'],row['flag']);pop[s]=row['stratum_size'];groups[s].append(int(cases[row['blind_id']]))
    panels={}
    for panel in ('public','closed','pool','anchor','ALL'):
        strata=[x for x in groups if panel=='ALL' or x[0]==panel]
        N=sum(pop[x] for x in strata);nh=sum(len(groups[x]) for x in strata)
        est=sum(pop[x]*sum(groups[x])/len(groups[x]) for x in strata)
        panels[panel]=dict(population=N,sample=nh,estimated_proportion=est/N,observed_positives=sum(sum(groups[x]) for x in strata))
    save(RUN/'text-audit-summary.json',dict(panels=panels,packet_sha=sha(RUN/'text-audit-packet.json'),code_sha=sha(RUN/'text-audit-codes.json'),
        strata=[dict(panel=a,screen_hit=b,N=pop[a,b],n=len(c),judged_positive=sum(c)) for (a,b),c in sorted(groups.items())],
        interpretation='Engineer read score-masked comparison only, without seeing lexical stratum while coding. Counts concrete attributed weakness; not a fact check. Hash-selected up to 12 per panel x screen stratum; only the weighted proportion is an estimate of the full population.'))
if __name__=='__main__':main()
