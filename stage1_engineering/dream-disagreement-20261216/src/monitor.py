import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
g=sys.argv[1];b=read(R/'checks'/(g+'-pack.json'));counts={}
for n in b['seats']:
 f=R/'review'/n/'progress.json'
 counts[n]=len(read(f)) if f.is_file() else 0
seals={n:read(f)['n'] for n in counts if (f:=R/'review'/n/'receipt.json').exists()}
book=R/'resource-ledger.json';spent=read(book)['seconds'] if book.exists() else 0
prog=dict(votes_expected=b['total'],votes_recorded=sum(counts.values()),reviewers_sealed=len(seals),reviewers_total=len(counts),gpu_seconds=spent)
print(prog, {n:k for n,k in counts.items() if n not in seals})
if len(sys.argv)>2:progress('REVIEW_'+g.upper(),**prog)
