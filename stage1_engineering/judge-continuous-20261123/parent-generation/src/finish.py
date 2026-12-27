"""Finalize in dependency order, offline on CPU. Invoke after the GPU ledger closes."""
import subprocess
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from paths import CPU, OUT, PY, SRC, load, put, sha
from runner import environment, progress

def main():
    ledger = load(OUT/'generation-ledger.json')
    assert all((OUT/'runs'/arm/'generation-complete.json').is_file() for arm in ['P','L'])
    env = environment()
    steps = [(PY, SRC/'check_tokens.py', []), (CPU, SRC/'score.py', []),
             (CPU, OUT/'prepare_packets.py', []), (CPU, OUT/'prepare_packets.py', ['--check'])]
    for idx,(exe, src, args) in enumerate(steps,1):
        log = OUT/'logs'/f'cpu-{idx}-{src.stem}.log'
        with log.open('a') as stream:
            run = subprocess.run([str(exe),'-IBu',str(src),*args], cwd=OUT, env=env, stdout=stream, stderr=subprocess.STDOUT)
        if run.returncode:
            raise RuntimeError(f'CPU step {idx} failed, exit {run.returncode}: {log}')
    manifest=load(OUT/'prep-verification.json')
    assert manifest['generation_summary_sha256']==sha(OUT/'generation-summary.json')
    assert manifest['records_per_packet']==400 and manifest['marker_hits']==manifest['prior_packet_id_overlap']==0
    for reviewer in ('a','b'):
        name='reviewer-'+reviewer+'.jsonl'
        assert manifest['packet_sha256'][name]==sha(OUT/'packets'/name)
    budget = load(OUT/'input-lock.json')
    progress(dict(fits=budget['imported_fits']), 'raw scores and blind packets verified', after='main assigns the two independent reviews')
    final = load(OUT/'progress.json')
    final.update(completed_generations={'P':200,'L':200},verified_packets=2,cumulative_gpu_hours=ledger['cumulative'],
                 summary_sha256=manifest['generation_summary_sha256'], prep_verification_sha256=sha(OUT/'prep-verification.json'))
    put(OUT/'progress.json', final)
    print(final['prep_verification_sha256'])

if __name__=='__main__':
    main()
