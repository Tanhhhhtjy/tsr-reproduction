from pathlib import Path
import json,sys
sys.path.insert(0,str(Path(__file__).parent))
from common import *
marker=MODEL/'.done.json'
manifest=json.loads((BASE/'run-files-sha256.json').read_bytes())
assert sha(marker)==manifest['models/M1/.done.json']
m=json.loads(marker.read_text());assert m['global_step']==144
index=json.loads((MODEL/'model.safetensors.index.json').read_text())
files=['config.json','model.safetensors.index.json','tokenizer.json','tokenizer_config.json','special_tokens_map.json','generation_config.json']+sorted(set(index['weight_map'].values()))
for name in files: assert sha(MODEL/name)==m['files'][name],name
dump(E/'model-integrity.json',dict(path=str(MODEL),run_id=m['run_id'],global_step=m['global_step'],marker_sha256=sha(marker),verified={f:m['files'][f] for f in files}))
