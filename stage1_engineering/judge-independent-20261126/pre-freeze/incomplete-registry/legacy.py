"""Recheck the frozen frame against archived historical copies, without replacing any item."""
import gzip,re,sys
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from frame import *
def main():
    isolate()
    rr=read(OUT/'holdout.json')['rows'];assert len(rr)==400
    docs=defaultdict(set);answers=defaultdict(set)
    for r in rr:
        for x in views([(t['role'],t['content']) for t in turns(r['prompt'])]):docs[x].add(r['row'])
        for v in (r['response_1'],r['response_2']):answers[key(norm(v))].add(r['row'])
    R=Reference();base=ROOT/'tsr-collab-qst137-20261108'
    files=[p for p in base.rglob('*') if re.fullmatch(r'(?:[01]_(?:chosen|rejected|future)_judgement|model_outputs)\.json(?:\.gz)?',p.name)]
    counts={};hits_found=[]
    for p in sorted(files):
        R.reg(p)
        if p.suffix=='.gz':
            with gzip.open(p,'rt') as f:r=json.load(f)
        else:r=read(p)
        label=str(p.relative_to(base));counts[label]=len(r)
        for row in r:
            if 'responses' in row:R.text(row['responses'],label);R.prompt(row['prompt'],label)
            else:R.text(row['output'],label);R.prompt(row['instruction'],label)
    for p in (ENG/'judge-calibration-20261121').glob('*-pairs.json'):
        R.reg(p)
        for r in read(p):
            R.prompt(r['prompt'],'old mechanical diagnostic');R.text([r['positive'],r['negative']],'old mechanical diagnostic')
    for h,rs in answers.items():
        if h in R.answers:hits_found.append({'answer_hash':h,'hh_rows':sorted(rs),'files':sorted(R.answers[h])})
    d=list(docs);g=[grams(s) for s in d];freq=Counter();inv=defaultdict(list)
    for z in g:freq.update(z)
    for i,z in enumerate(g):
        for t in prefix(z,freq):inv[t].append(i)
    for s,names in R.docs.items():
        z=grams(s)
        for i in {q for t in prefix(z,freq) for q in inv.get(t,())}:
            if 5*min(len(z),len(g[i]))>=4*max(len(z),len(g[i])) and hits(z,g[i]):
                hits_found.append({'prompt_hash':key(s),'hh_rows':sorted(docs[d[i]]),'files':sorted(names)})
    write(OUT/'checks/legacy.json',dict(passed=not hits_found,files=R.files,reference_rows=counts,reference_prompts=len(R.docs),
      reference_answer_hashes=len(R.answers),hits=hits_found,frozen_pairs=len(rr),holdout_sha256=sha(OUT/'holdout.json')))
if __name__=='__main__':main()
