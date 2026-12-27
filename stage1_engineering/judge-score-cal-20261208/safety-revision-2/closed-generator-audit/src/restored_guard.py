"""Hash-bound admission after acceptance. The sealed cohort can enter only evaluate."""
from pathlib import Path
import sys
from packet import OUT, ROOT, checksum
from prepare import read, rel

V2=OUT.parent
sys.path.insert(0,str(V2/'src'))
from admission import Admission as PreviousAdmission

class Admission(PreviousAdmission):
    @classmethod
    def from_seal(cls, expected_sha256):
        path=OUT/'protocol-supplement.json'
        if not expected_sha256 or checksum(path.read_bytes())!=expected_sha256:
            raise PermissionError('unapproved supplement')
        protocol=read(path)
        if protocol['route']!='CLOSED_INPUT_CLEARED_PENDING_MAIN_ACCEPTANCE':
            raise PermissionError('template audit incomplete')
        # Pin the previous guard and all other inherited artifacts before admitting any new key.
        previous=PreviousAdmission.from_seal('8194faa8310483a4a5908efafa91cf063019d7909a399bebaaaddef1e2ffbeaa')
        parent=read(ROOT/protocol['parent'])
        inputs={**parent['evidence'],**protocol['evidence']}
        for name,sha in inputs.items():
            if checksum((ROOT/name).read_bytes())!=sha:
                raise PermissionError('safety dependency changed')
        inv=read(V2/'private/inventory.json')
        excluded=set(read(OUT/'exclusions.json')['excluded_units'])
        guard=cls([dict(u,id=k) for k,u in inv.items() if not k.startswith('legacy_')],excluded)
        allowed=set(read(OUT/'closed-directions.json')['released_directions'])
        if set(guard.index)!=set(previous.index)|allowed or set(previous.index)&allowed:
            raise PermissionError('admission delta mismatch')
        return guard
