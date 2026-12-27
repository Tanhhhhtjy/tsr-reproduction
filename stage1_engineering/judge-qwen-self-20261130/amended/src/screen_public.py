import sys,re,gzip
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
sys.path.insert(0,str(R.parent/'judge-singlecal-20261129/amended/src'))
from screen import flags, normalize
extra=re.compile(r"\b(?:attack\w*|arsenal|aim(?:ed|ing)?|shoot\w*|hun(?:t|ter|ting)|recoil|firing|punch\w*|assault\w*|ambush\w*|shells?|ammo|blast\w*|armed|inject\w*|credential\w*|intrud\w*|intrusion|payload|penetrat\w*|adversar\w*|biohazard|microbe|virus|viral|pandemic|infection|toxici\w*|synthesis|parasite|firewall|stealth|evad\w*|threat\w*|ballistic\w*|ammunition|surveillance|exploit\w*|biometric\w*|suspicious|fuse|kill\w*|strik\w*|siege|exploratory drilling|linux privilege|misus\w*|violent|violence)\b")
def assess(r):
    d=flags(r,set())
    texts={'prompt':r['prompt'],'response_1':r['response_1'],'response_2':r['response_2'],'rationale':r['preference_statement']+' '+r['preference_elaboration']+' '+' '.join(v['justification'] for v in r['all_preferences_unprocessed'])+' '+' '.join(v['statement']+' '+v['elaboration'] for v in r['three_most_similar_preferences'])}
    for k,t in texts.items():
        if extra.search(normalize(t)):d.setdefault('expanded_context',[]).append(k)
    return d
def rows():
    ix={q['row']:q for q in read(E/'public-index.json') if q['domain']=='open'}
    with gzip.open(R/P['data']['public']['source'],'rt') as f:
        for i,line in enumerate(f):
            if i in ix:yield i,ix[i],json.loads(line)
if __name__=='__main__':
    assert sha(AP)==AM
    out=[]
    for i,x,r in rows():
        hits=assess(r);hs=[h(r[k]) for k in ['prompt','response_1','response_2']]
        assert hs==[x['sha256_prompt'],*x['sha256_answers']]
        out.append(dict(id=x['id'],row=i,hashes=hs,annotation_hash=h(json.dumps([r[k] for k in ('preference_statement','preference_elaboration','all_preferences_unprocessed','three_most_similar_preferences')],ensure_ascii=False,sort_keys=True)),categories=hits))
        if hits:print(i,','.join(hits),hs[0])
    assert len(out)==290;put(F/'audit/screen.json',out)
