"""Join released immutable evidence only. Never start a model or recover a manuscript."""
from pathlib import Path
import os,sys,hashlib,json
os.umask(0o077)
assert sys.flags.isolated and __debug__ and not os.getenv('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];E=R.parent;P=E.parent;A=P/'analysis'/R.name
h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
ids={'origin':'a2a8b0606a681e8fb595d592ef9deb33d8a5159f4bdfa6c7acb5a6d09b497f6d','signal':'95cd47b493205269f898fd5d710f325e71f3746471e72212f32821d87124a508','solve':'40d2b119751a0c91675f1249eb73eace9086bd217bc17a6fce035ea1661ecaf5','label-cost':'438446610c1be02ddcef5f0335bf9546d44d85bfaaa714f71e7d9441f56d3a77','stop-invariance':'bb788cc21f44a23da1e82b7a27fabcfdf2e628150aacb46361ac38a4d6420b8b','concordance':'61fc45fdaa43a8f74d28e112a413c24cbb6d290e170665d12bedab491e470071','review':'a26f684cbf467f97ef45e4bbff286c294baba3dc57ddc5842cbe20f64a95f7e6','prose':'2736bc8da6c52023cf294eb4c7a1847572dcd6a02971801e33cb8ba963328a58'}
paths={k:E/('dream-'+k+('-20261224'if k=='review'else'-20261227'))for k in ids}
receipts={}
def read(d,p='summary.json'):
 src=paths[d]
 listing=src/'SHA256SUMS'
 assert ids[d]==h(listing),d
 row={str(Path(x[66:])):x[:64]for x in listing.read_text().splitlines()}
 val=src/p;assert row[p]==h(val)
 receipts[str(val.relative_to(P))]=row[p]
 return json.loads(val.read_bytes())
def put(file,x):
 p=R/file;buf=(x if type(x)==str else json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)).encode()+b'\n'
 assert p.resolve().is_relative_to(R)
 if p.exists():assert p.read_bytes()==buf,p
 else:
  assert not (R/'SHA256SUMS').exists()
  with p.open('xb') as f:f.write(buf)
 return h(p)
def main():
 x={k:read(k)for k in ids}
 ledgers={k:read(k,'resource-ledger.json')for k in ('signal','solve','prose')}
 o=x['origin']['breakdown']['t32']['four']
 u=x['stop-invariance']['tables']['all'];c=x['label-cost']['means']['all']['full']['sign']
 p=x['prose'];v=x['signal'];s=x['solve'];p0=read('stop-invariance','checks/independent-footprint.json')
 assert v['weight_hash']==p['weight_hash'] and p['protocol']=='80b6da8575c83b8e499d0c76f74c9b31db754e80a29ac95b6e9b3f224f0b1709'
 assert v['decision']=='STOP_CROSSOVER_SIGNAL'and s['decision']=='STOP_INSTRUMENT'
 assert all(t['gpu_seconds']==t['training']==0 for t in ledgers.values())
 assert abs(c['upper']-u['arms']['full']['hi'])<1e-10 and c['R']==34 and c['N']==u['n']==139
 assert u['arms']['tail']['gain_count']==116 and p0['covered_sources_in_reconstructed_steps']==139
 assert o['gap']['topics']==40 and abs(o['S']['mean']-o['Q']['mean']-o['gap']['mean'])<1e-10
 d=x['concordance']['analysis']['dual'];k=read('concordance','checks/hide-both.json')['source_counts']['all']
 assert k['recovered']==24 and k['reverse_count']==60 and k['n']==139
 assert d['plus']['HR']['grid']['R']['R']+d['plus']['BR']['grid']['R']['R']==27
 assert x['review']['old_development']['cover14']==334
 cpu=ledgers['signal']['cpu']+ledgers['solve']['cpu_s']+ledgers['prose']['cpu']
 wall=ledgers['signal']['wall']+ledgers['solve']['elapsed']+ledgers['prose']['wall']
 log=dict(cpu_seconds=cpu,elapsed_seconds_models_only=wall,wall_sum_not_person_time=True,api=0,gpu_seconds=0,new_training=0,new_reviewers=0,
   new_model_evaluations={'signal':ledgers['signal']['physical_forward_positions'],'prose':ledgers['prose']['physical_forward_positions'],'solve_independent':ledgers['solve']['n'],'solve_tokens_including_stop':ledgers['solve']['actual_with_eos'],'solve_extra_check_positions':ledgers['solve']['technical_first_positions']},
   checks=dict(previous_model_ledgers=ledgers))
 short=p['groups']['all']['short'];long=p['groups']['all']['prose']
 assert long['similarity']['both']-long['native']['both']==long['vs_native']['sources']['net']
 q=x['prose']['conditions'];assert all(q.values())==(p['decision']=='REVIEW_ONLY')
 num=dict(earlier=x['review']['old_development'],
   origin={i:o[i]['mean'] for i in ('S','Q','gap','conflict')}|dict(ci=o['gap']['ci95'],n=o['gap']['topics']),
   loss=dict(live=u['arms']['live']['loss'],base=u['arms']['base']['loss'],full=u['arms']['full']['loss'],just_tail=u['arms']['tail']['loss'],bounds=[c['lower'],c['upper']],train=u['arms']['full']['train'],upper_at_live=u['arms']['live']['hi'],conditional_on_development=True),
   population=p0['totals']['steps'],orders=dict(feasible=139-d['plus']['all']['unresolved'],unique=d['plus']['all']['ranks']['1'],reverse=60,found_when_hidden=27,found_when_no_R_comparisons=k['recovered']),
   signal={m:y['both']for m,y in v['groups']['all']['methods'].items()},solve={a:s['groups'][a]['per_question']for a in ['all','math','rule']},
   prose={g:{f:{j:p['groups'][g][f][j]['both']for j in ['native','similarity']} for f in ['short','prose']}for g in ('math','rule','all')},
   difference=long['vs_native']['sources'],conditions=q,route=p['decision'])
 put('resource-ledger.json',log)
 put('summary.json',dict(manifests=ids,inputs=receipts,summary=num,engineer='Codex',days='December 27, 2026',script=h(Path(__file__))))
 print(num['route'],num['prose'],num['difference'],wall,cpu)
if __name__=='__main__':main()
