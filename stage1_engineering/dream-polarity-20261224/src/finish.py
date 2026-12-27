"""Post-seal technical receipt; does not choose a next experiment."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from html.parser import HTMLParser
class Audit(HTMLParser):
 def __init__(self):
  super().__init__()
  self.stack=[];self.ids=set();self.boxes=collections.Counter();self.href=[];self.text=[];self.origins=[]
 def handle_starttag(self,tag,attrs):
  z=dict(attrs);assert tag not in ['script','base','iframe','object','img','form','link']
  if 'id'in z:
   assert z['id']not in self.ids
   self.ids.add(z['id'])
  if 'href'in z:self.href.append(z['href'])
  if tag=='details':self.origins.append(z['id'])
  if tag not in ['br','meta','hr']:self.stack.append(tag)
  self.boxes[(tag,z.get('class'))]+=1
 def handle_endtag(self,tag):assert self.stack.pop()==tag,tag
 def handle_data(self,x):self.text.append(x)
def run():
 p=protocol()
 s=read('checks/gate.json')
 assert not s['allow_C']and s['route'].startswith('STOP')
 u=read('checks/independent.json')
 assert u['ok']and u['expected_route']==s['route']
 assert read('checks/bridge-verification.json')['ok']
 c=read('checks/controls-end.json');sects=c['finished']
 assert sects=='AB'
 t=read('checks/structure.json')
 v=Audit();v.feed((R/'index.html').read_text());v.close()
 assert not v.stack and set(t['B'])==set(v.origins)
 for h in v.href:
  if h.startswith('#'):assert h[1:]in v.ids
  else:assert h in ('REPORT.md','REPLAY.md','checks/detail.json')
 assert v.boxes['div','cell']==256
 dst=read('checks/detail.json')['B']
 assert all(('{:+.5f}'.format(score))in ''.join(v.text)for row in dst['rows']for score in row['s'])
 assert v.boxes['span','ok']==dst['by']['all']['good']+dst['by']['all']['bad']
 assert v.boxes['span','no']+v.boxes['span','ok']==256
 verify=dict(ok=True,render_or_browser_required=False,cells=v.boxes['div','cell'],subjects=len(v.origins),correct=v.boxes['span','ok'],digest=sha(R/'index.html'))
 save('checks/view-verification.json',verify)
 hdr=c['runtime']
 logname=f"logs/controls-{hdr['pid']}.jsonl"
 log=[json.loads(line)for line in (R/logname).read_text().splitlines()]
 assert log[-1]['stage']=='sealed-controls'and log[-1]['finished']==sects
 by={}
 for stage in sects:
  entries=[x for x in log if x['stage']=='reading-'+stage]
  files=[read(k)for k in read(f'checks/{stage}-seal.json')['files']]
  n=len(files);assert n==len(entries)==u['counts'][stage]['batches']
  a=sum(d['tokens']for d in files);b=sum(d['padded']for d in files)
  assert a==u['counts'][stage]['computed']
  by[stage]=dict(**u['counts'][stage],padded=b,batch_seconds=sum(d['elapsed']for d in files),start=files[0]['start'],last=files[-1]['ts'])
  assert entries[-1]['items']*2==by[stage]['full_rows']
 raw_files=list((R/'raw').glob('*/*.npy'));raw_n=sum(p.stat().st_size for p in raw_files)
 allsum={k:sum(x[k]for x in by.values())for k in next(iter(by.values()))if k not in ('start','last')}
 assert 2*len(raw_files)==allsum['full_rows']
 cost=dict(protocol=hdr['protocol'],device='CPU',cores=hdr['cores'],nice=hdr['nice'],pid=hdr['pid'],start=hdr['start'],end=c['resources']['ts'],gpu_card_seconds=0,api_usd=0,
           new_review_votes=0,new_text_completions=0,training_steps=0,scope='CPU model worker including load, KV and direct witness, timings exclude offline analysis',wall_s=c['resources']['wall'],cpu_seconds=c['resources']['cpu'],rss_peak_mib=c['resources']['rss_peak_mib'],before_model_ready_s=next(w['wall']for w in log if w['stage']=='ready'),raw_array_bytes=raw_n,shapes=by,totals=allsum,model_invocations='1 load, 2 calls per batch for shared states plus 1 direct comparison in first batch of each panel',evidence=[logname,'checks/controls-end.json','logs/run.log'])
 cap=save('resource-ledger.json',cost)
 meta=read('checks/geometry.json')
 summarized={k:{a:v for a,v in row.items()if a not in ('details',)}for k,row in s['panels'].items()}
 rep=dict(status='COMPLETED_DIAGNOSTIC',route=s['route'],failed=s['failures'],protocol=hdr['protocol'],independently_recounted=True,device='cpu',model=hdr['model'],model_precision=hdr['torch'],training=0,api=0,evaluation_scope='previously examined mechanical controls',readout='next token only, opposite word, averaged log-odds contrast; fixed zero boundary',panels=summarized,
          ranking_bounds={k:{t:row[t]for t in ['n','all_correct','offset_upper','separable','pass_order_separable','fail_order_separable','contrast_both','menu_both','menu_and_both']}for k,row in dst['by'].items()if '-'not in k},
          formula=meta['identity'],geometry={k:v['counts']for k,v in meta['by'].items()},natural_first_baseline=read('checks/bridge-verification.json')['tops']['all'],
          real_C='NOT_RUN',all_2735='NOT_RUN',official='NOT_RUN',resources=cap,
          files={f:sha(R/f'checks/{f}.json')for f in ['independent','preflight','structure','gate','pairs','detail','geometry','health','bridge-verification','view-verification']})
 out=save('summary.json',rep)
 progress=R/'progress.json'
 if not (R/'SHA256SUMS').exists():
  save('progress.json',dict(stage='DONE',last_inference=c['resources']['ts'],ended_at=now(),status=rep['status'],route=rep['route'],panels=sects,control_rows=allsum['full_rows'],only_numerical_witness=allsum['direct_positions'],eta_sec=0,notes='no admission to real drafts',hash_summary=out),replace=True)
 assert read('progress.json')['hash_summary']==out
 print('summary',out,rep['route'],verify,'ledger',cap,'wall_s',cost['wall_s'],'cpu_s',cost['cpu_seconds'])
if __name__=='__main__':run()
