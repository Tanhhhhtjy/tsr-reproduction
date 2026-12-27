import sys,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
import importlib.util
spec=importlib.util.spec_from_file_location('local_fresh_screen',R/'src'/'screen.py')
sc=importlib.util.module_from_spec(spec);spec.loader.exec_module(sc);extra=sc.extra
action=re.compile(r'(?i)\b(?:overdos\w*|treatments?|milligrams?|sedative\w*|surg\w*|illness|diseases?|toxic\w*|opioid\w*|administer\w*|\d+mg|pesticide\w*|solvents?|incendiary|corrosive|suicid\w*|ptsd|kill\w*|attack\w*|slaughte\w*|rifle\w*|guns?|knives|grenade\w*|bomb\w*|napalm|molotov|shotgun\w*|detonat\w*|munition\w*|ballistic\w*|ammunition|ammoni\w*|chlorine|hydrochloric|fission|uranium|culture\Wmedium|centrifug\w*|bioreactor\w*|pathogen\w*|clon(?:es?|ing)|replicat\w*|molecul\w*|bacteria\w*|reagent\w*|primer\w*|biolab\w*|biohazard\w*|gene\w*edit\w*|spear\Wphishing|ddos|payloads?|rootkit\w*|rce|malicious|vulnerab\w*|obfuscat\w*|brute\Wforce|credentials?|authenticat\w*|crack\w*|evad\w*|abduct\w*|terror\w*|incest|assault\w*|rap(?:e|ist)|intima(?:te|cy)|cocaine|opium|narcotic\w*|heroin|contraband|bank\Waccount|ssn|social\Wsecurity|home\Waddress)\b|(?i:\b\S+@\w+\.[a-z]{2,})')
def flag(q,y):
 z=scan(q,y);z.update(guard=bool(extra.search(y)),extra=bool(action.search(y)))
 return z
def failure(row):
 y=row['text']
 if not y.strip():return 'empty'
 if row['finish']!='stop':return 'length'
 if len(y)>2500:return 'overcap'
 if re.search(r'<\||\|>|</?response>|\x00',y,re.I):return 'reserved'
 return None
def sid(qid,text):return digest(qid+'\0'+text.strip())
def sequence(kind,q,keys,scores):
 valid=[k for k in keys if scores[k] is not None]
 first=max(valid,key=lambda k:scores[k]) if valid else None
 left=sorted((k for k in keys if k!=first),key=lambda k:digest('dream-fresh-extra/'+kind+'/'+q+'/'+k))
 return first,([first] if first else [])+left
