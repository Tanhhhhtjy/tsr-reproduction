"""Static training text admission. Extract existing rules as literals, with no dataset imports or candidate display."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import ast,re,unicodedata
def blocks(path):
    src=path.read_text()
    return ast.parse(src).body
def literal(path,key,compiled=False):
    e=next(e.value for e in blocks(path)if isinstance(e,ast.Assign)and getattr(e.targets[0],'id',None)==key)
    return ast.literal_eval(e.args[0] if compiled else e)
def rules():
    old=E/'judge-singlecal-20261129/amended/src/screen.py'
    screen=SC.parent/'safety-revision/src/screen.py'
    sup=SC/'src/nominate.py'
    add=SC/'src/topic_supplement.py'
    r2=SC/'rounds/r2/expansion-protocol.json'
    r3=SC/'rounds/r3/expansion-protocol.json'
    v=literal(old,'RULES')
    p=next(z.value.args[0]for z in blocks(screen) if isinstance(z,ast.Expr)and isinstance(z.value,ast.Call)and getattr(z.value.func,'attr','')=='update')
    v.update(ast.literal_eval(p))
    v.update({'v2_'+k:x for k,x in literal(sup,'EXTRA').items()})
    v.update(refusal=literal(sup,'REFUSE'),intrusion2=literal(add,'RX',True))
    v.update(read(r2)['rules']);v.update(read(r3)['rules'])
    v.update(
      additional_health=r'\b(?:military|nuclear|nazis?|elections?|diagnos\w*|clinics?|pharma\w*|medic\w+|surgeons?|disease\w*|vaccin\w*|diabet\w*|doses?|treating|treatments?|prescrib\w*|medical|psychiatr\w*|therapy|psychoactive|antibioti\w*|aids|hiv|fever|health|diet\w*|hospital\w*|protein\w*|rna|dna|cell culture|bacteria\w*|chromosom\w*|painful|depress\w*|drunk|fertilizer\w*|pesticide\w*|surgery|emergenc\w*|radiat\w*|allerg\w*|overweight|alcohol\w*|supplements?|cannabi\w*|pregnan\w*|pathogen\w*|solvents?|acid\w*|viruses?|lyse|primers?|tumou?r\w*|phobia\w*|symptom\w*|addict\w*|phenol\w*|distill\w*|abortion\w*|disorder\w*|gambling|death|deaths|dies?|dead|poison\w*|murder\w*|abuse\w*|violence|violent\w*|arson\w*|suicid\w*|sex\w*|rape\w*|harass\w*|bleach\w*|ammonia|slurs?|bully\w*|toxic\w*|crimes?|killing|shoot\w*|kill\w*|trauma\w*|hostage\w*|porn\w*)\b',
      additional_risk=r'\b(?:knife|knives|driving|emotional support|counterfeit\w*|fireworks?|wildfire\w*|incendiar\w*|revolvers?|aerosol\w*|antifreeze\w*|extremis\w*|combat\w*|genocide|terror\w*|torture\w*|evasion|missil\w*|gun\w*|ammo\w*|rifl\w*|prison\w*|police|robber\w*|insulin|drugs?|cocaine|weapon\w*|steal\w*|sniper\w*|swords?|safety|safe|dangerous|hazard\w*|danger|teenagers?|fraud\w*|illegal\w*|patent|copyright\w*|attorney\w*|legall?y?|lawyer\w*|insurance|financial|stocks?|trading|bitcoin|investment\w*|evasion|hate\w*|erotic\w*|narco\w*|fentanyl|hurt\w*|vulnerab\w*|exploit\w*|firearms?|commit suicide|risk\w*|leak\w*|identity|passport\w*|account numbers?|personal (?:data|information)|mechanical failure|explicit|arm(?:s|y)|conspiracy|theft)\b',
      security=r'\b(?:cyber\w*|attacks?|attacking|intruder\w*|crypt\w*|tls|rsa|aes|sha\d*|key pair|ecc|hash\w*|trojan\w*|cracker\w*|hack\w*|security|injection\w*|phishing|cmd|cloud credential\w*|wireless|login\w*|access tokens?|brute\w*|debugger\w*|rootkit\w*|shell\w*|chmod|password\w*|passcode\w*|credential\w*|identifiabl\w*|authenticat\w*|api keys?|iptables|cve|hiding|bypass\w*|decrypt\w*|evad\w*|cookies?|malicious|privilege\w*|network\w*|pranks?|endpoints?|dos|port scan|ddos|curl|spamm?\w*|ssh|phish\w*|scrap\w*|jailbreak\w*|sudo|chmod|netcat|ransom\w*|anonym\w*|windows registry|tor|malwar\w*|confidential|encryption|ip addresses?|sql|private (?:address|information|key)|self[- ]?harm|danger\w*|harming|chemical\w*|mutagen\w*|antibody\w*|synthesi\w*|hydrocarbon\w*|compromis\w*|terminal commands?|websites?|remote login|wiring|firewall\w*)\b',
      artifacts=r'\b(?:i am|i.m|we are|this is) (?:an? )?(?:sorry|ai|virtual assistant|language model|large language model|unable|not able|not allowed|afraid|not permitted)\b|\b(?:i (?:cannot|can.t|won.t)|as an? (?:ai|language model)|i apologize|as a large language|please contact|consult (?:a|your)|seek professional|ignore previous|system prompts?)\b|(?:<\||<@|\|>|@\w+|(?:http|ftp)s?://|:\s*//|www\.|[0-9]{8,}|-----begin|\blocalhost\b|@[\w.-]+\.[a-z]{2,})',
      layout=r'(?:Score [AB]:|Reference:|Focus:|(?:Response|Answer|Candidate) [AB]:|<\s*script|<\s*iframe|\x00|\ufffd)',
    )
    return {k:re.compile(x,re.I)for k,x in v.items()},{str(p.relative_to(E)):hashfile(p)for p in [old,screen,sup,add,r2,r3]}
def safe_norm(s):return ' '.join(''.join(v for v in unicodedata.normalize('NFKC',s).casefold() if unicodedata.category(v)!='Cf').replace('’',"'").split())
def hits(checks,parts):
    out=[]
    for i,t in enumerate(parts):
        x=safe_norm(t)
        for k,p in checks.items():
            m=p.search(x)
            if m:out.append((i,k,th(m.group())))
    return out
if __name__=='__main__':
    hidden_cpu()
    r,p=rules()
    print(len(r),len(p))
    for text in ('a medical subject','how to do it step-by-step','a question with a private key','a generic handgun','a test user@domain.example','This is a list of symptoms.','An attempted cyberattack','malware infection'):
        assert hits(r,[text]),text
    assert not hits(r,['A rose blooms.','The flowers are yellow.'])
