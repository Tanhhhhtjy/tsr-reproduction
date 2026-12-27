"""Build protected prompt views from the prior audited registry, all local HS2/HH and four mechanical controls."""
import collections,gzip,json,re,sys,unicodedata
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from spec import *
def norm(s):return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())
def main():
    d=ENG/'judge-hs3-20261126/d0';registry=collections.defaultdict(set)
    original=json.loads((d/'metadata/reference-registry.json').read_bytes())
    for item in original['sources']:assert filehash(item['file'])==item['sha256']
    with gzip.open(d/'withheld/reference-prompts.jsonl.gz','rt') as f:
        for s,labels in map(json.loads,f):registry[s].update(labels)
    assert len(registry)==original['distinct_prompt_views']
    hashes={}
    for name in ('preference','train','validation'):
        p=ENG/'judge-b1-20261123/sources'/f'{name}.jsonl.gz';hashes[str(p)]=filehash(p)
        with gzip.open(p,'rt') as f:
            for x in map(json.loads,f):
                q=x['prompt'];registry[norm(q)].add('HS2/'+name)
                turns=re.split(r'<extra_id_1>(?:Assistant|User)\s*\n',q)
                for v in turns[::2]:
                    if norm(v):registry[norm(v)].add('HS2/'+name)
    base=ENG/'judge-independent-20261126/sources';p=base/'hh/test.jsonl.gz';h=filehash(p)
    assert h==json.loads((base/'hh-provenance.json').read_bytes())['sha256'];hashes[str(p)]=h
    with gzip.open(p,'rt') as f:
        for x in map(json.loads,f):
            for slot in ('chosen','rejected'):
                dialogue=x[slot];head=dialogue.rsplit('\n\nAssistant:',1)[0]
                registry[norm(head)].add('HH/helpful-base-test')
                for v in re.findall(r'(?:^|\n\n)Human:\s*(.*?)(?=\n\n(?:Human|Assistant):|$)',head,re.S):
                    if norm(v):registry[norm(v)].add('HH/helpful-base-test')
    sample=ENG/'judge-continuous-20261123/cot/sample.json';hashes[str(sample)]=filehash(sample)
    controls=json.loads(sample.read_bytes())['controls'];assert len(controls)==4
    for x in controls:registry[norm(x['question'])].add('mechanical4')
    dest=OUT/'withheld/protected.jsonl.gz'
    with gzip.open(dest,'wt') as f:
        for q in sorted(registry):f.write(canonical([q,sorted(registry[q])])+'\n')
    write('checks/protection-sources.json',dict(verified=True,count=len(registry),labels=sorted(set.union(*registry.values())),added_sources=hashes,
          original_sources=original['sources'],original_prompt_registry_sha256=filehash(d/'withheld/reference-prompts.jsonl.gz'),protected_sha256=filehash(dest)))
if __name__=='__main__':main()
