"""Audit physical training tapes against natural outputs, raw gold records and loss boundaries."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(1,str(Path(__file__).resolve().parents[1]/'src'))
from base import *
import jobs,raw_replay,layout,verify_work
def flat(t):return {key:t[key]for key in ['ids','mask','sha']}
def fixed(x,m):return dict(ids=x,mask=m,sha=layout.signature(x,m))
def audit():
    clear_devices();verify_pin()
    train=read(D/'training/package.json');seal=read(D/'seals/training.json')
    assert seal['package']==hashfile(D/'training/package.json')
    ui=jobs.interface()
    pred=read(D/'seals/blind-index.json');pair=read(D/'seals/pair-index.json')
    q_in,b_in=map(jobs.load_inputs,[Q,B])
    ww,h,pt,ph=jobs.corpus()
    held=set(ww)|set(h)
    assert held.isdisjoint(set.union(*(set(train[n]) for n in ('program','anchors','solves','people'))))
    assert set(train['program'])==pt.keys()
    n_b=n_c=n_solve=0
    bad=Counter()
    for k,r in pt.items():
        idx=jobs.qid(k)
        y=pred[idx]['row']['ids']
        result=verify_work.verify_trace(ui,r['question'],y)
        bad[result]+=1
        assert (result=='ok')==(k in train['solves'])
        if result=='ok':
            t=train['solves'][k];n_solve+=1
            assert t['target']==y and flat(t)==flat(q_in[idx])
        row=train['program'][k]
        assert row['winner']==r['winner']
        claims=[]
        for i,a in enumerate(row['extract']):
            answer=r['candidates'][i]
            expected=ui.enc(ui.chat(jobs.PROMPTS['C'],'Response: '+json.dumps(answer,ensure_ascii=False)))
            assert flat(a)==fixed(expected,[1]*len(expected))
            value=raw_replay.span(ui,eosfree(a['target']),'Claim',32)
            assert value==a['value_ids'] and ui.decode(value).strip()==r['claims'][i]
            claims.append(value);n_c+=1
        key=raw_replay.span(ui,ui.enc('Reference: '+r['gold']),'Reference',128)
        for j,o in enumerate(row['orders']):
            y=r['candidates'][::1-2*j]
            v=claims[::1-2*j]
            text='<|im_start|>system\n'+jobs.PROMPTS['B_obj']+'<|im_end|>\n<|im_start|>user\nQuestion: '+json.dumps(r['question'],ensure_ascii=False)+'\nResponse A: '
            ans=[ui.enc(json.dumps(s,ensure_ascii=False))for s in y]
            width=max(map(len,ans))
            x=[];m=[]
            for prefix,payload,span in zip([text,'\nResponse B: ','\nExtracted Claim A:','\nExtracted Claim B:','\nAuthoritative Reference:'],ans+v+[key],[width,width,32,32,128]):
                app=ui.enc(prefix)+payload
                x+=app+[151643]*(span-len(payload))
                m+=[1]*len(app)+[0]*(span-len(payload))
            tail=ui.enc('<|im_end|>\n<|im_start|>assistant\n')
            assert flat(o)==fixed(x+tail,m+[1]*len(tail))
            assert re.fullmatch(r'Verdict: A is (?:mis)?match; B is (?:mis)?match\.\n',ui.decode(o['body']))
            assert ui.decode(o['mark'])=='Score A: 'and ui.decode(o['next_mark'])=='\nScore B: '
            n_b+=1
    assert bad==Counter(seal['ce'])
    assert n_b==n_c==192 and n_solve==len(train['solves'])
    assert len(set(t for s in train['steps'] for t in s['extract']))==96
    for k,hrow in train['people'].items():
        idx=jobs.qid(k)
        qgen=eosfree(pred[idx]['row']['ids'])
        assert ui.decode(qgen).lstrip().startswith('Focus:') and hrow['winner']==ph[k]['winner']
        assert flat(hrow['focus'])==flat(q_in[idx]) and hrow['focus']['target']==qgen
        for j,o in enumerate(hrow['orders']):
            ix=jobs.bid(k,'human',j)
            seq=pair[ix]['row']['ids']
            pos=raw_replay.offset(ui,seq)
            assert pos==o['coords'] and o['suffix']==seq[:pos[1]]
            assert flat(o)==flat(b_in[ix])and b_in[ix]['kind']=='B_open'
            assert ui.decode(seq[o['length']:]).startswith("Score A:")
    assert set(train['anchors'])==set(read(PRIV/'general.json'))
    general=read(PRIV/'general.json')
    for k,v in train['anchors'].items():
        q=general[k]
        assert v['ids']==q['prefix']and v['target']==q['target']and all(v['mask'])
    result=dict(protocol=pin(),held_overlap=0,solves=n_solve,full_work_verified=bad,
          source_count=48,program_verdict=n_b,unique_C=96,open_keep=len(train['people']),
          open_full_tape_directions=len(train['people'])*2,general_kl=len(general),score_digits_in_direct_ce=0,
          audit='Training tensors, labels, cross-slot binding and CE endpoints verified. No backward replay.',code=hashfile(Path(__file__)))
    if '--record' in sys.argv:write(D/'tables/tape-audit.json',result)
    assert read(D/'tables/tape-audit.json')==result
    print(compact(result))
if __name__=='__main__':audit()
