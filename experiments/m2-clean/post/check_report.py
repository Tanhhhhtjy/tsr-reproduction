"""Cross-check final records with the question-level data. Does not invoke a model or rewrite the report."""
import sys,re,math,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
def check():
 guard(True)
 z=read(D/'SUMMARY.json')
 assert z['contract']==file(R/'inference-seal.json') and z['protocol']==file(D/'protocol.json')==PROT
 assert z['freeze']==file(D/'freeze.json')==LOCK and z['binding']==software()
 assert z['state']=='COMPLETE' and not z['api_calls'] and not z['manual_review'] and not z['new_round_started']
 for k,h in z['verified'].items():assert file(D/k)==h,k
 assert z['composition_descriptive_only']['training_freeze']==LOCK
 assert read(K/'composition.json')['at']>read(D/'freeze.json')['frozen_at']
 assert z['stage0']==file(V/'stage0.json') and file(D/'STAGE0.md')==read(V/'stage0.json')['report_sha256']
 assert z['accounting']['verified']and read(V/'handoff.json')['leases']==len(z['accounting']['leases'])<=3
 assert [x.name for x in sorted((R/'weights').iterdir())if x.is_dir()]==MODELS
 for m in MODELS:
  x=z['training']['models'][m]
  assert (x['n'],x['steps'],x['input_answer_tokens'])==(338,43,190694) and x['weight_hash']==file(weights(m)/'adapter_model.safetensors')
  assert abs(x['first']-math.log(2))<1e-4
 assert z['training']['steps']==86
 mission=readplan();comp=z['adjudication']
 assert mission['n']==comp['physical_per_judge'] and 0<mission['n']<=mission['calls']<=3672
 assert mission['calls']+2*comp['identical']==3672
 assert read(seal_path('student'))['n']==3200
 assert all(read(seal_path(j))['n']==mission['n']for j in JUDGES)
 ids={t['key']for t in load_tasks()if t['dataset']=='open'}
 values={}
 for j in JUDGES:
  raw=list(rows(O/'judges'/(j+'.jsonl')))
  assert len(raw)==1836 and {(x['left'],x['right'],x['q'])for x in raw}=={(m,n,k)for m,n in MATCHES for k in ids}
  assert all(x['judge']==j and x['cap']in(-1,0,1)and x['raw']in(-1,0,1)for x in raw)
  values[j]=sum(1+x['cap']for x in raw if x['right']=='M1')
  for idx,b in [('C5-vs-M1','M1'),('C5-vs-A2','A2')]:
   pick=[r for r in raw if r['right'].startswith(b)]
   assert len(pick)==918
   subset=z['open']['judges'][j][idx]
   for tag,part in subset.items():
    ys=[r for r in pick if tag=='mean'or r['left'].endswith(tag)]
    assert len(ys)==part['counts']['n']
    for key in ('cap','raw'):
     s=part['scores'][key+'_win'];v=sum(r[key]+1 for r in ys)/(2*len(ys))
     assert abs(v-s['point'])<1e-11
    for key,x in part['scores'].items():
     assert x['identifiable_draws']==10000
     assert all(math.isfinite(t)for t in [*x['ci95'],x['lower95'],x['point']])
     assert x['ci95'][0]<=x['lower95']<=x['ci95'][1]
   assert set(subset)=={'42','43','mean'}
 o=[];inst=[];mathrows=[]
 for m in MODELS:
  o.extend(results_by(m,'open'))
  inst.extend(rows(source_result(m,'ifeval')))
  mathrows.extend(rows(source_result(m,'gsm8k')))
 assert [len(o),len(inst),len(mathrows)]==[918,1082,1200]
 values['over']=sum(len(x['text'])>2500 for x in o)
 values['ifeval']=sum(all(x['strict'])for x in inst)
 values['parsed']=sum(x['prediction']is not None for x in mathrows)
 values['exact']=sum(x['prediction']is not None and th(x['prediction'])==x['gold_digest']for x in mathrows)
 assert values==z['gate_decision']['values']
 gate=[values['J-Raw']>=1139 and values['J-PairCal']>=1174,values['over']<92,values['ifeval']>=330 and values['parsed']>=864 and values['exact']>=372]
 assert z['gate_decision']['gates']==gate and z['verdict']==('REVIEW_M3_PREPARATION_ONLY'if all(gate)else'STOP_M2_CLEAN')
 trans=z['GSM8K_transitions']['A2-to-C5']
 assert sum(trans['all']['state'].values())==1200
 assert trans['became_readable']-trans['became_unparsed']==values['parsed']-575
 assert z['outcomes']['C5']['correct']==values['exact']
 for filename in ['REPORT.md','TABLES.md']:
  body=(D/filename).read_text()
  for k,v in values.items():
   n={'J-Raw':1836,'J-PairCal':1836,'over':918,'ifeval':1082,'parsed':1200,'exact':1200}[k]
   assert str(v)+'/'+str(n)+' ('+f'{100*v/n:.2f}%' in body,k
  assert 'nan%'not in body and 'None'not in body
  for name in re.findall(r'\]\(([^)]+)\)',body):
   assert name=='evidence-index.json' or (D/name).is_file(),name
 assert z['verdict']in (D/'REPORT.md').read_text()
 receipt=dict(all_pass=True,all_ids=True,report=file(D/'REPORT.md'),tables=file(D/'TABLES.md'),summary=file(D/'SUMMARY.json'),verdict=z['verdict'],values=values,all_gates=gate,
     step_count=86,comparisons=3672,open_contrasts=18,benchmark_contrasts=27,unique_ordered=mission['n']*2)
 dump(V/'report.json',receipt)
 print(js(receipt))
if __name__=='__main__':check()
