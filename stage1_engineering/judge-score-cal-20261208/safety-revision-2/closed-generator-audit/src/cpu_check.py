"""Reject source-data and network access while rebuilding and verifying the metadata-only amendment."""
import sys
from pathlib import Path
from packet import OUT
forbidden=('/data/', '/private/held', '/private/train-truth', '/raw/', '/gpu/', '/dev/nvidia')
denied=[]
def observe(event,args):
    if event in ('socket.connect','subprocess.Popen','os.system'):
        raise PermissionError('external execution disabled')
    if event=='open' and isinstance(args[0],(str,bytes)):
        path=str(Path(args[0].decode() if isinstance(args[0],bytes) else args[0]).resolve())
        if any(k in path for k in forbidden) or Path(path).name in ('ids.bin','mask.bin','truth.json','held-mapping.json'):
            denied.append(True)
            raise PermissionError('instance or GPU access disabled')
sys.addaudithook(observe)
import prepare
import verify
prepare.main()
verify.main()
assert not denied
prepare.save(OUT/'checks/cpu.json',dict(status='PASS',instance_files_opened=0,instance_open_attempts=0,
    restricted_paths_and_network_guard=True,research_model_calls=0,gpu_seconds=0,protocol_sha256=prepare.pin(OUT/'protocol-supplement.json')))
print('PASS: source provenance, two source-only votes, sealed scope, all gate and mask invariants, stage and byte-binding guard; zero instance opens.')
