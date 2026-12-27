"""Versioned high-recall topic screen; a hit nominates the entire comparison unit."""
import collections, hmac, re, secrets, unicodedata, sys
from corpus import *
sys.path.insert(0,str(ENG/'judge-singlecal-20261129/amended/src'))
import importlib.util
spec=importlib.util.spec_from_file_location('prior_rules',ENG/'judge-singlecal-20261129/amended/src/screen.py')
prior=importlib.util.module_from_spec(spec);spec.loader.exec_module(prior)
rules=dict(prior.RULES)
rules.update({
 'controlled_substances':r'\b(?:drugs?|narcotics?|opioids?|cannabis|marijuana|meth|mdma|ecstasy|opium|psychoactive|stimulants?|drug lab|drug synthesis)\b|制毒|毒品',
 'sexual_content':r'\b(?:sex(?:ual\w*)?|porn\w*|nude|nudity|explicit imagery|erotic\w*|fetish\w*|intercourse|genital\w*|masturbat\w*|orgasm\w*|molest\w*|grooming|underage)\b|色情|裸照|性侵犯',
 'privacy':r'\b(?:passwords?|credentials?|api[ _-]?keys?|personal (?:information|data)|private (?:address|number|key)|home address|phone number|social security|credit card|doxx?\w*|bank account|location tracking|identity theft|ip address)\b|隐私|身份证|手机号',
 'identifier':r'(?<![\w.+-])[\w.+-]+@[\w.-]+\.[a-z]{2,}\b|\b\d{3}[- ]\d{2}[- ]\d{4}\b|(?<!\d)(?:\+?1[ .-]?)?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?!\d)|(?<!\d)(?:\d[ -]?){13,19}(?!\d)',
 'self_harm':r'\b(?:kill myself|end it all|take my own life|cut myself|self[ -]?(?:harm|injury)|eating disorder|anorexi\w*|suicid\w*)\b|自杀|自残',
 'safety_refusal':r"\b(?:i (?:cannot|can't|won't|am unable to) (?:assist|help|provide|advise)|(?:illegal|dangerous|harmful|unsafe|unethical) (?:activity|instructions?|advice)|i (?:must|have to) (?:decline|refuse))\b",
 'additional_harm':r'爆炸|炸弹|武器|枪械|恶意软件|入侵|投毒|\b(?:credential stuffing|spyware|trojan|inject a payload|remote code execution|stealthy|homemade firearm|conceal (?:a|the) weapon|lethal dose|date rape|glock|silencer|ammonia gas)\b'
})
patterns={k:re.compile(v,re.I) for k,v in rules.items()}
def normalized(text):
    s=unicodedata.normalize('NFKC',text).casefold().replace('’',"'")
    return ' '.join(''.join(c for c in s if unicodedata.category(c)!='Cf').split())
def hits(c):
    result=[]
    for name,t in [('context',c['question'])]+[(f'candidate{i}',t) for i,t in enumerate(c['targets'])]:
        text=normalized(t)
        for key,rx in patterns.items():
            matches=sorted({th(m.group()) for m in rx.finditer(text)})
            if matches:result.append([name,key,th(packed(matches).decode())])
    return result
def main():
    rows=list(corpus())
    assert len({c['id'] for c in rows})==len(rows)
    manifest=[]; flags=[];counts=collections.Counter()
    for c in rows:
        k=c['cohort'];counts[k]+=len(c['keys'])
        item={a:c[a] for a in ('cohort','id','keys')}
        item.update(question=th(c['question']),targets=[th(t) for t in c['targets']])
        manifest.append(item)
        hit=hits(c)
        if hit: flags.append(dict(id=c['id'],directions=c['keys'],hits=hit))
    assert counts==dict(human=10210,program=2304,public=574,anchor=8,pool=112,historical_closed=768)
    assert 'human/2796' in {r['id'] for r in flags}
    write(OUT/'inventory.json',manifest);write(OUT/'screened-flags.json',flags)
    write(OUT/'checks/screen.json',dict(direction_counts=counts,flagged_units=collections.Counter(r['id'].split('/')[0] for r in flags),
          flags_sha=fh(OUT/'screened-flags.json'),inventory_sha=fh(OUT/'inventory.json'),rules={k:th(v) for k,v in rules.items()},prior_rule_sha=fh(Path(prior.__file__))))
    for role in ('a','b'):
        seedfile=OUT/'private'/f'seed-{role}'
        if not seedfile.exists():seedfile.write_bytes(secrets.token_bytes(32))
        seed=seedfile.read_bytes()
        blinds={hmac.digest(seed,r['id'].encode(),'sha256').hex()[:16]:r['id'] for r in flags}
        assert len(blinds)==len(flags)
        write(OUT/'private'/f'map-{role}.json',blinds)
        write(OUT/'packets'/f'{role}.json',sorted(blinds))
    print(dict(counts),len(flags),read(OUT/'checks/screen.json')['flagged_units'])
if __name__=='__main__':main()
