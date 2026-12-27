"""Wait for full GPU receipts and do all verification on CPU, one directory at a time."""
import sys,subprocess,time,traceback
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
units=[('primary',('base','Cal','B0'),F/'src/analyze.py'),('supplement',('writer_base','writer_Cal'),F/'supplement/src/analyze.py'),('cache',('cache_base','cache_Cal'),F/'cache-path/src/analyze.py')]
for name,required,code in units:
    while True:
        records=[read(f) for f in sorted((F/'leases').glob('*.json'))]
        latest={r['model']:r for r in records}
        if all(n in latest and 'end' in latest[n] for n in required):break
        time.sleep(8)
    assert all(latest[n]['rc']==0 for n in required),(name,[(n,latest[n]['rc']) for n in required])
    log=F/'logs'/(name+'-CPU-'+str(time.time_ns())+'.log')
    with log.open('w') as stream:
        result=subprocess.run([str(PY),'-IB',str(code)],stdout=stream,stderr=subprocess.STDOUT)
    print(name,result.returncode,log,flush=True)
    if result.returncode:sys.exit(result.returncode)
