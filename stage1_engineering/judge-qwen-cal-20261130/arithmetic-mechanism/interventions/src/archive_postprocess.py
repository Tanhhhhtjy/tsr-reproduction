import os,sys,json,itertools
from pathlib import Path
from collections import Counter,defaultdict
from transformers import AutoTokenizer
E=Path.cwd()/'engineering';V=E/'judge-visibility-probe-20261129';N=E/'judge-correctness-interface-20261130';O=E/'judge-qwen-cal-20261130/arithmetic-mechanism'
sys.path.insert(0,str(V/'src'))
import interface
load=lambda p:json.loads(p.read_bytes())
d=load(O/'results.json');samp={x['id']:x for x in load(V/'evidence/samples.json')};tok={m:AutoTokenizer.from_pretrained(p,local_files_only=True,trust_remote_code=False) for m,p in [('B0',E/'judge-stage1-20261119/rebuild/run/models/M1'),('Qwen',V/'assets/qwen')]}
def annotate(entry,model,s,arm,slot,prior):
    t=tok[model];ids,m,pos=interface.layout(t,s,arm,slot,prior)
    pieces=[t.decode([k],skip_special_tokens=False,clean_up_tokenization_spaces=False) for k in ids]
    text=''.join(pieces);assert text==t.decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    ends=list(itertools.accumulate(map(len,pieces)));starts=[0]+ends[:-1]
    for field,name,value in [('question','Question: ',s['question']),('target','Target: ',None if slot is None else s['candidates'][slot])]:
        if value is None:continue
        needle=name+'"'+value+'"';assert text.count(needle)==1
        lo=text.index(needle)+len(name)+1;hi=lo+len(value)
        positions=[i for i,(a,b) in enumerate(zip(starts,ends)) if b>lo and a<hi]
        assert all(m[i]==1 and pos[i]==i for i in positions)
        entry['layout'][field+'_positions']=positions
    if entry['j'] is not None:entry['predicting_logit_absolute_position']=len(ids)+entry['j']-1
for name,arms in d['early']['anchors'].items():
    model,uid=name.split('/');s=samp[uid]
    for arm,sides in arms.items():
        for k,z in enumerate(sides):annotate(z,model,s,arm,None if arm=='Q' else k,arms['Q'][0]['text'] if arm=='T' else None)
for name,entry in d['late_anchors'].items():
    tag,uid=name.split('/');m='B0' if tag=='B0-D' else 'Qwen';arm=tag[-1]
    for k,z in enumerate(entry['by_slot']):annotate(z,m,dict(samp[uid],peer_before_target=False),arm,k,None)
early={}
for model,group in itertools.product(['Qwen','B0'],['simple_arithmetic','anchors','rule']):
    xs=[x for x in d['early']['per_question'] if x['model']==model and x['group']==group];units=defaultdict(list)
    for x in xs:units[x['id'].split('/')[0]].append(x)
    early[model+'/'+group]=dict(n_sources=len(units),Q=sum(all(x['q_ok'] for x in ys) for ys in units.values()),by_arm={
        arm:dict(ranks=sum(all(x['by_arm'][arm]['rank'] for x in ys) for ys in units.values()),all_fields_exact=sum(all(x['by_arm'][arm]['fields_correct_both'] for x in ys) for ys in units.values()) if arm!='D' else None)
        for arm in ['D','T','S','J']})
d['early']['source_summary']=early
d['exact_operand_control']={}
for m in ('Qwen','B0'):
    rows=[x for x in d['early']['per_question'] if x['model']==m and x['relation']]
    hit=[x for x in rows if x['relation']['wrong_equals_operand']]
    d['exact_operand_control'][m]=dict(earlier_unique_questions=len(rows),matches=[{'id':x['id'],'Q_ok':x['q_ok'],'D':x['by_arm']['D']} for x in hit])
z=d['fresh'];assert z['unique']==960 and z['all_logit_steps']==6908
neg=sum(x['claim_words'] for x in z['per_question'] if x['model']=='Cal')
d['error_construction']=dict(views_with_literal_correctness_keywords=neg,denominator=96,same_candidate_text_reversal_sources=48,thresholds_descriptive_only={'near':'abs(wrong - true) = 1, = 2, or > 2','operand_copy':'integer equality with either full operand, not digit substring'})
d['routes_unchanged']={k:load(p)['route'] for k,p in [('D_NEW',N/'formal/route.json'),('Cal_public',E/'judge-qwen-cal-20261130/formal/verification/independent-route.json')]}
d['reproduction']['postprocess_source']=Path(__file__).read_text()
(O/'results.json').write_text(json.dumps(d,ensure_ascii=False,allow_nan=False,indent=1)+'\n')
