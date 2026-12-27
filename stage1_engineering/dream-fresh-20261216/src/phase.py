"""Quality-blind engineering receipt. No outcome estimates."""
from pathlib import Path
import sys,collections,datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
def ts(x):return datetime.datetime.fromisoformat(x)
def check(which):
 d=protocol();chat=which=='gen'
 gate='safety' if chat else 'preblind'
 verify='release' if chat else 'prequality'
 audit=read(R/'checks'/('independent-'+verify+'.json'))
 checks=read(R/'checks'/(gate+'.json'))
 sets=checks['checks' if chat else 'sources']
 groups=[read(R/'checks'/f'{g}-joined.json') for g in sets]
 assert all(hfile(R/'checks'/f'{g}-joined.json')==want for g,want in sets.items())
 history=read(R/'resource-ledger.json')['leases']
 legs=[a for a in history if a['arm'] in (A if chat else J)]
 data=read(R/'checks'/(which+'-detokenized.json'))
 subjects=read(R/'inputs/questions.json');withdrawn=set(checks['denied'])
 if not chat:
  removed=set(read(R/'checks/safety.json')['denied'])
  base_removed=len(removed);assert removed.issubset(withdrawn)
 else:base_removed=0
 assigned=sum(rec['total'] for rec in groups)
 assert assigned==sum(2*len(rec['votes']) for rec in groups)
 assert all(all(z in ('X','Y') for z in v) for rec in groups for v in rec['votes'].values())
 risk_counts=dict(collections.Counter(''.join(sorted(v)) for rec in groups for v in rec['votes'].values()))
 n=sum(v['verified'] for v in data['totals'].values())
 tok=sum(v['tokens'] for v in data['totals'].values())
 seconds=sum(v['seconds'] for v in legs)
 assert n==sum(audit['requests'][a]['requests'] for a in (A if chat else J))
 records=dict(stage=which,source=hfile(Path(__file__)),protocol=hfile(R/'protocol.json'),raw_rows=n,raw_tokens=tok,raw_shas=data['hashes'],time=dict(start=legs[0]['start'],finish=legs[-1]['end'],gpu_seconds=seconds,hours=seconds/3600,tokens_per_gpu_second=tok/seconds,busy=sorted(set(a['uuid'] for a in legs)),failed=sum(v.get('status')!='SEALED' for v in legs)),
  safety=dict(readers=sum(len(rec['seals']) for rec in groups),distinct_soft_flags=assigned//2,ballots=assigned,codes=risk_counts,withdrawn_extra=len(withdrawn)-base_removed,withdrawn_total=len(withdrawn),reserved=480-len(withdrawn),remaining_by_stratum=dict(collections.Counter(q['kind'] for q in subjects if q['id'] not in withdrawn))),
  audit=hfile(R/'checks'/('independent-'+verify+'.json')))
 if chat:
  slots=read(R/'run/slots.json');kept=[x for x in slots if x['root'] not in withdrawn]
  records['processing']=dict(kept_questions_slots=len(kept),candidate_reasons=dict(collections.Counter(v['excluded'] or 'eligible' for v in kept)),sent_for_judge=checks['eligible_unique'],max_layout=checks['judge_input_tokens'][-1]+1024)
 write(R/'checks'/(which+'-engineering.json'),records)
 print(which,n,tok,records['safety'],records.get('processing',{}))
if __name__=='__main__':check(sys.argv[1])
