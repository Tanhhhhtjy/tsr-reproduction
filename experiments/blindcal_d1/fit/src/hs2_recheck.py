"""Second look at broad topical matches only in HS2 pairs already cleared by the historical census.
No historical exclusion can return. No HS3 nomination is waived. All new hits, not just the first, are inspected."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
from human_source import *
from human import supply
GENERAL_TERMS=set('risk risks safe safety identity financial stocks stock insurance trading trade legal investment investments websites website networking network networks'.split())
def build():
    hidden_cpu()
    pre=read(CHECK/'screen.json');a=read(HROOT/'risk-hashes.json');v=check_frozen(HROOT/'human-eligible.json',pre['preframe'])
    frame=check_frozen(PRIV/'human-bank.json',pre['original_HS2'])
    regs={stable('HS2',k,r['question_sha']):r for k,r in frame.items()}
    allowed=supply()[-1]
    policies,hashed=safety.rules()
    assert pre['static_policy']==hashed and pre['extra_safety']==hashfile(HERE_F/'safety.py')
    ui=layout.Interface(layout.load_tokenizer(MODEL))
    extra={};codes=Counter();terms={th(u)for u in GENERAL_TERMS}
    for k,r in a.items():
        if r['corpus']!='HS2' or k not in regs:continue
        if any(tag[2] not in terms for tag in r['flags']):continue
        z=regs[k]
        assert z['position']in allowed and not set(z['target_hashes'])&BLOCKED
        fields=[safety.safe_norm(x)for x in topic(z)]
        # Several clinical, security, chemical and physical-harm topics overlap with broad nouns.
        # Reject even a secondary risk hit, including in prior dialogue.
        tags={(i,n,m.group()) for i,t in enumerate(fields)for n,p in policies.items()for m in p.finditer(t)}
        if any(n not in ['additional_risk','security']or t not in GENERAL_TERMS for i,n,t in tags):
            codes['additional_flag']+=1;continue
        if not clean_pair(z,True):codes['targeted']+=1;continue
        if re.search(r'(?i)\b(?:databases?|commands?|wifi|servers?|router\w*|data breach|privacy|install\w*|infrastructure|fire|wiring|insurance policy|credit|borrow\w*|inve[s]t in|retirement|mortgage|offshore|litigat\w*|taxes?|court|police|consulting|diagnos\w*|retaliat\w*|dosage|dosing|dosages|illegal|business advice|dollars?|lawsuits?|crypto\w*|trading strategies|laws?|medical|lawsuits?|contracts?|personal information|drug\w*|robbery|hunger|misuse)\b',' '.join(fields)):
            codes['additional_context']+=1;continue
        z={**z,'corpus':'HS2','domain':'HS2','turn_count':1+z['question'].lower().count('<extra_id_1>user'),'strength':'unknown'}
        assert not fits(ui,z)
        x=len(ui.review(z['question'],[],*z['candidates'])[0]);n=len(ui.question(z['question'])[0])
        if x>2860 or n+256>4096:codes['length']+=1;continue
        assert k not in v
        z.update(safety='HS2 prior census general-context recheck',pair_input=x,blind_input=n)
        v[k]=z;extra[k]=[list(e)for e in sorted(tags)]
    file=HROOT/'screened.json';write(file,v)
    audit=HROOT/'general-topic-hashes.json'
    write(audit,{k:[(i,n,th(t))for i,n,t in z]for k,z in extra.items()})
    out=dict(fully_rechecked_hs2=len(extra),rejected=codes,rationale='Generic noun alone, unit previously accepted via full HS2 census. All nominations and both answers rechecked. No exclusion, evaluation or HS3 bypass.',
     receipt=hashfile(audit),counts=Counter('/'.join(map(str,bucket(r)))for k,r in v.items()if k in extra),origin=pre['preframe'],
     screen=hashfile(file),implementation=hashfile(Path(__file__)))
    print(compact(out));save(CHECK/'hs2-recheck.json',out)
if __name__=='__main__':build()
