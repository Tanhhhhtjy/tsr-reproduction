"""Compare CPU receipts, write deterministic terminal records. No weight loading."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
from html.parser import HTMLParser
class Page(HTMLParser):
 def __init__(self):
  super().__init__()
  self.stack=[];self.ids=set();self.count=collections.Counter();self.words=[]
 def handle_starttag(self,t,pairs):
  assert t not in ['script','iframe','img','link','form','object']
  tag=dict(pairs)
  if 'id'in tag:
   assert tag['id'] not in self.ids
   self.ids.add(tag['id'])
  if 'href'in tag:assert tag['href']in ['REPORT.md','checks/comparison.json','REPLAY.md']
  if t not in ['input','br','meta','hr']:self.stack.append(t)
  self.count[t]+=1
 def handle_endtag(self,t):assert self.stack.pop()==t
 def handle_data(self,text):self.words.append(text)
def run():
 proto=protocol();end=read('checks/crossover-end.json')
 rt=end['runtime'];rs=end['resources']
 log=(R/f"logs/crossover-{rt['pid']}.jsonl").read_text().splitlines()
 log=[json.loads(i)for i in log]
 seal=read('checks/D-seal.json');d=read('checks/D-binding.json');v=read('checks/independent.json')
 g=read('checks/gate.json');lab=g['decision']
 assert v['ok']and lab['route']==v['independent_route'] and v['results']==sha(R/'checks/gate.json')
 batches=[read(f)for f in sorted(seal['files'])]
 assert [i['stage']for i in log]==['loading','ready']+len(batches)*['reading-D']+['sealed-D','sealed-crossover']
 assert log[-2]['sha256']==sha(R/'checks/D-seal.json') and log[-1]['finished']=='D'
 assert all(t['wall']<u['wall']for t,u in zip(log,log[1:]))
 assert [sum(len(z['uids'])for z in batches[:j+1])for j in range(len(batches))]==[z['items']for z in log[2:-2]]
 assert log[-3]['items']==128 and log[-3]['primary_positions']==256
 assert v['tokens_shared']==d['tokens'] and v['extra_full_values']==2*128256
 assert 0<v['seconds_batches']<rs['wall']
 ledger=dict(process=rt['pid'],started=rt['start'],ended=rs['ts'],cores=rt['cores'],priority=rt['nice'],runtime=rt['torch'],cuda=rt['cuda_initialized'],model=rt['model'],weights_receipt=f"logs/crossover-{rt['pid']}.json",execution=f"logs/crossover-{rt['pid']}.jsonl",
  scope='One CPU inference process (including load, controls and technical witness), excluding post-seal offline checks; historical A rows read only.',
  wall_seconds=rs['wall'],cpu_seconds=rs['cpu'],rss_peak_MiB=rs['rss_peak_mib'],measured_batch_wall=v['seconds_batches'],batches=len(batches),historical_rows=256,new_rows=256,technical_rows=2,model_output_tokens=0,input_tokens_before_reuse=d['physical'],input_tokens_after_reuse=d['tokens'],first_batch_control_tokens=2*(len(read('inputs/D.json')[read('checks/D-witness.json')['uid']]['pre'])+len(read('inputs/D.json')[read('checks/D-witness.json')['uid']]['tail'][0])),
  new_logits=256*128256,new_technical_logits=2*128256,gpu_seconds=0,training_steps=0,api_calls=0,new_review_votes=0,additional_selections=0)
 link=save('resource-ledger.json',ledger)
 page=Page();page.feed((R/'index.html').read_text());page.close()
 assert not page.stack and page.count['details']==page.count['summary']==64 and page.count['pre']==128 and page.count['input']==4
 assert all(sum(word.startswith(key+'　')for word in page.words)==1 for key in read('checks/comparison.json'))
 k=save('summary.json',dict(protocol=v['protocol'],route=lab['route'],gates=lab,technical='COMPLETE',decision_scope='exploratory controls only',prior_absolute_call='STOP_CONTROL_CONTENT',permission_to_use_development=False,
  readout_b=g['readout'],groups={key:g['groups'][key]for key in ['all','rule','math']},receipts=dict(ledger=link,gate=v['results'],replication=sha(R/'checks/independent.json'),web=sha(R/'index.html'),data=sha(R/'checks/comparison.json')),sealed_logits=end['seals']['D']))
 goal=dict(stage='complete',route=lab['route'],verification=True,eta_seconds=0,units=128,protocol=v['protocol'],physical_end_utc=rs['ts'],summary=k,resource=link,next='STOP')
 current=read('progress.json')
 if current.get('stage')=='sealed-crossover':
  assert current['finished']=='D'and current['pid']==rt['pid']and not(R/'SHA256SUMS').exists()
  save('checks/last-worker.json',current)
  save('progress.json',goal,replace=True)
 else:
  assert goal==current
  assert read('checks/last-worker.json')['finished']=='D'
 print(k,link,ledger['wall_seconds'],ledger['cpu_seconds'],lab)
if __name__=='__main__':run()
