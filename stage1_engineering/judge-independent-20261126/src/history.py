"""Positive reconstruction of decision inputs; name search is a secondary corroboration."""
import sys,subprocess
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
def main():
    isolate()
    progress('verifying human-label source and project history')
    folder=OUT/'sources/hh';rev='09be8c5bbc57cb3887f3a9732ad6aa7ec602a1fa'
    source=folder/'test.jsonl.gz';card=folder/'README.md'
    pin(source,'8be3fc1a13b27901631696f2be6f184c799f1baeaf145f53ac5db24960adc37b')
    ctxt=card.read_text();assert 'license: mit' in ctxt and 'Human preference data' in ctxt and 'train/test splits in three tranches' in ctxt
    freeze(OUT/'sources/hh-provenance.json',dict(repo='Anthropic/hh-rlhf',revision=rev,official_path='helpful-base/test.jsonl.gz',
       url=f'https://huggingface.co/datasets/Anthropic/hh-rlhf/resolve/{rev}/helpful-base/test.jsonl.gz',
       transport='direct HTTPS, hf-mirror.com, no proxy; revision from X-Repo-Commit and source digest matches X-Linked-ETag',
       bytes=source.stat().st_size,sha256=sha(source),card_sha256=sha(card),license='MIT',label='crowdworker preference over two answers to the same dialogue; official chosen/rejected; no GPT judge inferred or used'))
    protocol=read(FORM/'protocol.json');sched=read(B/'schedule.json');b0=read(B/'model-integrity.json');pp=read(WORK/'phase3/checks/equivalence.json')
    assert len(sched['train_pair_order'])==5108 and len(sched['validation_direct'])==290 and 'HelpSteer2' in canon(protocol)
    assert read(B/'audit.json')['all_membership_verified'] and pp['passed']
    for k,h in b0['verified'].items():pin(Path(b0['path'])/k,h)
    ld=read(WORK/'formal/runs/L/committed.json');assert ld['step']==1277
    for n in ('adapter_config.json','adapter_model.safetensors'):
        pin(L/n,ld['hashes'][n]);pin(PL/n,pp['adapter_files'][n])
    files=[DEC,REBUILD/'input-check.json',REBUILD/'data-verification.json',REBUILD/'training-config-audit.json',REBUILD/'run/complete.json',
       B/'model-integrity.json',FORM/'protocol.json',B/'config.json',B/'audit.json',B/'schedule.json',B/'index.json',
       B/'sources/preference.jsonl.gz',FORM/'input-check.json',FORM/'cache-verification.json',FORM/'training-verification.json',
       WORK/'formal/runs/L/fit-verification.json',WORK/'phase2/runs/P/fit-verification.json',WORK/'phase3/checks/construction.json',
       WORK/'phase3/checks/equivalence.json',WORK/'phase3/checks/public-asset-history.json',WORK/'phase3/runs/PL/development.json',
       WORK/'phase3/summary.json',COT/'summary.json',B/'formal/src/judgment.py',B/'formal/src/runtime.py',B/'src/common.py',WORK/'phase3/src/adapter.py',
       *[ROOT/'analysis/judge-continuous-20261123'/n for n in ('DECISION.md','NEXT_DECISION.md','SOUP_DECISION.md','REPAIR_DECISION.md','CAPACITY_DECISION.md','COT_DECISION.md')]]
    # Restrict search to project-owned inputs and results, not installed example code or new experiment traffic.
    scopes=['analysis','engineering','writing','tsr-reproduction','tsr-diag-20261109','tsr-pr1-20261113','STATUS.md','CLAUDE.md']
    cmd=['rg','-i','-l','--no-messages','--max-filesize','16M','-g','*.py','-g','*.md','-g','*.sh','-g','*.yaml','-g','*.json','-g','!**/env/**','-g','!**/cache/**','-g','!**/local-cache/**','-g','!**/receipts/**','-g','!**/logs/**','-g','!**/checkpoint-*/**','-g','!engineering/judge-independent-20261126/**','-g','!**/site-packages/**','(anthropic/hh[-_]rlhf|hh[-_]rlhf|helpful-base|stanfordnlp/shp)',*scopes]
    r=subprocess.run(cmd,cwd=ROOT,stdout=subprocess.PIPE,text=True);assert r.returncode in (0,1)
    hit=sorted(r.stdout.splitlines());sha_hits={p:sha(ROOT/p) for p in hit}
    freeze(OUT/'checks/history-hits.json',dict(command=cmd,files=sha_hits))
    freeze(OUT/'checks/history-inputs.json',dict(checked={str(p):sha(p) for p in files},data='only B1 direct HelpSteer2 and B0 replay in B1/L/P; equity soup fixed before new data',
       base=b0,adapters={'L':{n:ld['hashes'][n] for n in ('adapter_model.safetensors','adapter_config.json')},'PL':pp['adapter_files']},
       known_limit='Project-local supervised data and selection history. Upstream base pretraining membership and semantic paraphrases cannot be certified.',hit_manifest=sha(OUT/'checks/history-hits.json')))
if __name__=='__main__':main()
