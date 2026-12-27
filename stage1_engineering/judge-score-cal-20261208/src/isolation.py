"""A fresh worker is confined to the specific files its stage requires."""
from pathlib import Path
import os,sys
from core import HOME,DIRECT
sys.path.insert(0,str(DIRECT/'resume/src'))
from isolate import restrict

def confine(allowed,denied_witness):
    # Caller supplies individual model/runtime/input paths, never a common project root.
    resolved=[Path(p).resolve() for p in allowed]
    for p in resolved:
        if p==HOME or p in HOME.parents:raise ValueError('overbroad allowlist')
    for p in map(Path,denied_witness):
        if any(p.resolve().is_relative_to(q) for q in resolved) or not p.is_file():
            raise ValueError('invalid isolation canary')
    abi=restrict(resolved)
    for p in denied_witness:
        try:
            with open(p,'rb'):pass
        except PermissionError:continue
        raise RuntimeError('readable forbidden canary')
    return abi
