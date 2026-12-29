"""Read only D4 program receipts. Compare the first emitted Verdict with the actual prefilled values."""
from pathlib import Path
import sys, re, json, hashlib
from collections import Counter
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import jobs
def main():
    clear_devices()
    A=D/'analysis';stats=Counter();errors=Counter();bad=[];n=0
    s=read(D/'summary.json');assert s['verified']and s['full_handoff_check']
    pins=read(A/'index.json')
    for f in ['analysis/detail-postq.json','analysis/raw-postb.json','seals/postc-values.json','seals/postq-notes.json']:
        assert hashfile(D/f)==pins[f]
    w=jobs.corpus()[0];ui=jobs.interface();raw=read(A/'raw-postb.json')
    selected=read(D/'seals/postc-values.json')
    notes=read(D/'seals/postq-notes.json')
    for r in read(A/'detail-postq.json'):
        key=r['id'];case=w[key];assert notes[key]['kind']=='Reference'
        pred=notes[key]['value'];claims=[selected[jobs.cid(k,V)]['value']for k in case['candidates']]
        assert claims==case['claims']and case['gold']==r['gold']and pred==r['value']
        verdicts=[];scores=[]
        for i in (0,1):
            tok=raw[jobs.bid(key,'native',i,U)]
            t=ui.decode(eosfree(tok['tape'])).strip().splitlines()[0].strip()
            m=re.fullmatch(r'Verdict:\s*A is (match|mismatch);\s*B is (match|mismatch)\.',t)
            exp=['match'if claims[j]==pred else 'mismatch' for j in (i,1-i)]
            match=m and list(m.groups())==exp
            what='correct'if match else 'literal_other'if not m else 'different'
            stats[what]+=1;verdicts.append(what)
            scores.append([q['u3']for q in tok['scores']]if tok['valid']else None)
            n+=1
        if not r['ordered']:
            code='reference_error'if not r['q_correct']else 'verdict_error'if all(k=='different'for k in verdicts) else 'other'
            errors[code]+=1
            bad.append(dict(key=key,style=r['style'],family=r['family'],order=r['order'],scores=scores,verdicts=verdicts,gold_at=case['winner'],failure=code))
    assert n==192 and len(bad)==96-s['estimates']['e2e_views']
    write(A/'verdict-details.json',bad)
    out=dict(verdict_positions=n,first_line=stats,incorrect_views=errors,detail_sha=hashfile(A/'verdict-details.json'),evidence_index=s['evidence_index'],code_sha=hashfile(__file__))
    write(A/'verdict-check.json',out)
    print(compact(out))
if __name__=='__main__':main()
