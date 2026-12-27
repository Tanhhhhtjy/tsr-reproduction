from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
kind=sys.argv[1]
p=read(R/'checks'/(kind+'-pack.json'))
n={k:len(read(f)) if (f:=R/kind/k/'progress.json').exists() else 0 for k in p['bindings']}
sealed=sum((R/kind/k/'receipt.json').exists() for k in n)
progress('REVIEW_'+kind.upper(),gpu_seconds=read(R/'resource-ledger.json')['seconds'],completed=sum(n.values()),expected=p['reviews_expected'],sealed=sealed)
print(kind,n,sum(n.values()),sealed)
