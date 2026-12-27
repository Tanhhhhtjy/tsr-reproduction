"""Print the ordered UUIDs only after checking every physical GPU."""
import json,subprocess,sys
from pathlib import Path
def probe():
    query=['nvidia-smi','--query-gpu=index,uuid,name,memory.used,memory.total,utilization.gpu','--format=csv,noheader,nounits']
    lines=subprocess.check_output(query,text=True).splitlines()
    rows=[line.split(', ') for line in lines]
    apps=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader,nounits'],text=True).strip()
    ok=(len(rows)==8 and len(set(r[1] for r in rows))==8 and not apps and
        all('A800' in r[2] and int(r[3])<=64 and int(r[5])==0 for r in rows))
    return dict(ok=ok,rows=rows,apps=apps)
if __name__=='__main__':
    d=probe()
    if not d['ok']:raise SystemExit('GPU conflict: '+json.dumps(d))
    print(','.join(r[1] for r in d['rows']))
