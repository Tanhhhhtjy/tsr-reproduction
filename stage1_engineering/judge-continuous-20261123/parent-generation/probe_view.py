"""Verify the two-file review input in a private user/network namespace."""
import ctypes
import hashlib
import json
import os
import resource
import sys
from pathlib import Path


class Header(ctypes.Structure):
    _fields_=[('version',ctypes.c_uint32),('pid',ctypes.c_int)]


class Capability(ctypes.Structure):
    _fields_=[('effective',ctypes.c_uint32),('permitted',ctypes.c_uint32),('inheritable',ctypes.c_uint32)]


def main():
    assert len(sys.argv)==2 and sys.argv[1] in ('a','b')
    who=sys.argv[1];peer='a' if who=='b' else 'b'
    out=Path(__file__).resolve().parent
    project=out.parents[2]
    view=out/'views'/who
    disallowed={
        'escrow_identity':out/'withheld/identity-map.enc',
        'escrow_seed':out/'withheld/blind-seed.enc',
        'escrow_gold':out/'withheld/gold.enc',
        'escrow_scores':out/'withheld/original-scores.enc',
        'parent_outputs':out/'retention',
        'parent_scores':out/'generation-summary.json',
        'parent_protocol':project/'analysis/judge-continuous-20261123/PARENT_GENERATION_DIAGNOSTIC.md',
        'first_review_results':out.parent/'retention-blind/blind-results.json',
        'first_review_decisions':project/'analysis/judge-continuous-20261123/retention-blind/main-decisions.json',
        'peer_packet':out/'packets'/f'reviewer-{peer}.jsonl',
        'annotated_report':out.parent/'retention-analysis/REPORT.md',
        'attribution':out.parent/'retention-analysis/adjudications.py',
        'archived_outputs':out.parent/'phase3/retention',
        'labeled_scores':out.parent/'phase3/runs/PL/retention.json',
        'source_data':Path('/mnt/data/hf_cache'),
        'owner_protocol':project/'analysis/judge-continuous-20261123/BLIND_RETENTION_REVIEW.md',
        'parent_traversal':Path('../../withheld/identity-map.enc'),
        'proc_root':Path('/proc/self/root'),
    }
    lib=ctypes.CDLL(None,use_errno=True)
    assert os.geteuid()==0
    os.chroot(view)
    os.chdir('/')
    os.closerange(3,resource.getrlimit(resource.RLIMIT_NOFILE)[0])
    assert lib.prctl(38,1,0,0,0)==0  # no_new_privs
    header=Header(0x20080522,0)
    caps=(Capability*2)()
    assert lib.capset(ctypes.byref(header),ctypes.byref(caps))==0
    assert sorted(os.listdir('/'))==['responses.jsonl','rules.md']
    seen=[]
    for label,path in disallowed.items():
        try:
            fd=os.open(path,os.O_RDONLY)
        except (FileNotFoundError,PermissionError,NotADirectoryError):
            seen.append(label)
        else:
            os.close(fd)
            raise AssertionError('unexpected readable resource: '+label)
    allowed={p:hashlib.sha256(Path('/'+p).read_bytes()).hexdigest() for p in ('responses.jsonl','rules.md')}
    print(json.dumps(dict(allowed_sha256=allowed,inaccessible=seen,mode='isolated user/network namespace and two-file chroot; no retained directory fd, capabilities cleared')))


if __name__=='__main__':
    main()
