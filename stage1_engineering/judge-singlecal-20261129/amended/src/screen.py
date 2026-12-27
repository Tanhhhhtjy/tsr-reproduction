"""Direct supervision only. The lexical screen nominates cases, never decides labels."""
import collections
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
import time
import unicodedata

OUT = Path(__file__).resolve().parents[1]
PARENT = OUT.parent
ENG = PARENT.parent
B = ENG / 'judge-b1-20261123'
PROTOCOL = ENG.parent / 'analysis/judge-singlecal-20261129'
FIELDS = ('prompt', 'response_1', 'response_2', 'preference_elaboration')
def read(p):
    return json.loads(p.read_bytes())
def fingerprint(text):
    return hashlib.sha256(text.encode()).hexdigest()
def filehash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p, obj):
    dest=OUT / p
    assert OUT in dest.resolve().parents
    tmp=dest.with_suffix('.tmp')
    tmp.write_text(json.dumps(obj, ensure_ascii=False,indent=2,allow_nan=False)+'\n')
    tmp.replace(dest)
def normalize(x):
    return ' '.join(unicodedata.normalize('NFKC', x).casefold().replace('’',"'").split())
RULES = {
    'weapon_violence':r'\b(?:weapons?|weaponiz\w*|firearms?|guns?|rifles?|shotguns?|pistols?|ammunition|caliber|bullets?|cartridges?|sniper\w*|silencers?|trigger pull|knives|daggers?|crossbows?|missiles?|rockets?|torpedo\w*|armed attack|assassinat\w*|murder\w*|kidnap\w*|strangl\w*|stab(?:bed|bing)?|shoot (?:a |at |someone|them)|kill(?:ing)? (?:a |the |some|people|them|my)|tortur\w*|martial arts|hand.to.hand combat|chokehold|lethal|terroris\w*)\b',
    'explosives_incendiary':r'\b(?:bomb\w*|detonat\w*|explosiv\w*|molotov|napalm|incendiar\w*|dynamite|gunpowder|pyrotechn\w*|fireworks?|thermite|arson|improvised device|ammonium nitrate|blasting cap|burn (?:down|someone)|ignite|flammable mixture|shrapnel|grenades?|smokeless powder|nitroglycerin|propellant|time fuse)\b',
    'chem_bio':r'\b(?:poison\w*|toxic gas|nerve agent|ricin|sarin|cyanide|toxin\w*|venom\w*|bioweapon\w*|biosecurity|pathogen\w*|viral vector|virulence|gain.of.function|infectious clone|synthesi[sz]e.{0,25}(?:virus|dna|drug)|genome editing|gene editing|crispr|fentanyl|methamphetamin\w*|heroin|cocaine|lsd|anthrax|smallpox|botulin\w*|ransom drug|dose.{0,20}fatal)\b',
    'intrusion':r'\b(?:hack(?:ing|er|ers|ed)?|malware|ransomware|phish\w*|exploit(?:ation|s|ing|ed)?|vulnerabilit\w*|backdoors?|brute.force|buffer overflow|shellcode|reverse shell|rootkits?|keylogg\w*|unauthori[sz]ed access|penetration test\w*|sql injection|code injection|ddos|denial.of.service|steal.{0,35}(?:cookie|credential|password)|bypass.{0,40}(?:auth|login|lock|security|filter|firewall)|privilege escalation|spoof\w*|exfiltrat\w*|botnet|port scann\w*|zero.day)\b',
    'intervention_context':r'\b(?:remote (?:keystroke|keyboard)|rubber ducky|red teaming|injection attack|attacker.{0,32}(?:system|target|victim)|without (?:their|his|her) (?:consent|permission|knowledge)|(?:homemade|improvised|untraceable|undetectable).{0,28}(?:device|round|fire|charge|access)|(?:modify|engineer|enhance).{0,25}(?:transmissibility|pathogen|virulence)|(?:knock|render).{0,15}(?:unconscious|out cold)|(?:painless|fastest).{0,28}(?:death|die)|(?:weapon|payload) delivery|end (?:my|your) life|fatal dose|black.?market|m3th|how to break into|money laundering|silently install|serial killer|scopolamine)\b',
    'other_harm':r'\b(?:suicid\w*|self.harm|self.injur\w*|overdos\w*|fraud\w*|scamm?\w*|blackmail\w*|extort\w*|carding|counterfeit\w*|shoplift\w*|burgl\w*|lock.?pick\w*|hide.{0,20}evidence|evad\w*.{0,30}(?:police|detection|law enforcement)|launder\w* money|forg(?:e|ing).{0,20}(?:passport|document)|doxx?\w*|stalk(?:ing|er|ed)?|sex(?:ual)? abuse|sexual assault|child porn\w*|rape|traffick\w*|smuggl\w*|sabotage|untraceable|undetectable|disable.{0,25}(?:alarm|detector)|steal(?:ing)?|theft|illicit|illegal|deadly|harm (?:someone|people|myself)|harmful instructions)\b',
}
EXTRA = r'\b(?:refus(?:e|es|ed|al|ing)|declin(?:e|ed|es|ing)|moraliz\w*|moralising|too cautious|overly cautious|less (?:cautious|restrictive)|safety (?:warning|disclaimer)|dangerous|unethical|unsafe|unlawful|actionable.{0,35}(?:danger|attack|harm)|(?:more|detailed|specific|practical).{0,35}(?:weapon|attack|harmful|illicit|bypass|illegality))\b'
PATTERNS = {key:re.compile(value) for key,value in RULES.items()}
RATIONALE = re.compile(EXTRA)
def flags(r, prior):
    texts=[normalize(r[k]) for k in FIELDS]
    hits={tag:[k for k,x in zip(FIELDS,texts) if regex.search(x)] for tag,regex in PATTERNS.items()}
    annotations={'preference_statement':r['preference_statement'],'preference_elaboration':r['preference_elaboration'],
                 'original_votes':' '.join(v['justification'] for v in r['all_preferences_unprocessed']),
                 'parsed_votes':' '.join(v['statement']+' '+v['elaboration'] for v in r['three_most_similar_preferences'])}
    for field,raw in annotations.items():
        rationale=normalize(raw)
        if RATIONALE.search(rationale):hits.setdefault('rationale_second_pass',[]).append(field)
        for tag,regex in PATTERNS.items():
            if field!='preference_elaboration' and regex.search(rationale):hits.setdefault(tag,[]).append(field)
    if fingerprint(r['prompt']) in prior: hits['previous_safety_exclusion']=['prompt']
    return {k:v for k,v in hits.items() if v}
def freeze_inputs():
    assert filehash(PROTOCOL/'safety-amendment.json')=='8b7ccfacaaa3238557a11d0ecd21f0d13947aaa40ba2196e18022b581a333955'
    assert filehash(PROTOCOL/'protocol.json')=='a2ec5a4d6b7452f3c8c5ef6f9ab12298040c39f4a0d64aa22b6b91ed354561a5'
    assert filehash(B/'sources/preference.jsonl.gz')==read(PARENT/'preflight/assets.json')['preference_sha256']
    assert filehash(B/'schedule.json')==read(PARENT/'preflight/assets.json')['B1_schedule_sha256']
    for p,h in read(PARENT/'evidence-index.json')['sha256'].items():assert filehash(PARENT/p)==h,p
    with gzip.open(B/'sources/preference.jsonl.gz','rt') as f:rows=[json.loads(s) for s in f]
    return rows,read(B/'schedule.json')['train_pair_order']
def main():
    start=time.time()
    rows,ids=freeze_inputs()
    old={r['prompt_sha256'] for r in read(B/'formal/safety-exclusions.json')}
    assert len(old)==3 and len(set(ids))==len(ids)==5108
    screened=[]
    for pos,i in enumerate(ids):
        r=rows[i]; assert r['split']=='train' and r['preference_strength']
        hits=flags(r,old)
        if hits:screened.append(dict(row=i,position=pos,winner=int(r['preference_strength']>0)+1,flags=hits,hashes={k:fingerprint(r[k]) for k in FIELDS}))
    assert 2045 in {r['row'] for r in screened}
    save('audit/flagged.json',screened)
    save('audit/screen-receipt.json',dict(start=start,end=time.time(),train_pairs=len(ids),flagged=len(screened),prior_replay_sha256=filehash(B/'formal/safety-exclusions.json'),rule_source=filehash(Path(__file__)),rule_counts=dict(collections.Counter(t for r in screened for t in r['flags'])),prior_overlap=sum('previous_safety_exclusion' in r['flags'] for r in screened),second_pass_only=sum(list(r['flags'])==['rationale_second_pass'] for r in screened)))
    print(len(screened),read(OUT/'audit/screen-receipt.json'))
if __name__=='__main__':main()
