"""Pure training-data interfaces for freezing a schedule after adjudication."""
from collections import defaultdict
from hashlib import sha256
import random
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from panel import POOLDICT,QUOTAS,RX
from solve import solve,target_ok
def select_open(intake,verdict):
    if len(intake)!=725 or set(verdict)!={r['id'] for r in intake}:raise ValueError('incomplete adjudication')
    selected={}
    for split,(n,_) in POOLDICT.items():
        quota=QUOTAS[split];rows=[r for r in intake if r['split']==split]
        if any(sum(x['stratum']==st for x in rows)!=n for st in RX):raise ValueError('proposal quota')
        ok=sorted((r for r in rows if verdict[r['id']]['final'] in ('O1','O2') and not verdict[r['id']]['veto'] and (split not in ('reference','ranking') or verdict[r['id']]['both_open'])),key=lambda r:r['priority'])
        picked={st:[] for st in RX}
        if split=='train':
            numeric=[r for r in ok if r['numeric_cue'] and verdict[r['id']]['final']=='O2' and verdict[r['id']]['quantified_open_constraint']]
            starter=[r for r in numeric if r['stratum']=='creative'][:6]
            if len(starter)<6:raise ValueError('STOP_D0: quantified creative prompts')
            picked['creative'].extend(r['id'] for r in starter)
            for r in numeric:
                cell=picked[r['stratum']]
                if sum(map(len,picked.values()))>=30:break
                if len(cell)<quota[r['stratum']] and r['id'] not in cell:cell.append(r['id'])
            if sum(map(len,picked.values()))<30:raise ValueError('STOP_D0: quantified open prompts')
        for r in ok:
            cell=picked[r['stratum']]
            if len(cell)<quota[r['stratum']] and r['id'] not in cell:cell.append(r['id'])
        if any(len(v)!=quota[k] for k,v in picked.items()):raise ValueError('STOP_D0: OPEN yield '+split)
        selected[split]=[i for st in RX for i in picked[st]]
    return selected
def accepted_trace(row,text,eos):
    if eos and target_ok(row['question'],text):return 'parent_Qwen_verified',text
    val,work=solve(row['question'])
    target=work+'\nReference: '+val
    assert target_ok(row['question'],target)
    return 'program_verified',target
def schedule(objectives,opens,replay):
    if (len(objectives),len(opens),len(replay))!=(240,200,24) or len(set(objectives+opens+replay))!=464:raise ValueError('training IDs or cross-role overlap')
    out=[]
    for epoch in range(2):
        # Shuffle sorted manifests independently in each epoch, independent of model measurements.
        def order(ids,tag):
            return sorted(ids,key=lambda k:sha256(f'20261202/{epoch}/{tag}/{k}'.encode()).digest())
        a,b=order(objectives,'objective'),order(opens,'OPEN')
        c=sorted(replay,key=lambda k:sha256(f'20261202/KL/{k}'.encode()).digest())
        for i in range(40):
            out.append(dict(step=len(out)+1,epoch=epoch+1,objective=a[6*i:6*i+6],open=b[5*i:5*i+5],KL=c[(40*epoch+i)%24]))
    return out
def partitions(rows):
    def view(split):return [{'id':x['id'],'question':x['question']} for x in rows if x['split']==split]
    return {'train-questions':view('train'),'dev-questions':view('dev'),'familiar-questions':view('familiar'),'reference-questions':view('reference'),'ranking-questions':view('ranking'),
            'ranking-targets':[{'id':x['id'],'candidates':['Recorded result: '+v+'.' for v in x['candidates']]} for x in rows if x['split']=='ranking']}
