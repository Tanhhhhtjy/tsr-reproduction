"""Resume the same arm after a resource handoff. No extra fit slots or new seed."""
import sys,subprocess,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from driver import environment
def run():
    env=environment()
    def call(name,python=sys.executable):
        return subprocess.run([str(python),'-IBu',str(SRC/name)],env=env,cwd=OUT).returncode
    if not (OUT/'checks/dry-run.json').exists() or not list((OUT/'leases').glob('*.json')):
        if call('dry.py',PY):raise RuntimeError('dry-run failed')
    while not (OUT/'status.json').exists():
        ret=call('driver.py')
        if ret==75:
            if call('recover.py'):raise RuntimeError('resource handoff needs reconciliation')
            time.sleep(30);continue
        if ret:raise RuntimeError(f'engineering fault in driver, exit={ret}')
    if call('close.py'):raise RuntimeError('closure verification or report failed')
if __name__=='__main__':run()
