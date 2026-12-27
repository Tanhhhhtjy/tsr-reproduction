from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
s=time.monotonic();cpu=time.process_time()
os.nice(17)
assert not (R/'freeze.json').exists()
data=inventory()
for f,(h,size,mtime)in data['files'].items():
 if f.endswith('.safetensors'):
  pin(M/f,h)
  print(f,h[:12],flush=True)
assert inventory()==data
save('checks/assets.json',dict(data=data,pins=pins,wall=time.monotonic()-s,cpu=time.process_time()-cpu,done=now(),script=sha(Path(__file__))))
