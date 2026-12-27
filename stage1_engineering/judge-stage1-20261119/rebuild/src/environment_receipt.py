"""Record the actually loaded ABI, resolved versions and completion of native validation."""
from datetime import datetime
from importlib.metadata import version
import hashlib,json,platform,socket,sys
from pathlib import Path
b=Path(__file__).resolve().parents[1]; assert sys.flags.isolated
spec=json.loads((b/'env-spec.json').read_bytes())
packages={n:version(n) for n in ('torch','torchvision','triton','xformers','flash-attn','deepspeed','vllm','numpy','scipy','datasets','transformers','trl','accelerate','peft','tokenizers','huggingface-hub')}
import torch
record=dict(spec_hash=hashlib.sha256(json.dumps(spec,sort_keys=True,separators=(',',':')).encode()).hexdigest()[:8],
            created=datetime.now().astimezone().isoformat(),host=socket.gethostname(),python=sys.version,interpreter=sys.executable,
            torch_runtime=torch.__version__,torch_cuda=torch.version.cuda,versions=packages)
for n,p in [('witness',b/'logs/eight-gpu-witness.json'),('smoke',b/'smoke/PASSED.json')]:
 record[n]=json.loads(p.read_bytes()) if p.is_file() else None
(b/'environment-receipt.json').write_text(json.dumps(record,indent=2,ensure_ascii=False)+'\n')
print(record['spec_hash'],record['host'],record['torch_runtime'],bool(record['smoke']))
