"""Count archived completions with the original tokenizer. No chat rendering or model execution."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import tokenizers
pin_source()
t=tokenizers.Tokenizer.from_str(take(D/'models/M1/tokenizer.json','6b9e4e7fb171f92fd137b777cc2714bf87d11576700a1dcd7a399e7bbe39537b').decode())
assert not t.padding and not t.truncation
base={}
for stem,labels in [('chosen_judgement',['Canswer','Cjudge','Pjudge']),('rejected_response',['Panswer']),('future_response',['Fanswer']),('future_judgement',['Fjudge'])]:
    for j in range(8):
        m=json.loads(raw('data/iter1/1_'+stem+'.json.part%d.metrics.json'%j))
        assert len(m['calls'])==len(labels)
        for x,label in zip(m['calls'],labels):
            assert x['kind']==('self_judge' if label.endswith('judge') else 'response_generation') and x['requests']==4375
            base.setdefault(label,[]).append({k:x[k] for k in ('requests','input_tokens','output_tokens')})
if '--resume-counts' in sys.argv:
    for k in 'PF':
        archive(k)
    out=json.loads(take(R/'checks/token-counts.json','77623c60e7f152995621faecb05e98e6abad289057a928749913ae05acbd30a0'))
    for q in ('Pjudge','Fjudge','Fanswer'):
        print(q,sum(map(sum,out[q])),sum(x['output_tokens'] for x in base[q]))
    pins.pop(str((R/'checks/token-counts.json').relative_to(E.parent)))
else:
    out={}
    for side in 'PF':
        a=archive(side)
        for kind in (['judge'] if side=='P' else ['judge','answer']):
            key=side+kind
            cut=[]
            for j in range(0,len(a),40):
                strings=[x[0] if kind=='judge' else x for r in a[j:j+40] for x in r['judgments' if kind=='judge' else 'responses']]
                sizes=[len(w.ids) for w in t.encode_batch(strings,add_special_tokens=False)]
                cut.extend(sizes[k:k+7] for k in range(0,len(sizes),7))
            assert len(cut)==5000 and all(len(v)==7 for v in cut)
            out[key]=cut
            print(key,sum(map(sum,cut)),sum(x['output_tokens'] for x in base[key]),flush=True)
        del a
    save('token-counts',out,True)
save('tokens',dict(input_sha256=pins,metrics=base,tokenizers=tokenizers.__version__,
  note='Output counts only. Re-encoding explicit text cannot recover stripped stop tokens, historical segmentation or hidden traces.'))
