"""CPU-only, non-mutating recheck on a sealed run. Without --full, reuse the independent raw decode."""
import sys,tempfile,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
os.environ['CUDA_VISIBLE_DEVICES']=''
os.environ['NVIDIA_VISIBLE_DEVICES']='none'
os.environ['HF_HUB_OFFLINE']='1'
os.environ['TRANSFORMERS_OFFLINE']='1'
os.environ['TOKENIZERS_PARALLELISM']='false'
from base import *
import traces,score,replay
from jobs import interface
def main():
    clear_devices();verify_pin()
    src=D/'tables';evidence=read(src/'verification.json')
    for sub in ['statistics','seals']:
        top=D/'seals'if sub=='seals'else src
        for fn,sha256 in evidence[sub].items():ensure(hashfile(top/fn)==sha256,fn)
    ensure(evidence['protocol']==pin()and evidence['review_archive']==hashfile(D/'review/votes.jsonl'))
    ui=interface()
    pg=read(PRIV/'program.json')
    td,chosen,focus=traces.calculate(ui,read(D/'seals/blind-index.json'),read(D/'seals/sample-index.json'),
        read(PRIV/'questions.json'),pg,read(PRIV/'human.json'))
    ensure(dict(typed=td,chosen=chosen,human=focus)==read(D/'seals/text-analysis.json'))
    ix,_,_=traces.draw(pg,chosen)
    ensure({chosen[k]for k in ix}==set(read(PRIV/'review-map.json').values()))
    with tempfile.TemporaryDirectory() as name:
        tmp=Path(name);score.OUT=tmp;replay.OUT=tmp
        if '--full' in sys.argv:
            replay.independently_decode()
        else:
            (tmp/'independent-raw.json').symlink_to(src/'independent-raw.json')
        score.primary();replay.verify_metrics()
        check=read(tmp/'verification.json')
        ensure({k:v for k,v in evidence.items()if k!='utc'}=={k:v for k,v in check.items()if k!='utc'})
    print('Verified',evidence['protocol'],evidence['thresholds'],'raw replay'if '--full'in sys.argv else 'sealed replay')
if __name__=='__main__':main()
