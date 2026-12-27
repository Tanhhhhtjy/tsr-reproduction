"""Historical per-shard totals, offline length proxies and repeatability of archived duplicate inputs.
No answer or prompt is tokenized for model use. No new prompts, jobs or generations."""
import os,sys,hashlib,json,collections
from pathlib import Path
R=Path(__file__).resolve().parents[1];sys.path.insert(0,str(R/'src'))
os.environ.update(RAYON_NUM_THREADS='1',TOKENIZERS_PARALLELISM='false')
from replay import B,pins,sha,get,frozen,write,extract_score
import tokenizers
tok_h='6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b'
for role in ('M0','M1'):get(B/'run/models'/role/'tokenizer.json',tok_h)
tok=tokenizers.Tokenizer.from_file(str(B/'run/models/M1/tokenizer.json'))
get(B/'src/frozen/third_party/TSR/tsr/self_generate_vllm_all_iterJudge.py','72c88fe4c5d9ca82e1c7cecaeb0ea5ca41c02dca10f84ff16b1d55bb1fa45570')
def archive(i,stage):
 traces=R/f'checks/iter{i}.json'
 assert sha(traces.read_bytes())==stage['proof']
 proof=json.loads(traces.read_bytes())
 base=f'data/iter{i}/{i}_';pools=['chosen','future'] if i==0 else ['chosen','rejected','future']
 logs=collections.defaultdict(list)
 for kind in ('chosen','future'):
  for shard in range(8):
   x=json.loads(frozen(base+kind+'_judgement.json.part%d.metrics.json'%shard))
   z=[c for c in x['calls']if c['kind']=='self_judge']
   assert all(c['temperature']==0 and c['requests']==4375 and c['max_tokens']==1024 for c in z)
   expected=['future'] if kind=='future'else pools[:-1]
   assert len(z)==len(expected)
   for t,entry in zip(expected,z):logs[t].append(entry)
 total={k:dict(count=sum(e['requests']for e in v),input_tokens=sum(e['input_tokens']for e in v),output_tokens=sum(e['output_tokens']for e in v),shard_call_s=sum(e['elapsed_s']for e in v),max_call_s=max(e['elapsed_s']for e in v))for k,v in logs.items()}
 seen=collections.defaultdict(list);lens=collections.Counter();chars=collections.Counter();ss=collections.defaultdict(collections.Counter)
 for k in pools:
  data=json.loads(frozen(base+k+'_judgement.json'))
  assert len(data)==5000 and total[k]['count']==35000
  for row,a in enumerate(data):
   q=a['prompt'];assert len(a['responses'])==len(a['judgments'])==7
   for idx,(response,raw) in enumerate(zip(a['responses'],a['judgments'])):
    assert len(raw)==1 and isinstance(raw[0],str)
    val=extract_score(raw)[0];word=raw[0]
    # Compare exact byte duplicates under this same judge. Only within this iteration.
    key=sha(q.encode())+sha(response.encode())
    seen[key].append((k,row//625,sha(word.encode()),val))
    if k!='future':continue
    n=len(tok.encode(word,add_special_tokens=False).ids)
    lens['all']+=n;chars['all']+=len(word)
    for m,(choices,_,_) in proof[row][-1].items():
     if idx in choices:
      lens[m]+=n;chars[m]+=len(word)
     else:ss[m][str(row//625)]+=1
  del data
 groups=[x for x in seen.values()if len(x)>1]
 def variation(v):
  return dict(n=len(v),requests=sum(len(z)for z in v),distinct_review=sum(len({t[2] for t in z})>1 for z in v),distinct_score=sum(len({t[3]for t in z})>1 for z in v))
 def multi(z):return len({t[:2] for t in z})>1
 def ft(z):return any(t[0]=='future' for t in z)
 rep=dict(all_repeated=variation(groups),different_calls=variation([z for z in groups if multi(z)]),with_future=variation([z for z in groups if ft(z)]),future_different_calls=variation([z for z in groups if multi(z) and ft(z)]))
 assert len(seen)+sum(len(z)-1 for z in groups)==35000*len(pools)
 for m,x in ss.items():assert sum(x.values())==stage['arms'][m]['skipped']
 return dict(archived=total,duplicates=rep,body_tokens=lens,body_chars=chars,skips_per_shard=ss)
r=R/'results.json';x=json.loads(r.read_bytes())
a=[archive(i,v)for i,v in enumerate(x['stages'])]
actual={k:sum(v['archived']['future'][k]for v in a)for k in ('count','input_tokens','output_tokens','shard_call_s','max_call_s')}
all0={k:sum(item[k]for v in a for item in v['archived'].values())for k in ('count','input_tokens','output_tokens')}
proxy={m:sum(v['body_tokens'][m]for v in a)for m in ['all']+list(x['arms'])}
assert actual['count']==70000 and all0['count']==175000
out=dict(replay=sha(r.read_bytes()),program=sha(Path(__file__).read_bytes()),scope='no new inference; decode proxy is text-only BPE, not emitted IDs, no EOS',tokenizers=tokenizers.__version__,inputs=pins,per_iteration=a,observed_future=actual,observed_all_ratings=all0,body_retokenized=proxy)
print(write('checks/workload.json',out))
print(actual,all0,proxy)
for u in a:print(u['duplicates'])

