from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
plan()
s=get('checks/results.json');b=get('checks/lock.json')
i=get('checks/independent.json');d=get('checks/paired-audit.json')
p=get('checks/priority.json');z=get('checks/grid.json')
hashes={f.stem:sha(f)for f in sorted((R/'checks').glob('*.json'))if f.stem not in ('precision','power-audit')}
assert s['grid']==i['grid']==hashes['grid'] and p['linked']==hashes['transitions']
assert d['priority']==hashes['priority']and s['lock']==hashes['lock']and b['hash']==hashes['choices']
assert i['verified']and d['verified']and get('checks/tests.json')['verified']and i['counts']['assignments']==88128
mean=s['groups']['prefix_balanced'];subset=s['groups']['prefix_mixed']
assert all(not subset['versus']['H'][x]for x in ('positive_p05_best','positive_p05_worst'))
assert not s['groups']['separate_mixed']['versus']['H']['positive_p05_worst']
assert all(d['paired'][v][b]['bootstrap95'][0]<=0 for v in ['h4t3','h3t4']for b in ('H','T','fixed','full'))
assert all(q['total']['Y2']==[178,178] for q in p['data'].values())
w=s['stop']['work'];n=i['counts']
assert n['one_identical']==n['block_identical']==457 and n['one_blank']==n['block_blank']==2 and n['one_yes']==n['block_yes']==194
assert w['one']['g']==sum(int(q)*v for q,v in s['stop']['histogram']['one'].items())
assert max(j['reproduction']['answer_equal']for j in z.values()if j['h']+j['t']<=7)<n['one_identical']
assert len([j for j in z.values()if j['reproduction']['answer_equal']==457])==1
decision='REPLAY_SHORTCUT_ONLY'
h=save('summary.json',dict(route=decision,complete=True,development_only=True,retained=459,safety_out=21,base=s['controls'],
 balanced={a:z[a]for a in ('h4t3','h3t4')},actual_reproduced=n['one_identical'],both_blank=2,stop=s['stop'],
 prefix_balanced=mean,prefix_mixed=subset,separate_balanced=s['groups']['separate_balanced'],
 extremes={z:s['groups'][z+'_all']['bounds']for z in ('prefix','separate')},
 prefix_seven=[z['h%dt%d'%(7-j,j)]for j in range(8)],
 historical_reduction={mode:{unit:1-w[mode][unit]/w['both_all'][unit]for unit in ('g','j','out')}for mode in ('one','block')},
 priority=p['data'],reallocation=p['reallocation'],paired=d['paired'],proof=hashes,verified=True))
r=record('resource-ledger.json',dict(locked=b['utc'],gpu_seconds=0,external_calls=0,generations=0,judge_queries=0,training_steps=0,ballots_requested=0,USD=0,mode='archived CPU metadata only',archived_calls_only=w['both_all'],archived_read=2942,archived_unread=2650,no_wall_time_inference=True))
record('progress.json',dict(complete=True,route=decision,summary=h,resources=r,queued=False))
print(decision,h)
