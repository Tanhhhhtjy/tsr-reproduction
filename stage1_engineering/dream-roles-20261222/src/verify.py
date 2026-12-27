"""Rebuild admissible edges as Cartesian products and derive fixed-label identification bounds."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
s=get('summary.json');votes=get('checks/recovered.json')
archive=get('checks/linked.json')
main={r['i']:r for r in get('checks/roles.json')}
assert get('checks/vote-audit.json')['verified'] and get('checks/vote-audit.json')['derived_hash']==sha(R/'checks/recovered.json')
def pairs(X,Y):return {a+'>'+b for a in X for b in Y if a!=b}
def generate(r):
 d=r['d']
 strict={a for a in d if d[a]['L']<=2500}
 high={a for a in strict if d[a]['s']==5}
 lower=set(d)-high
 current={a for a in d if 'H'in d[a]['where']}
 later={a for a in d if 'B'in d[a]['where']}
 original=current|{'R'}
 sets=dict(H_R={'H>R'},B_R={'B>R'},HB_R=pairs('HB','R'),HB_peer=pairs('HB','HB'),
       R_HB=pairs(strict&{'R'},'HB'),trio_keep=pairs('HB','HBR'),trio=pairs(strict&set('HBR'),'HBR'),
       unrestricted=pairs(strict,d),unrestricted_H=pairs(original&strict,original),
       actual_origin=pairs(high,lower&original),allow_tied=pairs(high,original),allow_new_neg=pairs(high,lower))
 sets['5_R']=pairs(high,'R');sets['5_any']=pairs(high,d);sets['5_lower']=pairs(high,lower)
 sets['5_R_H']=pairs(high&current,'R');sets['5_R_B']=sets['5_R_B_source_priority']=pairs(high&later,'R')
 sets['5_lower_H']=pairs(high&current,lower&original)
 sets['5_any_H']=pairs(high&current,original)
 return sets
if __name__=='__main__':
 ind={}
 for i,r in archive.items():
  x=votes[i];draft=main[i]
  ok=pairs(x['Y'],x['N']);seen=set(x['measured']);agreed=set(x['wins'])
  sets=generate(r);assert set(sets)==set(draft['policy'])
  out={}
  for n,all_edges in sets.items():
   y=draft['policy'][n];plausible=all_edges&ok;measured=plausible&seen
   positive=measured&agreed;unknown=plausible-seen
   assert positive==set(y['positive'])and unknown==set(y['unseen'])
   assert [bool(positive),bool(positive|unknown),bool(plausible)]==[y[a]for a in ('strict','possible','single')]
   assert len(measured-positive)==sum(y['known_without_double'].values())
   out[n]=(positive,unknown,plausible)
  ind[i]=out
 for g in ('all','Mi','M0','R_N','R_Y','R_U','overlap_removed'):
  ids={i for i,x in archive.items() if g in ['all',x['origin'],'R_'+x['d']['R']['single']]or (g=='overlap_removed' and x['keep'])}
  report=s[g];assert len(ids)==report['n']
  for name,tt in report['policies'].items():
   ok={i for i in ids if ind[i][name][0]}
   present={i for i in ids if ind[i][name][2]}
   miss={i for i in ids-ok if ind[i][name][1]}
   assert [len(j)for j in [ok,ok|miss,present,present-(ok|miss),miss]]==[tt[k]for k in ['confirmed','upper','both_single','guaranteed_wrong_or_split','unresolved']]
   assert sum(len(ind[i][name][1])for i in miss)==tt['unknown_distinct_edges']
   assert sum(len(ind[i][name][0])for i in ids)==tt['actual_edges']
  for q,val in report['complements'].items():
   L,S=q.split(' minus ')
   totals=[0,0,0]
   for i in ids:
    big,large_miss,_=ind[i][L];small,small_miss,_=ind[i][S]
    assert small<=big and small_miss<=large_miss
    # Exhaust the four group-level latent states. Shared and added missing wins are separate bits.
    avail=lambda bucket:[False,True]if bucket else [False]
    gains=[int(bool(big) or common or extra)-int(bool(small)or common)for common in avail(small_miss)for extra in avail(large_miss-small_miss)]
    assert set(gains)<={0,1}
    totals[0]+=gains[0];totals[1]+=min(gains);totals[2]+=max(gains)
   assert totals==[val['gain_confirmed'],*val['gain_bounds']]
  for k in ('trio','unrestricted'):
   labels=Counter()
   for i in ids:
    group=set('HBR')if k=='trio'else set(archive[i]['d'])
    has_Y=group&set(votes[i]['Y']);has_N=group&set(votes[i]['N'])
    pos,maybe,able=ind[i][k]
    c=('certified' if pos else 'missing_edge'if maybe else 'all_seen_no_consensus'if able else
       'over_cap'if has_Y and has_N else 'no_rejected' if has_Y else 'no_approved'if has_N else 'neither')
    labels[c]+=1;assert c==main[i]['tri_reason'if k=='trio'else 'full_reason']
   assert labels==report['trio_diagnosis'if k=='trio'else 'full_diagnosis']
 assert len(ind)==139
 oldq=old('query','checks/anchor-quality.json')['policy']
 for key,term in [('H_R','H'),('B_R','B'),('HB_R','ceiling')]:
  assert s['all']['policies'][key]['confirmed']==oldq[term][-1]
 p=get('checks/binding.json')
 assert p['joined_sha']==sha(R/'checks/linked.json')
 assert s['diagnosis']['rows_hash']==sha(R/'checks/roles.json')
 z=dict(verified=True,measured_votes=get('checks/vote-audit.json')['vote_entries'],panels=7,
    source_by_rule=len(ind)*len(sets),summaries=7*len(sets),deltas=7*len(s['all']['complements']),
    subsets='fixed single verdict and already observed votes; independent per-edge completions',
    archived_controls_matched=3,summary_sha=sha(R/'summary.json'),pins=records)
 save('checks/independent.json',z)
 print({k:v for k,v in z.items() if k not in ('pins','summary_sha','subsets')})
