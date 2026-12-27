"""Read counts only. Never join ballots until all sealed."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
x=read(R/'checks/pack.json')
v={n:len(read(f)) if (f:=R/'review'/n/'progress.json').is_file() else 0 for n in x['bindings']}
n=sum(v.values())
closed=sum((R/'review'/k/'receipt.json').exists() for k in v)
progress('REVIEW_SEALED' if closed==6 else 'INDEPENDENT_REVIEW',votes_expected=x['blind_votes'],votes_recorded=n,reviewers_sealed=closed,gpu_seconds=read(R/'resource-ledger.json')['seconds'])
print(n,closed,v)
