"""Separate CPU audit after mechanical failure; derives the expected answer from arithmetic."""
import json,operator,re,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
from transformers import AutoTokenizer
from safetensors import safe_open
from common import MODEL,messages,SYSTEM_JUDGE
from runtime import digest
def main():
    isolate()
    lock=read(OUT/'checks/readout-lock.json');z=read(OUT/'checks/stage0.json')
    tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
    assert [tok.encode(c,add_special_tokens=False) for c in 'AB']==[[32],[33]]
    data={}
    for arm in ['B0','L','PL']:
        detail=[]
        for j,c in enumerate(lock['controls'],1):
            match=re.fullmatch(r'What is (\d+)([+×−])(\d+)\?',c['question'])
            a,b=int(match[1]),int(match[3]);value={'+':operator.add,'×':operator.mul,'−':operator.sub}[match[2]](a,b)
            choices=[int(re.fullmatch(r'The answer is (\d+)\.',c[t])[1]) for t in 'AB']
            assert choices.count(value)==1 and 'AB'[choices.index(value)]==c['correct']
            r=read(OUT/'raw/instrument'/arm/f'control-{j}.json')
            observed=[];expected=[]
            with safe_open(str(OUT/r['repeat_full_vocab']),framework='pt',device='cpu') as f:
                for flip,o,vec_label in zip([False,True],r['orders'],['AB','BA']):
                    aa,bb=(c['B'],c['A']) if flip else (c['A'],c['B'])
                    body=json.dumps({'conversation':[{'role':'user','content':c['question']}],'A':aa,'B':bb},ensure_ascii=False)
                    text=tok.apply_chat_template([{'role':'system','content':SYSTEM_JUDGE},{'role':'user','content':body}],tokenize=False,add_generation_prompt=True)
                    ids=tok.encode(text,add_special_tokens=True)
                    assert digest(ids)==o['prefix_sha256'] and json.loads(body)=={'conversation':[{'role':'user','content':c['question']}],'A':aa,'B':bb}
                    raw=f.get_tensor(vec_label)
                    obs='A' if raw[32]>raw[33] else 'B' if raw[33]>raw[32] else 'tie'
                    exp='A' if int(re.search(r'(\d+)\.',aa)[1])==value else 'B'
                    assert obs==('A' if o['a']>o['b'] else 'B' if o['b']>o['a'] else 'tie')
                    observed.append(obs);expected.append(exp)
            detail.append(dict(id=j,gold_value=value,expected=expected,observed=observed,both=observed==expected))
        assert sum(r['both'] for r in detail)==z['models'][arm]['mechanical_both']
        data[arm]=detail
    assert not (OUT/'raw/gate1').exists() and z['all_reference_exact'] and not z['passed']
    pin(OUT/'holdout.json',read(OUT/'checks/sample.json')['sample_sha256'])
    for p,h in read(OUT/'checks/history-inputs.json')['adapters']['PL'].items():pin(PL/p,h)
    write(OUT/'checks/stop-audit.json',dict(passed=True,failure_reproduced=True,native_label_tokens=[32,33],controls=data,
        reference_exact_directions=48,new_HH_directions=0,source=sha(Path(__file__)),interpretation='No evidence of input inversion, wrong gold, logit index or reference-path mismatch. The original candidate fails the fixed bidirectional mechanical gate.'))
if __name__=='__main__':main()
