"""Verify paired classifications using original bidirectional receipts, compare disk variant and cross-reader overlap."""
from pathlib import Path
import json,collections,statistics,hashlib
R=Path(__file__).resolve().parents[1]
P=R.parents[1]; D=P/'tsr-diag-20261109'
get=lambda f:json.loads(f.read_bytes())
rows=get(R/'row-hashes.json'); a=get(R/'results.json'); b=get(R/'checks/on_disk.json')
diff=get(R/'checks/variants.json')
hashfile=lambda f:hashlib.sha256(f.read_bytes()).hexdigest()
bind=get(R/'checks/bindings.json')
for f,v in bind['documents'].items():assert hashfile(P/f)==v
assert len(rows)==800
assert all(len(z['same'])>=2 for z in diff)
def w(v):
 return 0.0 if v['identical'] else (v['p_fwd']+v['p_rev'])-1.0
def prev(v):return v['p_fwd']>.5>v['p_rev']
def after(v):return v['p_fwd']<.5<v['p_rev']
def weak(v):return max(abs(v[s]-.5) for s in ['p_fwd','p_rev'])<.05
def decisive(v):
 return min(v['p_fwd'],v['p_rev'])>.9 or max(v['p_fwd'],v['p_rev'])<.1
def strongflip(v):return min(v['p_fwd'],v['p_rev'])<.1 and max(v['p_fwd'],v['p_rev'])>.9
def order_report(vs):
 return dict(n=len(vs),first_both=sum(map(prev,vs)),second_both=sum(map(after,vs)),both_low_confidence=sum(map(weak,vs)),both_strong_but_conflict=sum(map(strongflip,vs)),median_gap=statistics.median(abs(x['p_fwd']-x['p_rev']) for x in vs) if vs else None)
out={}
for k,z in a.items():
 chain,tag=k.split('_')
 ref=get(D/'out'/('ours_x6_raw.json' if chain=='ours' else 'x6_raw.json'))['res'][tag]
 others=get(D/'out'/('ours_x6_raw.json' if chain=='ours' else 'x6_raw.json'))['res']['mini']
 ar={r['idx']:r['obs'] for r in rows if r['chain']==chain and r['tag']==tag}
 assert set(ar)==set(map(int,ref))
 for i,j in ar.items():
  for c in ['P0','P1','P2','P3','P4']:
   t=ref[str(i)][c];assert w(t)==t['W']==j[c]['reading']['W']
   assert t['identical']==j[c]['reading']['identical']
   if not t['identical']:
    assert len(j[c]['reading']['keys'])==2
    assert all(tag+'/'+s in bind['cache'] for s in j[c]['reading']['keys'])
 near=[c['P1'] for c in ref.values() if abs(w(c['P1']))<.1 and not c['P1']['identical']]
 t={'near_P1_without_self':order_report(near)}
 for label,selected in [('P0-P1','P0'),('P2-P1','P2')]:
  indices=[i for i,j in ar.items() if (selected=='P2' or j['P0']['source']=='0') and j[selected]['negative']!=j['P1']['negative'] and all(not ref[str(i)][u]['identical'] for u in [selected,'P1'])]
  old=lambda i:ref[str(i)][selected]
  cur=lambda i:ref[str(i)]['P1']
  easier=[i for i in indices if w(old(i))>.8]
  both=[i for i in easier if abs(w(cur(i)))<.10]
  ev=z[label];g=ev['paired']
  assert len(indices)==g['n'] and len(easier)==g['old_easy'] and sorted(both)==sorted(ev['strict_ids'])
  assert len([i for i in easier if w(cur(i))<=-.1])==g['old_easy_current_reversed']
  assert sorted(both)==sorted(b[k][label]['strict_ids'])
  assert sum(max(abs(ar[i][u]['dL']) for u in [selected,'P1'])<=100 for i in both)==g['close_lengths_strict']
  unambiguous=[i for i in indices if ar[i][selected]['source']=='0' and ar[i]['P1']['source']=='1']
  t[label]=dict(checked=True,near_after_easy=order_report([cur(i) for i in both]),old_clear_both=sum(decisive(old(i)) for i in both),distinct_sources_total=len(unambiguous),distinct_sources_strict=len(set(both)&set(unambiguous)),n_easy_old_vs_ordered_bad_current=sum(max(cur(i)['p_fwd'],cur(i)['p_rev'])<.5 for i in easier),same_by_cache=True)
  if tag=='4o':
   t[label]['also_mini_on_same_ids']=sum(w(others[str(i)][selected])>.8 and abs(w(others[str(i)]['P1']))<.1 for i in both)
   t[label]['mini_count_on_matched_frame']=sum(w(others[str(i)][selected])>.8 and abs(w(others[str(i)]['P1']))<.1 for i in indices)
 for name in ['oldmin-P1','oldnear-curnear']:
  assert z[name]['strict_ids']==b[k][name]['strict_ids']
 out[k]=t
flags=dict(rows=len(diff),total=4000,all_requests_repeated=True,absolute_gt_point1=sum(abs(p['original']['W']-p['via_cache']['W'])>.1 for p in diff),max_absolute=max(abs(p['original']['W']-p['via_cache']['W']) for p in diff))
checked=dict(passed=True,panels=out,cache_variants=flags,main_intersection_and_disk_same=True,source_hashes={f.name:hashfile(f) for f in sorted((R/'src').glob('*.py'))},files={str(f.relative_to(R)):hashfile(f) for f in [R/'results.json',R/'row-hashes.json',R/'checks/bindings.json',R/'checks/on_disk.json',R/'checks/variants.json']})
dst=R/'checks/verification.json'
if dst.exists():assert get(dst)==checked
else:dst.write_text(json.dumps(checked,indent=1,sort_keys=True)+'\n')
for k in ('ours_4o','collab_4o'):print(k,out[k])
print('verified',flags)

