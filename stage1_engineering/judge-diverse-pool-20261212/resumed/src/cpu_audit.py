"""Non-generating check on admitted graph, threshold arithmetic and report I/O. No research votes produced."""
from paths import *
from pipeline import panel,lines
from design import jobid
from measurement import analyze,candidate_stats
import math,statistics,collections
from unittest.mock import patch
import finish
s=read(RUN/'supplement.json')
edges=lines(OUT/'inputs/pairs.jsonl')
jobs=lines(OUT/'inputs/generation.jsonl')
qs,js=panel()
raw=read(PARENT/'safety/generated.json')
keep=read(RUN/'allowed.json')
kept=set(keep)
assert {j['key'] for j in jobs if 151644 not in raw[j['key']]['output_ids']}==kept
assert all(keep[k].encode()==raw[k]['text'].encode() for k in kept)
cnt=collections.Counter(j['group'] for j in jobs if j['key'] in kept)
kept_edges=[e for e in edges if {jobid(e['group'],i) for i in e['slots']}<=kept]
assert sum(math.comb(n,2) for n in cnt.values())==len(kept_edges)==301
assert {e['pair_id'] for e in edges if e not in kept_edges}==set(s['removed_pairs'])
assembly=rows('comparison')
assert [r['key'] for r in assembly]==[x['request_id'] for x in lines(OUT/'inputs/comparisons.jsonl') if x['pair_id'] not in s['removed_pairs']]
bkeys={r['pair_id'] for r in kept_edges if r['blind']}
assert len(bkeys)==103
for v in 'ab':
    mapping=read(RUN/f'release/private/map-{v}.json')
    assert mapping==[e for e in read(OUT/f'private/map-{v}.json') if e['pair_id'] in bkeys]
    assert len(mapping)==103 and {m['pair_id'] for m in mapping}==bkeys
for group,both in s['thresholds'].items():
    for which,t in both.items():
        rows_=[e for e in (kept_edges if which=='retained' else edges) if (group=='all' or ((5 in e['slots'])==(group=='brief_related')))]
        n=len(rows_);b=sum(r['blind'] for r in rows_)
        assert (n,b,t['min_wide'],t['min_same'],t['max_flips'],t['tie_votes_trigger_min'],t['low_same_max'])==(t['pairs'],t['blind'],math.ceil(n/5),math.ceil(b*3/5),math.floor(n/2),b+1,math.floor(b*46/120))
# Exercise closure formatting with null signals in memory; all file writes intercepted.
baseline=read(OUT/'checks/archive-similarity.json')['medians']
nulls={(e['pair_id'],o):None for e in kept_edges for o in ('AB','BA')}
measures=analyze(keep,edges,nulls,{k:[0,0] for k in bkeys},baseline)
mock={RUN/'independent.json':dict(passed=True,eligible_pairs=301),RUN/'blind-join.json':dict(n=103,models={'a':[], 'b':[]},closed=True),
      RUN/'measures-T1.json':measures,RUN/'measures-T3.json':measures,RUN/'instrument.json':dict(n=602,valid=0,stops={}),RUN/'resource-ledger.json':dict(leases=[],gpu_seconds=0),
      RUN/'lengths.json':candidate_stats(js,raw,keep)}
with patch.object(finish,'read',side_effect=lambda p:mock[p] if p in mock else read(p)),patch.object(finish,'save'),patch.object(finish,'log_progress'),patch.object(Path,'write_text') as target:
    finish.report()
    assert target.call_count==1 and '120 → 103' in target.call_args.args[0]
out=dict(status='CPU_ONLY_PASS',protocol=pin(),utc=utc(),all_sources_verified=len(cnt),survivors_per_question_histogram=dict(collections.Counter(cnt.values())),
         eligible=len(keep),ordered_layouts=len(assembly),blind_pairs=len(bkeys),paper_draw_preserved=True,both_thresholds=True,report_formatter_mocked_in_memory=True)
print(out)
save(RUN/'checks/cpu-audit.json',out)
