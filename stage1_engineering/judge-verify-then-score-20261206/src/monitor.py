"""Read progress without inspecting any study rankings."""
from pathlib import Path
import sys,json,time
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
last=None
while True:
    state=read(P/'progress.json')
    if state.get('stage')=='all_raw_sealed':print('ALL_RAW_SEALED',utc(),flush=True);break
    n=state['done'];key=(n//50,tuple(state['active_uuids']))
    if key!=last:
        rows=[read(f) for f in (P/'raw').glob('*/receipt.json')]
        secs=sum(r['seconds'] for r in rows);tokens=sum(len(r['output_ids']) for r in rows)
        print(json.dumps({'utc':utc(),'n':len(rows),'uuids':list(key[1]),'empirical_own_seconds_per_dir':secs/max(1,len(rows)),'tokens':tokens,'estimated_remaining_wall_min':(776-len(rows))*secs/max(1,len(rows)*len(key[1]))/60},ensure_ascii=False),flush=True)
        last=key
    time.sleep(15)
