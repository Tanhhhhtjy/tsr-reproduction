"""Recompute the numerical archive without model access, downloads, or GPU."""
import base64,hashlib,json,lzma,os,random,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
import replay,gradient_audit as grad
assert __debug__ and os.environ['CUDA_VISIBLE_DEVICES']=='' and os.environ['NVIDIA_VISIBLE_DEVICES']=='void'
def read(n):return json.loads(Path(n).read_bytes())
def sha(b):return hashlib.sha256(b).hexdigest()
def enc(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def pp(t):return f"{100*t['point']:+.3f} ["+', '.join(f"{100*v:+.3f}"for v in t['ci975'])+']'
S=read('SUMMARY.json');P=read('protocol.json');F=read('freeze.json')
V=Path('verification');seal=read(V/'development-seal.json')
assert P['source_sha256']==S['protocol_sha256']==F['protocol_sha256']
assert F['source_sha256']==S['freeze_sha256']and seal['source_sha256']==S['development_seal']==F['sealed_development']
assert S['technical']=='COMPLETE' and S['verified'] and seal['dual_concordance'] and S['confirmation']['state']=='SEALED'
assert not any([S['confirmation'][k]for k in ('authorized','accessed','generated')]+[seal['stage1c_authorized'],seal['prior_519_access']])
assert S['intervention']['samples']==283 and P['selection']['witness']==S['intervention']['slots']
assert F['input_pins']==P['selection']['input_pins']==S['intervention']['training']
schedule='inputs/schedule-6.json'
assert sha(Path(schedule).read_bytes())==F['input_pins'][schedule]
plan=read(schedule);sources=read('source-hashes.json')['original_files']
for name,ref in [('SUMMARY.json',S),('protocol.json',P),('freeze.json',F),('verification/development-seal.json',seal)]:
 assert sources[name]==ref['source_sha256']
assert read('resource-ledger.json')['source_sha256']==S['resources']['ledger']
assert read(V/'training.json')==S['fit']
assert read(V/'resources.json')['leases']==read('resource-ledger.json')['leases']
assert read(V/'resources.json')['verified']and read('resource-ledger.json')['all_returned']
manifest={**read(V/'units.json'),**read(V/'margins.json')['proof']}
assert len(manifest)==7
with tempfile.TemporaryDirectory(prefix='floornorm-')as tmp:
 root=Path(tmp)
 replay.BASE=grad.root=root
 replay.V=grad.V=V.resolve()
 for rel,expected in manifest.items():
  dest=root/rel
  assert str(rel).startswith('results/') and dest.resolve().is_relative_to(root)
  buf=lzma.decompress(base64.b64decode(Path(rel+'.xz.b64').read_bytes()),memlimit=128*1024*1024)
  assert sha(buf)==expected and len(buf)<4000000
  dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(buf)
 for seed in (42,43):
  order=list(range(283));random.Random(seed).shuffle(order)
  batches=plan[str(seed)]
  assert len(batches)==36 and [i for row in batches for pair in row for i in pair]==order
  ids={i:st for st,row in enumerate(batches,1)for pair in row for i in pair}
  for p in grad.load('pairs'):
   if p['seed']==seed:assert ids.pop(p['row'])==p['step']
  assert not ids
 g=grad.calc();replay.close(g,read(V/'gradient-audit.json'))
 x=replay.recompute();replay.close(x,read(V/'portable-check.json'))
 assert x['route']==S['route']==seal['route']=='STOP_M2_MILD_FLOORNORM'
 assert x['passed']==S['gates']['passed']==seal['passed'] and sum(x['passed'].values())==2
 fields=['J-Raw','J-PairCal','over','ifeval','parsed','exact']
 assert P['development']['thresholds']==S['gates']['thresholds']==seal['thresholds']
 counts={a:[z[k]for k in fields]for a,z in x['counts'].items()}
 assert counts['FloorNorm']==[1117,1199,112,348,813,336]
 assert {k:x['counts']['FloorNorm'][k]for k in fields}==S['gates']['values']==seal['values']
 assert len(x['paired'])==6 and len(counts)==7
 for a,values in x['counts'].items():
  for k,v in values.items():assert S['counts'][a][k]['total']==v
 for a,values in x['paired'].items():
  assert set(values)==set(fields)
  for k,row in values.items():
   for key in ('ci95','point'):replay.close(row[key],S['matched_contrasts'][a][k][key])
 replay.close(x['primary']['Mild'],S['primary']['results'])
 for k in ['over','parsed']:replay.close(x['by_seed']['Mild'][k],S['matched_contrasts']['Mild'][k]['mean_by_seed'])
 assert x['mechanism']['Mild']==S['primary']['verdict']
 for k,field in [('transition','state'),('mark_change','head')]:
  ref={i+'-'+j:w for i,t in S['gsm']['combined'][field].items()for j,w in t.items()if w}
  assert x[k]['Mild']==ref
 for side in ('M1','Mild'):
  for j in fields[:2]:
   for k,v in x['models'][j]['FloorNorm-vs-'+side].items():
    for col,val in v.items():replay.close(val,S['scoring'][side][j]['mean']['scores'][k][col])
 primary={k:pp(t) for k,t in x['primary']['Mild'].items()}
 direct={j:format(x['models'][j]['FloorNorm-vs-Mild']['cap_win']['point']*100,'.2f')for j in fields[:2]}
 shares={k:format(v['short_sq']*100,'.3f')for k,v in g['empirical'].items()}
 assert primary==dict(over='-0.436 [-2.288, +1.416]',parsed='-0.500 [-2.833, +1.917]')
 assert list(direct.values())==['51.69','50.49']and list(shares.values())==['7.373','7.761']
 for seed,v in g['empirical'].items():replay.close(v['short_sq'],S['terminal']['M2_mild_floornorm_s'+seed]['short_sq'])
 for f in ('REPORT.md','TABLES.md'):
  t=Path(f).read_text()
  assert all(y in t for y in primary.values())
 out=dict(route=x['route'],passed=2,fields=fields,counts=counts,primary_pp_ci975=primary,direct_cap_percent=direct,
  short_sq_percent=shares,matched95={a:{k:[format(100*t,'.3f')for t in [r['point'],*r['ci95']]] for k,r in cols.items()}for a,cols in x['paired'].items()},
  paired_cells=36,held_out_519='SEALED',fit_steps=72,targets=g['targets_once'],floor=g['floor'],beta=g['beta'])
 payload=(enc(out)+'\n').encode()
 if Path('EXPECTED.json').exists():assert Path('EXPECTED.json').read_bytes()==payload
 sys.stdout.buffer.write(payload)
