"""Post-hoc attribution of rejected Work traces. Never used to change supervision or gates."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import jobs,layout,verify_work,truth
def audit():
    clear_devices();verify_pin()
    ui=jobs.interface()
    qu=read(PRIV/'discard-program.json')
    indices=read(D/'seals/blind-index.json');reasons=read(PRIV/'selection.json')['program']
    plan=read(D/'training/package.json');assert set(reasons)==set(qu)
    count=Counter();by=defaultdict(Counter);punctuation=Counter()
    for k,r in qu.items():
        y=indices[jobs.qid(k)]['row']['ids']
        text=ui.decode(eosfree(y))
        marker=layout.note(ui,y)
        result=verify_work.verify_text(r['question'],text,y[-1]in END,marker)
        assert reasons[k]['reason']==result and (result=='ok')==(k in plan['solves'])
        family=by[r['family']]
        family['total']+=1;count['directions']+=1
        if marker['kind']=='Reference' and marker['value']==r['gold']:
            family['literal_correct']+=1;count['literal_correct']+=1
        if result=='ok':
            count['accepted']+=1;family['accepted']+=1
        elif result=='empty_step':
            count['empty']+=1;family['empty']+=1
            work=text.partition('\n')[0].strip().split(':',1)[1].strip()
            if work.endswith(';') and len(work[:-1]) and all(v.strip() for v in work[:-1].split(';')):
                count['one_extra_trailing_semicolon']+=1
                # Diagnostic counterfactual only. Never manufacture an answer or edit any original tape.
                result2=verify_work.process(truth.parse(r['question']),work[:-1])
                punctuation[result2]+=1
                if result2=='ok':family['only_trailing_semicolon']+=1
            else:count['other_empty']+=1
    q=dict(total=count,by_family=by,offline_only_one_trailing_delimiter_removed=punctuation,
         changes_to_supervision=0,changes_to_gate=0,verification=hashfile(D/'seals/training.json'),source=hashfile(Path(__file__)))
    if '--record'in sys.argv:write(D/'tables/trace-audit.json',q)
    assert read(D/'tables/trace-audit.json')==q
    print(compact(count),compact(punctuation))
if __name__=='__main__':audit()
