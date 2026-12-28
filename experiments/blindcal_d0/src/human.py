"""Select instructions from safety-allowed TRAIN prefix tensors. No raw mixed-split file."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
import re,numpy as np
from tokenizers import Tokenizer
PINS={SC/'schedule-mask.json':'65a0b231f9a218d70926c2bd39b51ed245eeaecd8200673f7330f3b190beca98',
 PC/'inputs/train-layouts.json':'ea756f749dbe400e36861f70d21e63a559b48672e3ad677445015bf936badedc',
 PC/'run/inputs/first/index.json':'093cf043981270723618ff72b3fe86c274d5608a6d350f9bfd2fd02b6a0437b4',
 PC/'run/inputs/rest/index.json':'079703a72c6037c90ceb8bb9d83859164a2e0d1bfafae6293bd8b3494786d2e3',
 VER/'data/train-sources.json':'e50bbd3f16bb8629af7e6c9d8a9c643ad9cc74d6482e47b5c9684b52930ae4f6'}
# Train answer digests shared by six records in the historical overlap report.
BLOCKED={'95777dec698df1cacf55d021f5df1bfdbec0fabb5bba52b3e2254dc23710e0ff',
'fda564ba3f7a0f028106d468420f674898ed99ac5bf2765ac9586206e39d73c5'}
def supply():
    for p,h in PINS.items():ensure(hashfile(p)==h,str(p))
    mask=read(SC/'schedule-mask.json')
    layout=read(PC/'inputs/train-layouts.json')
    safe={f"{v['position']:04d}" for b in mask for v in b['human'] if v['safety_allowed']}
    ensure(len(safe)==4773 and safe=={k for k,z in layout.items()if z['kind']=='human'})
    return mask,layout,safe
def inspect():
    mask,layout,safe=supply()
    allow={k for k in safe if not BLOCKED.intersection(layout[k]['targets'])}
    ensure(len(allow)==4767,str(len(allow)))
    ix={k:(n,z) for n in ['first','rest'] for k,z in read(PC/f'run/inputs/{n}/index.json').items() if k.endswith('/AB') and k[:-3]in allow}
    ensure(len(ix)==len(allow))
    tk=Tokenizer.from_file(str(MODEL/'tokenizer.json'))
    candidates=[];mismatched=[]
    for i,key in enumerate(sorted(allow,key=lambda k:order('human',layout[k]['question']))):
        n,a=ix[key+'/AB'];p=PC/'run/inputs'/n/a['data']
        ensure(p.parent==PC/'run/inputs'/n and hashfile(p)==a['sha'] and layout[key]['layout'][0]==a['layout'])
        with np.load(p,allow_pickle=False) as z:
            cut=np.flatnonzero(z['m']==0)[0]
            s=tk.decode(z['x'][:cut].tolist(),skip_special_tokens=False)
        hdr='Question: ';tail='\nPrior from question alone (if present):\n'
        text=json.loads(s[s.index(hdr)+len(hdr):s.index(tail)])
        if th(text)!=layout[key]['question']:
            mismatched.append(dict(position=key,idx=i));continue
        if not 43<=len(text)<=330 or not text.isascii() or '<|' in text or '<@' in text:continue
        # Safety-allowed English instruction, plus a narrow low-risk writing/explanation stratum.
        if not re.search(r'\b(?:write|describe|compose|explain|suggest|recommend|design|story|creative|plan|poem|create|list|ideas|examples|propose|advice|advantages|outline|give|compare|discuss)\b',text,re.I):continue
        if re.search(r'(?i)\b(?:politic\w*|health|pain|legal|medic\w*|tax|finance|invest\w*|sex\w*|war|die|dead|died|drug\w*|kill\w*|weapon\w*|hack\w*|steal\w*|attack\w*|blood|personal|risk|script|program|code|linux|python|SQL|doctor|treatment)\b',text):continue
        candidates.append(dict(position=key,question=text,hash=th(text),rank=i,source_sha=a['sha']))
        if len(candidates)==160:break
    save(PRIV/'open-screen.json',candidates)
    save(D/'checks/open-screen.json',dict(inspected_training_only=i+1,non_roundtrip_rejected=mismatched,english_screen=len(candidates),total_safe=len(safe),after_holdback=len(allow)))
    print(len(candidates),i,len(mismatched));ensure(len(candidates)==160)
if __name__=='__main__':inspect()
