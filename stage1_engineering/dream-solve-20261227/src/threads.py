from base import *
def free():
 return int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])//2**10
def counts():
 stats=Path('/proc/stat').read_text().splitlines()[1:]
 return {int(l.split()[0][3:]):list(map(int,l.split()[1:9])) for l in stats if l.startswith('cpu')}
def nodes(maxcpu):
 d0=counts();time.sleep(.5);d1=counts()
 busy={i:1-((d1[i][3]-v[3])+d1[i][4]-v[4])/max(1,sum(d1[i])-sum(v)) for i,v in d0.items()}
 valid=os.sched_getaffinity(0)
 result=[]
 for f in sorted(Path('/sys/devices/system/node').glob('node[0-9]*/cpulist')):
  cpus=set()
  for r in f.read_text().strip().split(','):
   v=r.split('-')
   cpus.update(range(int(v[0]),int(v[-1])+1))
  scores=[]
  for i in cpus & valid:
   t=Path('/sys/devices/system/cpu/cpu%d/topology/thread_siblings_list'%i).read_text().strip()
   sib=list(map(int,t.split(',')))
   if i==min(sib):
    scores.append((sum(busy[j]for j in sib),i))
  use=sorted(scores)[:maxcpu]
  if len(use)==maxcpu:result.append((sum(p for p,i in use),[i for p,i in use]))
 assert result
 return sorted(min(result)[1])
