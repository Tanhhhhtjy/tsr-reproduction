"""Copy only executed logic with the PR1 source digest, never from a data directory."""
import hashlib,json,sys
from pathlib import Path
b=Path(__file__).resolve().parents[1];project=b.parents[2]
run=next((project/'tsr-reproduction/experiments/tsr-best-cap2500-judge0-20261113/runs').glob('tsr-llama31-8b-cap2500-judge0-1113a'))
old=next((project/'tsr-collab-qst137-20261108/dl/x').glob('*/experiments/tsr-singlecopy-20261104-best/source_snapshot/upstream'))
ref=json.loads((run/'provenance/source-sha256.json').read_bytes())
files=[]
for rel in ref:
    if rel.startswith('third_party/TSR/'):
        path=rel.removeprefix('third_party/TSR/')
        if path.startswith('alignment-handbook/src/alignment/') and path.endswith('.py') or path in (
          'alignment-handbook/scripts/run_sft.py','alignment-handbook/scripts/run_dpo.py',
          'tsr/self_generate_vllm_all_iterJudge.py','tsr/self_generate_vllm_all_generate.py'):
            files.append((rel,old/path))
    elif rel in ['src/'+x+'.py' for x in ('build_pairs','length_pairing','score_validation','tsr_shard','inference_sampling','rank_training')]:
        files.append((rel,run/'source_snapshot'/rel))
out=[]
for rel,src in files:
    content=src.read_bytes();h=hashlib.sha256(content).hexdigest()
    if h!=ref[rel]:raise RuntimeError('source mismatch '+rel)
    dest=b/'src/frozen'/rel;dest.parent.mkdir(exist_ok=True,parents=True);dest.write_bytes(content)
    out.append(dict(file=rel,sha256=h))
print('verified and staged',len(out),'files')
(b/'source-verification.json').write_text(json.dumps(out,indent=2)+'\n')
