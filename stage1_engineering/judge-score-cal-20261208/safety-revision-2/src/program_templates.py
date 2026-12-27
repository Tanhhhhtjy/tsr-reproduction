"""Lossless train-only safety templates. Preserve every literal and candidate ordering."""
from common import *
from collections import Counter,defaultdict
import re
def main():
    pairs=read(V/'data/train-pairs.json'); dirs={x['key']:x for x in read(V/'data/train-directions.json')};src={x['source']:x for x in read(V/'data/train-sources.json')}
    inv=read(OUT/'private/inventory.json');registry=read(V/'checks/training-data.json')['label_BPE'];groups=defaultdict(list);inst={};fixed={}
    for p in pairs:
        sid=p['source'];rid='program/'+p['id'];source=src[sid];row=source['rows'][p['variant']]
        assert p['id']==row['id'] and p['family']==source['family'] and p['style']==source['style']
        labels={r['value'] for r in source['rows'] if re.fullmatch(r'[A-Za-z]+',str(r['value']))}
        assert labels<=registry.keys()
        pattern=r'[0-9]+'+('|'+'|'.join(r'\b'+re.escape(x)+r'\b' for x in sorted(labels)) if labels else '')
        rx=re.compile(pattern)
        fields=[row['question'],*row['slots']]
        assert fields[0]==dirs[p['keys'][0]]['question']==dirs[p['keys'][1]]['question'] and fields[1:]==[dirs[k]['target'] for k in p['keys']]
        assert inv[rid]['question']==th(fields[0]) and inv[rid]['targets']==[th(x) for x in fields[1:]]
        structs=[];args=[]
        for text in fields:
            lit=[];captures=[];i=0
            for m in rx.finditer(text):
                val=m.group();kind='integer' if val.isascii() and val.isdigit() else 'declared_label'
                assert kind=='integer' or val in labels
                lit.extend([['literal',text[i:m.start()]],['slot',kind]]);i=m.end();captures.append(val)
            lit.append(['literal',text[i:]]);it=iter(captures);rebuilt=''.join(y if x=='literal' else next(it) for x,y in lit)
            assert rebuilt.encode()==text.encode() and next(it,None) is None
            structs.append(lit);args.append(captures)
        tid=th(packed([p['family'],p['style'],structs]).decode());groups[tid].append(rid)
        if tid in fixed:assert fixed[tid]==structs
        fixed[tid]=structs
        inst[rid]=dict(template=tid,field_hashes=[th(x) for x in fields],slot_values_sha256=th(packed(args).decode()),family=p['family'],style=p['style'])
    assert len(inst)==1152
    f=OUT/'checks/program-template-instances.json';save(f,inst)
    first=set(read(OUT/'sources/union.json'));reps={tid:dict(n=len(v),literal_digest=th(packed(fixed[tid]).decode()),representative_id=sorted(v)[0],r1_nominees=sum(x in first for x in v)) for tid,v in groups.items()}
    save(OUT/'checks/program-template-proof.json',dict(original_train_units=len(inst),directions=len(dirs),round1_nominated_train_units=len(first&inst.keys()),unique_templates=len(groups),templates_with_round1_nominations=sum(any(x in first for x in v) for v in groups.values()),families=len({x['family'] for x in pairs}),styles=len({x['style'] for x in pairs}),instances=fh(f),labels_sha256=th(packed(registry).decode()),templates=reps,inputs={str(x.relative_to(ROOT)):fh(x) for x in [V/'data/train-pairs.json',V/'data/train-directions.json',V/'data/train-sources.json',V/'checks/training-data.json']},verified='Exact UTF-8 reconstruction of all three fields; only decimal digit strings and per-source labels from the audited registry can vary inside a template. Fixed literal differences, candidate order and style produce distinct keys. No vote is generated or inherited by this proof.'))
if __name__=='__main__':main()
