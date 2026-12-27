"""Resume the original CPU-only measure() call after the atomic online.json write."""
from pathlib import Path
import sys
ROOT_RUN=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT_RUN/'src'))
from paths import *
from tokenizers import Tokenizer
sys.path[:0]=[str(HOME/'src'),str(V/'src')]
from drift import measure
import trace_checks
spec()
assert filehash(trace_checks.SPEC)=='9e4a3a06dfa559c5636ae7a297c9b1f4e48d725a7788ce917d138c64ba937e6f'
job=RUN/'training/drift'; plan=read(RUN/'fit-inputs/original.json')
assert filehash(RUN/'fit-inputs/original.json')==read(RUN/'checks/numerical-admission.json')['plan_sha']
lease=[read(f) for f in (RUN/'leases').glob('*json') if read(f)['stage']=='drift'];assert len(lease)==1
assert (job/'checkpoints/0064/commit.json').is_file() and len(list((job/'steps').glob('*.json')))==64
live=read(job/'online.json');pairs=plan['drift'];base={k:plan['rows'][k] for p in pairs for k in p['keys']}
assert len(base)==64 and set(base)==set(live) and not (RUN/'fit/steps').exists()
tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
res=measure(pairs,base,live,lambda x:tok.decode(x,skip_special_tokens=False),False)
save(job/'drift.json',res)
init=read(RUN/'training/cold/result.json')['initial']
save(job/'result.json',dict(route=res['decision']['route'],metrics=res['metrics'],reasons=res['decision']['reasons'],protocol=PIN,initial=init,uuid=lease[0]['uuid']))
save(Path(__file__).parent/'resolution.json',dict(reason='Missing read permission for the frozen FILTER_SPEC regular expressions in the post-forward CPU reducer',complete_live_hash=filehash(job/'online.json'),frozen_parser_hash=filehash(trace_checks.SPEC),frozen_measure_hash=filehash(HOME/'src/drift.py'),patched_worker=filehash(SRC/'training.py'),n=64,regenerated=0,repeated_updates=0,route=res['decision']['route']))
print(res['decision'],res['metrics'])
