import sys,fcntl
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from runner import job,leases,Contention
with (OUT/'campaign.lock').open('a') as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    s=dict(fits=load(OUT/'checks/shared.json')['imported_fits'])
    while not (OUT/'checks/teacher.json').exists():
        assert all('end' in r for r in leases())
        try:job(s,ARM,'teacher-cache','teacher.py',[],forecast=.7)
        except Contention:time.sleep(2)
