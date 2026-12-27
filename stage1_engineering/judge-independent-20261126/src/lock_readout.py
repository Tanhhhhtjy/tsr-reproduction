import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
def main():
    isolate()
    lock=read(OUT/'checks/history-inputs.json');s=read(OUT/'checks/sample.json');extra=read(OUT/'checks/legacy.json')
    assert s['passed'] and extra['passed'];pin(OUT/'holdout.json',s['sample_sha256']);pin(OUT/'holdout.json',extra['holdout_sha256'])
    controls=ROOT/'analysis/judge-seqpair-20261121/protocol.json'
    ordered=sorted(read(B/'schedule.json')['validation_direct'],key=lambda i:key('independent-native-witness/'+str(i)))
    refs=ordered[:8]
    scripts=[SRC/n for n in ('history.py','frame.py','legacy.py','paths.py','model_eval.py','worker.py','run.py','verify.py','lock_readout.py')]
    freeze(OUT/'checks/readout-lock.json',dict(holdout=s['sample_sha256'],protocol=sha(DEC),controls=read(controls)['mechanical_controls'],
      control_source=sha(controls),reference_rows=refs,code={str(p):sha(p) for p in scripts},arms=['B0','L','PL'],
      stage0='All three models must reproduce archived logits, prefix, normalizer and Z exactly on eight prior public cases. Fixed four two-order arithmetic controls are measured for all models; PL is the only qualifying candidate, must get 4/4 in both orders; B0 and L are recorded references.',
      stage1='400 immutable, PL min Z .5 and mean .9, 320 strict cross-order agreements, strictly positive lower 95% paired accuracy gain, short >=.55 and above B0, long >=.80. Margin ties score wrong. Short/long use exact whole-response Unicode length; equal excluded from both and included overall.',
      bootstrap='historical paired prompt bootstrap, 1000 draws, seed 20261123, order statistics [24,974]'))
if __name__=='__main__':main()
