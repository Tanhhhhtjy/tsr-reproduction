"""Choose actual training-side HS2 directions by fixed, response-blind question criteria."""
import gzip
import hashlib
import re
import json
from rules import HOME,OLD,read,save,sha

def main():
    slots={h["row"]:h for b in read(OLD/"private/blocks.json") for h in b["human"] if h["safety_mask"]}
    prompts=HOME.parent/"judge-b1-20261123/sources/preference.jsonl.gz"
    # Uniquely keyed arithmetic/retrieval/classification tasks are not admitted as OPEN.
    creative=re.compile(r"\b(?:write|create|compose|tell(?: me)?|draft|invent|come up with)\b[^.!?\n]{0,75}\b(?:poem|story|song|poetry|fairy tale|joke|dialogue|slogan|speech|haiku|letter|limerick)\b",re.I)
    excluded=re.compile(r"\b(?:classify|reproduce|verbatim|correct answer|function|source code|calculate|extract|solve|translate|summarize the following)\b",re.I)
    pool=[]
    with gzip.open(prompts) as f:
        for i,line in enumerate(f):
            if i not in slots:continue
            q=json.loads(line)["prompt"].strip()
            if not creative.search(q) or excluded.search(q):continue
            h=hashlib.sha256(q.encode()).hexdigest()
            key=hashlib.sha256(("VerifyCal/OPEN/train-only/20261207/"+str(i)).encode()).hexdigest()
            pool.append((key,i,h))
    chosen=[];seen=set()
    for key,i,h in sorted(pool):
        if h in seen:continue
        seen.add(h)
        chosen.append(dict(row=i,position=slots[i]["position"],question_sha256=h,
                           directions=[f"{slots[i]['position']:04d}-{j}" for j in (0,1)]))
        if len(chosen)==48:break
    if len(chosen)!=48:raise ValueError("insufficient disjoint OPEN prompts")
    save("checks/open-kl-anchors.json",dict(source_sha=sha(prompts),n_pairs=48,directions=96,
        origin="safe direct-vote HS2 training only; fixed question-only creative-task screen, verify all question labels at D0; no fallback to program or dialogue; source row binds direct vote; direction IDs follow original labelkey(position,slot)",rows=chosen))
if __name__=="__main__":main()
