from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from check_raw import *
from transformers import AutoTokenizer
C=R/'cap';m=rd(C/'raw/answers.json');token=AutoTokenizer.from_pretrained(B/'run/models/Mf1',local_files_only=True,trust_remote_code=False)
z=rd(C/'resource-ledger.json')['leases'];cfg=rd(C/'protocol.json');init=rd('protocol.json')
assert cfg['answers']==init['answers'] and cfg['system']==init['system'] and cfg['engine']==init['engine']
assert pin(C/'protocol.json')==m['protocol']==rd(C/'freeze.json')['sha256']
assert rd(C/'freeze.json')['utc']<rd('checks/allow.json')['utc']
assert rd(C/'freeze.json')['utc']<rd('resource-ledger.json')['leases'][-1]['start'] and rd(C/'checks/allow.json')['utc']<z[0]['start']
assert all(pin(P/p)==h for p,h in cfg['pins'].items())
assert len(z)==1 and z[0]['rc']==0 and z[0]['status']=='SEALED' and z[0]['uuid']==m['uuid']==z[0]['before'][1] and not z[0]['foreign_before'] and int(z[0]['before'][3])<=16 and not int(z[0]['before'][4])
assert pin(C/'raw/answers.json')==z[0]['sha256']==rd(C/'checks/answers-seal.json')['answers']
assert pin(C/'src/worker.py')==m['source']==z[0]['worker_sha'] and pin(C/'src/drive.py')==z[0]['driver_sha']
f=orig();prior={(j['id'],j['slot']):j for j in rd('raw/answers.json')['rows']}
notes={(j['id'],j['slot']):j for j in rd('raw/notes.json')['rows']}
changed={(r['id'],r['slot']):r for r in m['rows']}
assert set(changed)=={k for k in prior if malformed(notes[k])}
assert len(changed)==m['n']==len(m['rows']) and m['model']==rd('raw/answers.json')['model']
counts={a:collections.Counter() for a in 'QH'}
for (i,k),p in prior.items():
 r=changed.get((i,k),p)
 q=cfg['answers']['template'].format(q=f[i]['q'],note=notes[i,k]['text'])
 assert f[i]['draft'] not in q and notes[i,k]['text'] in q
 seq=token.apply_chat_template([dict(role='system',content=init['system']),dict(role='user',content=q)],tokenize=False,add_generation_prompt=True)
 assert r['prompt_ids']==token.encode(seq) and r['formatted_hash']==ah(seq) and r['seed']==p['seed']
 assert r['output_hash']==ah(r['text']) and token.decode(r['token_ids'],skip_special_tokens=True,clean_up_tokenization_spaces=False)==r['text']
 assert len(r['prompt_ids'])+1024<=4096 and r['finish'] in ['stop','length'] and len(r['token_ids'])<=1024
 counts[k].update(n=1,output=len(r['token_ids']),input=len(r['prompt_ids']),cap=int(r['finish']=='length'))
out=dict(checked=len(prior),new=len(changed),reused=len(prior)-len(changed),totals=counts,input=pin(C/'raw/answers.json'),code=pin('src/check_cap.py'))
save(C/'checks/answers-tokens.json',out);print(out)
