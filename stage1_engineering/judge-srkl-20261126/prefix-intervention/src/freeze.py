"""Lock all 96 interventions without loading a model or observing any new logits."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from local_io import *
from runtime import digest
from common import read_rows,MODEL
from labels import render
from transformers import AutoTokenizer
def freeze():
    ws.isolate()
    evidence=load(FORM/'summary.json');pin(FORM/'summary.json',load(FORM/'status.json')['summary_sha256'])
    assert evidence['outcome']=='INSTRUMENT_FAILED'
    pin(FORM/'evidence-index.json',evidence['evidence_index_sha256'])
    index=load(FORM/'evidence-index.json')['files']
    for n in ('checks/instrument-gpu.json','checks/instrument.json','checks/fit.json','inputs/fit.json','inputs/evaluation.json','committed.json','src/evaluation.py'):
        pin(FORM/n,index[n])
    fk=load(FORM/'inputs/fit.json');cp=load(FORM/'committed.json')
    assert cp['step']==1277
    for n in ('adapter_config.json','adapter_model.safetensors'):pin(FORM/cp['path']/n,cp['files'][n])
    for n,h in fk['base']['verified'].items():pin(MODEL/n,h)
    pin(SAMPLE,load(FORM/'inputs/evaluation.json')['input_pins'][str(SAMPLE)])
    pin(PRE/'src/labels.py',load(FORM/'inputs/evaluation.json')['input_pins'][str(PRE/'src/labels.py')])
    tok=AutoTokenizer.from_pretrained(str(MODEL),local_files_only=True)
    sample=load(SAMPLE);data=read_rows();gate=load(FORM/'checks/instrument.json')
    codes={r['id']:r for r in gate['real_rows']+gate['controls']}
    failed=[c['id'] for c in gate['controls'] if not c['both_correct']]
    assert failed==['control-2','control-3','control-4']
    items=[('row-'+str(r['row']),data[r['row']]) for r in sample['real']]
    items.extend((f'control-{i}',dict(prompt=c['question'],response_1=c['A'],response_2=c['B'])) for i,c in enumerate(sample['controls'],1))
    source=load(FORM/'checks/instrument-gpu.json')['files']
    label_ids=[tok.encode(' '+x,add_special_tokens=False) for x in 'AB'];assert label_ids==[[362],[426]]
    cases=[]
    for uid,item in items:
        raws={}
        for order in ('AB','BA'):
            p=FORM/'raw/instrument'/uid/(order+'.json');pin(p,source[str(p.relative_to(FORM))])
            r=load(p);text=render(tok,item,order=='BA');ids=tok.encode(text,add_special_tokens=True)
            pin(p.with_suffix('.safetensors'),r['vectors_sha256'])
            assert r['adapter_sha256']==cp['files']['adapter_model.safetensors']
            assert r['prefix']==ids and r['prefix_hash']==digest(ids) and r['rendered_sha256']==key(text)
            assert r['eos'] and r['output_ids'][-1]==tok.eos_token_id and r['verdict']['pos']==len(r['output_ids'])-2
            raws[order]=r
        ab=raws['AB'];factual=ab['output_ids'][:ab['verdict']['pos']]
        prefix=ab['output'].rsplit(' ',1)[0];assert prefix.endswith('\nAnswer:')
        decode=lambda v:tok.decode(v,clean_up_tokenization_spaces=False,skip_special_tokens=False)
        assert decode(factual)==prefix
        mirrored=[{362:426,426:362}.get(i,i) for i in factual]
        attrs=prefix.splitlines()[:4];mirror=str.maketrans('AB=','BA=')
        new_lines=[s[:-1]+s[-1].translate(mirror) for s in attrs]
        assert decode(mirrored)=='\n'.join(new_lines+['Answer:']) and mirrored!=factual
        assert sum(i!=j for i,j in zip(factual,mirrored))==sum(s[-1] in 'AB' for s in attrs)
        assert attrs[1][-1]==attrs[2][-1] and attrs[1][-1] in 'AB'
        dirs={}
        for o,r in raws.items():
            dirs[o]=dict(prompt_ids=r['prefix'],prompt_ids_sha256=r['prefix_hash'],rendered_sha256=r['rendered_sha256'],
                archive=source[str((FORM/'raw/instrument'/uid/(o+'.json')).relative_to(FORM))],
                archived_prefix=r['output_ids'][:r['verdict']['pos']],vector_sha256=r['vectors_sha256'])
        orig=codes[uid]
        gold=orig['expected'] if uid.startswith('control-') else 'AB'[orig['winner']-1]
        cases.append(dict(id=uid,gold_original=gold,group='mechanical' if uid.startswith('control-') else 'real',
            raw_text_hashes={k:key(v) for k,v in item.items() if k in ('prompt','response_1','response_2')},
            orders=dirs,forms={name:dict(ids=x,text=decode(x),sha256=digest(x),text_sha256=key(decode(x)),CH=ch) for name,x,ch in
                               [('F',factual,attrs[1][-1]),('M',mirrored,new_lines[1][-1])]}))
    assert len(cases)==24 and len({r['id'] for r in cases})==24
    matched=sum(r['orders'][o]['archived_prefix']==r['forms'][f]['ids'] for r in cases for o in ('AB','BA') for f in ('F','M'))
    assert matched==43
    seal(OUT/'inputs/plan.json',dict(cases=cases,failed_mechanical=failed,factual_cells=matched,other_cells=96-matched,
        protocol=sha(DEC),sample_sha256=sha(SAMPLE),base=fk['base'],adapter_dir=str(FORM/cp['path']),adapter_sha256=cp['files']['adapter_model.safetensors'],
        adapter_config_sha256=cp['files']['adapter_config.json'],matching_rule='identical original prompt tokens and all assistant tokens up to colon',
        historical_gate='both native A and B logits exactly equal for all matching cells before measuring any unmatched cell',
        model_call_cap=96,prior_gpu_hours=evidence['cumulative_gpu_hours'],code={p.name:sha(p) for p in (SRC/'freeze.py',SRC/'measure.py',SRC/'verify.py',SRC/'local_io.py')}))
if __name__=='__main__':freeze()
