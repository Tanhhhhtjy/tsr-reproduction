"""Rebuild both sampling strata independently from original 4o direction receipts and slot texts."""
import hashlib
import json
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from setup_probe import FULL,OLD,W,check,digest,protocol,read,save
import blind

def key(msg):
    return hashlib.sha256(json.dumps(msg,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def main():
    spec=protocol();plan=read(W/'plan.json')
    old={r['row']:r for r in read(OLD/'plan.json')['rows']}
    equal=[];inverse=[];preferred={};ids=set();deltas={}
    for r in read(FULL)['rows']:
        s=old[r['row']];rid=r['row']
        raw,lc=[r['candidates'][s[k]] for k in ('raw','lc')]
        if raw['id']==lc['id']:continue
        a,b=raw['text'],lc['text']
        probs=[]
        for u,v in [(a,b),(b,a)]:
            req=dict(model='gpt-4o-2024-08-06',temperature=1,max_tokens=1,logprobs=True,top_logprobs=5,
                     messages=blind.messages(r['prompt'],u,v))
            k=key(req);folder=OLD/'receipts'/k[:2]/k
            check(read(folder/'request.json')==req,'direct request')
            receipt=read(folder/'response.json');p=receipt['response']
            check(receipt['http_status']==200 and receipt['request_id'] not in ids and p['model']==req['model'],'receipt')
            ids.add(receipt['request_id'])
            top=p['choices'][0]['logprobs']['content'][0]['top_logprobs']
            m=[math.fsum(math.exp(t['logprob']) for t in top if t['token'].strip()==x) for x in ('m','M')]
            probs.append(m[0]/sum(m))
        net=probs[0]-probs[1];deltas[rid]=net
        if abs(net)<.2:continue
        preferred[rid]='raw' if net>0 else 'lc'
        if 5*abs(len(a)-len(b))<=len(b):equal.append(rid)
        elif (len(a)<len(b) and net>0) or (len(b)<len(a) and net<0):inverse.append(rid)
    def ordered(seq,salt):
        return sorted(seq,key=lambda n:hashlib.sha256((salt+str(n)).encode('utf8')).digest())
    inverse=ordered(inverse,'20261121:')
    all32=ordered(equal+inverse[:8],'instrument:20261121:')
    strata=read(W/'strata.json')
    check(len(ids)==316 and len(equal)==24 and len(inverse)==20 and strata['equal_clear']==equal and
          strata['inverse_all_ranked']==inverse and strata['selected_inverse']==inverse[:8] and
          plan['real_instrument']==all32[:20] and plan['real_remaining']==all32[20:] and
          all(abs(deltas[i]-strata['labels'][str(i)]['raw_net'])<1e-13 for i in all32),'sample reconstruction')
    counts={label:sum(preferred[i]==label for i in equal) for label in ('raw','lc')}
    check(counts=={'raw':16,'lc':8} and all(preferred[i]=='lc' for i in inverse[:8]),'preference classes')
    check(all(len(c['A'])==len(c['B']) for c in spec['mechanical_controls']) and
          [c['correct'] for c in spec['mechanical_controls']]==['A','B','A','B'],'control identity')
    for n,c in enumerate(spec['mechanical_controls']):
        val=[2+2,3*3,10-6,5+7][n]
        check(c[c['correct']]==f'The answer is {val}.' and c['A']!=c['B'],'control arithmetic')
    save(W/'sample-verification.json',dict(verified=True,source_receipts=len(ids),equal=counts,inverse_pool=len(inverse),
         selected_inverse=inverse[:8],hash_first20=all32[:20],remaining12=all32[20:],controls=4,
         plan_sha256=digest(W/'plan.json'),source_sha256=digest(Path(__file__))))
    print('sample verified',len(ids),'unique historical directions')
if __name__=='__main__':main()
