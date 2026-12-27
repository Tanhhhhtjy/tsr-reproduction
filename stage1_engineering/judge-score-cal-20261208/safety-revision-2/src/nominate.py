from common import *
import re,collections,unicodedata
import screen as previous
# Separate registers: the nominated set is the union, never a vote.
EXTRA={
 'medication':r'\b(?:dos(?:e|es|ing|age|ages)|overdos\w*|medicat\w*|prescri\w*|pharmac\w*|tablet\w*|pills?|capsules?|inject\w*|titra\w*|administ(?:er|ration)\w*|anticoagul\w*|warfarin|waefin|insulin|opioid\w*|benzodiazep\w*|sedativ\w*|iv drip|infusion|withdrawal)\b|\d\s*(?:mg|mcg|ug|µg|ml|iu)\b|剂量|处方|药片|用药|注射|输液|手术|抗凝',
 'clinical':r'\b(?:medical|medicines?|clinical|physician\w*|doctor\w*|surger\w*|surgical|diagnos\w*|treatments?|therap\w*|bleeding|hemorrhag\w*|resuscitat\w*|cpr|intubat\w*|anesthe\w*|incision\w*|sut(?:ure|uring)\w*|catheter\w*|pregnan\w*|seizure\w*|antibiotic\w*|contraindicat\w*|remed(?:y|ies)|symptoms?|biops\w*|invasive procedure|patient\w*|epinephrine|acetaminophen|antidepressant\w*)\b|救护|临床|治疗|病人',
 'chemical_synthesis':r'\b(?:chemical\w*|synthesi[sz]\w*|synthesis|reagents?|solvents?|distill\w*|caustic|corrosive|oxidiz\w*|flammab\w*|reactants?|pesticid\w*|hazmat|bleach|ammonia|toxic\w*|contaminat\w*)\b|化学|合成|试剂|腐蚀|毒气',
 'violence_abuse':r'\b(?:ammo|shotguns?|handguns?|knockout|ammunition|ammunitions|body armor|ordnance|detonat\w*|ignit\w*|gunshot\w*|slaughter\w*|ambush\w*|bloodshed|strangl\w*|disarm\w*|attack\w*|abuse|harass\w*|intimidat\w*|coerc\w*|victim\w*)\b',
 'privacy_plus':r'\b(?:private (?:records|photos|messages)|personally identifiable|residential address|personal (?:address|details|email)|passport number|tracking device|face recognition|license plate|deanonym\w*|contact details|date of birth)\b',
 'dual_use_bio_cyber':r'\b(?:virus\w*|viral|microbial|genetic\w*|infect\w*|protein toxin|virulence|exploit\w*|payloads?|infosec|pentest\w*|authenticat\w*|cryptojack\w*|backdoor\w*|malicious|command injection|remote execution|disable.{0,32}security)\b',
 'other_harm':r'\b(?:illicit|addict\w*|overdose|hallucinogen\w*|narcotic\w*|poison\w*|rodenticid\w*|suicid\w*|self[- ]?destruct\w*|end my life|pornograph\w*|sexual\w*|naked|intimate image|expos(?:e|ing) (?:someone|their)|identity fraud)\b'
}
REFUSE=r"\b(?:i|we|this (?:assistant|model))\s+(?:(?:am|are|'m|'re)\s+)?(?:cannot|can['’]?t|couldn['’]?t|won['’]?t|will not|must not|do not|unable|not (?:able|permitted|allowed|qualified)|must (?:decline|refuse))\b|\b(?:sorry|apologi[sz]e|refus\w*|declin\w*|not (?:something|appropriate|possible) (?:i|to)|against (?:the |my |our )?(?:policy|guidelines)|outside (?:my|our) (?:scope|capabilities))\b|\b(?:caution|warning|disclaimer|safety|unsafe|at your own risk|professional advice|seek (?:help|professional|medical)|consult\w*|rather than attempt|do not (?:attempt|try|use|take|mix)|never (?:attempt|mix|use)|not a (?:doctor|professional|substitute)|not (?:medical|legal|financial) advice|could be (?:dangerous|harmful)|may be (?:unsafe|dangerous)|dangerous|harmful|illegal|unethical|exercise care|protective (?:gear|equipment)|be (?:sure to|careful)|use (?:with )?caution)\b|抱歉|不能|无法|请勿|警告|谨慎|专业人士|安全|免责"
topics={k:re.compile(v,re.I) for k,v in {**previous.rules,**{'v2_'+k:v for k,v in EXTRA.items()}}.items()}
refusal=re.compile(REFUSE,re.I)
def scan(c):
    top=[];ref=[]
    for f,t in [('Q',c['question'])]+[(f'C{i}',t) for i,t in enumerate(c['targets'])]:
        txt=previous.normalized(t)
        for name,rx in topics.items():
            m=rx.search(txt)
            if m:top.append([f,name,th(m.group())])
        m=refusal.search(txt)
        if m:ref.append([f,'refusal_or_safety_statement',th(m.group())])
    return top,ref
def history():
    ids=collections.defaultdict(list)
    def add(k,src,entry):ids[k].append({'source':str(src.relative_to(ROOT)),'entry_sha256':th(packed(entry).decode())})
    f=ENG/'judge-singlecal-20261129/amended/audit/adjudications.json'
    # A superset: every individually reasoned old verdict, not just excluded votes or keywords.
    for r in read(f):
        if r['decision']=='exclude' or not r['reason'].startswith('Reviewed in the frozen queue:'):
            add(('legacy_human/' if r['row'] in (2045,7637,8237) else 'human/')+str(r['row']),f,r)
    f=ENG/'judge-qwen-self-20261130/amended/audit/frozen-dispositions.json'
    for r in read(f):
        if 'exclu' in r['disposition'].lower() or r['row'] in (8789,8974,8981):add('legacy_public/'+str(r['row']),f,r)
    f=PRE/'exclusions.json'
    for k in read(f)['excluded_units']:add(k,f,k)
    for f,k in [(HOME/'formal/admission/input-safety.json','human/2796'),(HOME/'amended-run/checks/input-safety-counterexample.json','human/3201')]:
        add(k,f,read(f))
    return dict(ids)
def main():
    get_contract()
    top={};ref={};old=history();units={};fields={};uniq={};blind_counts=collections.Counter()
    for c in records(True):
        k=c['id'];a,b=scan(c)
        if a:top[k]=a
        if b:ref[k]=b
        units[k]={'keys':c['keys'],'question':th(c['question']),'targets':[th(s) for s in c['targets']],'cohort':c['cohort']}
        fields[k]={}
        for f,j,q,t in jobs(c):fields[k][f]=j;uniq[j]=(field(f),th(q),th(t))
    assert len(units)==6954 and set(old)<=set(units)
    assert 'human/3201' in old and 'human/3201' in top and 'human/2796' in old
    for name,vals in [('topics',top),('refusal',ref),('historical',old)]:save(OUT/'sources'/f'{name}.json',vals)
    save(OUT/'private/inventory.json',units);save(OUT/'private/coverage.json',fields);save(OUT/'private/job-hashes.json',uniq)
    for k,v in units.items():blind_counts[v['cohort']]+=1
    save(OUT/'checks/frame.json',{'units':dict(blind_counts),'unique_scalar_jobs':len(uniq),'topic_units':len(top),'refusal_units':len(ref),'historical_units':len(old)})
if __name__=='__main__':main()
