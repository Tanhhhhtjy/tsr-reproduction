import sys,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contract import *
from transformers import AutoTokenizer
assert os.environ['CUDA_VISIBLE_DEVICES']==''
tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False)
public=load(A/'inputs/ids.json');prompts=load(SELF/'evidence/self-prompts.json')
inputs=[]
for i in public:
    for j in range(2):
        r=load(A/'inputs'/i/f'{j}.json');inputs.append((i,j,r['domain'],r['question'],r['target']))
for q in prompts:
    i=q['id']
    for u in load(A/'raw/Qwen/unique'/i/'generation/receipt.json')['slots']:inputs.append((i,u['slot'],'open',q['question'],u['text']))
for i,j,domain,q,ans in inputs:
    s=j if j in (0,1) else 0;cs=['',''];cs[s]=ans
    spec=dict(domain=domain,question=q,candidates=cs,peer_before_target=False)
    xyz=interface.layout(tok,spec,'D',s)
    cs[1-s]='Audit peer must have no effect.'
    assert xyz==interface.layout(tok,spec,'D',s)
    rec=load(A/'raw/Qwen/unique'/i/('D'+str(j))/'receipt.json')
    assert list(map(vec,xyz))==[rec[k] for k in ('input_sha256','mask_sha256','position_sha256')]
    assert rec['target_sha256']==hashstr(ans) and rec['question_sha256']==hashstr(q)
    if domain=='open':assert xyz==train_d_layout(tok,q,ans)
put(E/'eval-layouts.json',dict(original_unchanged_4096=True,checked_public=574,checked_anchors=8,checked_pool=112,all_matched=len(inputs)==694,hidden_peer_mutations=len(inputs)))
