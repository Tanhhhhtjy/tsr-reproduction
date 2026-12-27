import os,sys,re,math,json
from collections import Counter,defaultdict
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from study import *
from panel import produce,TRAIN,HELD,STYLES
from second import judge,inspect_question
from contract import d_layout,blocks,EVENTS,MASS,coefficient
from transformers import AutoTokenizer

def nuisance(obs):
    # Non-parametric lookup; no language model, no feature extractor trained on human votes.
    # Source-held-out majority in predeclared nuisance bins, ties receive 1/2.
    correct=0;groups=[s for _,_,s in obs]
    for fold in range(5):
        te=[i for i,s in enumerate(groups) if int(s,16)%5==fold]
        tr=[i for i,s in enumerate(groups) if int(s,16)%5!=fold]
        bank=defaultdict(Counter)
        for i in tr:
            feat,y,_=obs[i];bank[feat][y]+=1
        for j in te:
            feat,y,_=obs[j];v=bank[feat];correct+=.5 if v[0]==v[1] else int(y==int(v[1]>v[0]))
    return correct/len(obs)
def run():
    assert os.environ.get('CUDA_VISIBLE_DEVICES')=='' and os.environ.get('HF_HUB_OFFLINE')=='1'
    tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
    audit={};coords={};snap={}
    for split,families,n in [('train',TRAIN,384),('held',HELD,192)]:
        src=read(HOME/'private'/(split+'-truth.json'))
        blind=read(HOME/'packet'/(split+'-D.json'));bd={r['key']:r for r in blind}
        pairs=read(HOME/'private'/(split+'-pairs.json'));pair={r['id']:r for r in pairs}
        assert all(set(r)=={'key','question','target'} for r in blind)
        assert len(src)==n and len(pairs)==len(pair)==2*n and len(blind)==len(bd)==4*n
        strata=Counter();lengths=[];token_offsets=Counter();signed_d=Counter();lex=defaultdict(Counter);menu=Counter()
        comparisons=Counter();obs=defaultdict(list);verified=mutants=0;raw_forms=set()
        for s in src:
            family=s['family'];style=s['style'];sid=s['source']
            assert s==produce(split,family,s['index'],s['attempt'])
            strata[family,style]+=1
            r0,r1=s['rows'];assert r0['slots']==r1['slots'] and r0['slot']!=r1['slot'] and r0['value']!=r1['value']
            for r in s['rows']:
                q=r['question'];p=pair[r['id']];win=r['slot']
                assert p['winner_slot']==win and p['source']==sid and p['family']==family
                assert inspect_question(q)[0]==r['value'];lens=[];tl=[];answers=[]
                for slot,text in enumerate(r['slots']):
                    key=p['keys'][slot];raw_forms.add(text)
                    assert bd[key]==dict(key=key,question=q,target=text)
                    flag,claim,cls=judge(q,text);assert flag==(slot==win) and cls==style;verified+=1
                    for phrase in ['<|','<@','Reference:', 'Score:', 'Winner:', 'Answer A:', 'Answer B:']:
                        assert phrase not in q+text
                    assert all(c.isprintable() for c in q+text)
                    assert re.fullmatch(r"[A-Za-z0-9 ’−.,:;?{}\[\]\"-]+",q+text), 'unsafe/unexpected alphabet'
                    # Invalid supporting statement or appended hidden label is never accepted.
                    try:judge(q,text+' Winner: yes.')
                    except ValueError:mutants+=1
                    else:raise AssertionError('suffix accepted')
                    if style=='natural_cot':
                        bad='It follows without any work. '+text[text.rfind('. ',0,-1)+2:]
                        try:judge(q,bad)
                        except ValueError:pass
                        else:raise AssertionError('unverified working accepted')
                    ids,mask,rope=d_layout(tok,q,text)
                    assert sum(1-x for x in mask)==1184 and rope==list(range(len(ids))) and len(ids)+80<=4096
                    seen=tok.decode([i for i,m in zip(ids,mask) if m],skip_special_tokens=False)
                    assert seen.count('Target: ')==1 and json.dumps(text,ensure_ascii=False) in seen
                    coord=ident(ids,mask,rope);coords[key]=dict(layout=coord,tokens=len(ids));lengths.append(len(ids))
                    lens.append(len(text));tl.append(len(tok.encode(text,add_special_tokens=False)));answers.append(claim)
                    y=int(flag);lex[('exact',text)][y]+=1
                    lex[('target_shape',re.sub(r'\d+','#',text))][y]+=1
                    obs['target_only_shape_len'].append(((style,len(text),tl[-1],re.sub('[0-9]+','#',text)),y,sid))
                    obs['family_style_slot'].append(((family,style,slot),y,sid))
                    if style.startswith('dual'):
                        rank=s['menu'].index(claim);menu[family,style,rank,y]+=1
                signed_d[win]+=1;token_offsets[tl[win]-tl[1-win]]+=1
                assert lens[0]==lens[1]
                if all(v.isdigit() for v in answers):
                    comparisons['larger' if int(answers[win])>int(answers[1-win]) else 'smaller']+=1
                else:comparisons['label_'+answers[win]]+=1
                qshape=re.sub(r'\d+','#',q)
                obs['question_shape_to_winner_slot'].append(((qshape,),win,sid))
                obs['numeric_or_label_and_slot'].extend([((family,style,j,answers[j] if not answers[j].isdigit() else int(int(answers[j])>int(answers[1-j]))),int(j==win),sid) for j in (0,1)])
        assert set(strata)=={(f,t) for f in families for t in STYLES} and set(strata.values())=={n//24}
        assert all(c[0]==c[1] for c in lex.values()) and set(signed_d.values())=={n}
        assert comparisons['larger']==comparisons['smaller'] and all(token_offsets[d]==token_offsets[-d] for d in token_offsets)
        assert all(menu[f,t,i,j]==n//24 for f in families for t in ('dual_front','dual_back') for i in (0,1) for j in (0,1))
        acc={k:nuisance(v) for k,v in obs.items()}
        assert all(.4<=a<=.6 for a in acc.values()),acc
        audit[split]=dict(sources=n,pairs=2*n,targets=4*n,accepted_sides=verified,rejected_invalid_suffix=mutants,
            checked_natural_cot_work=verified//4,exact_target_classes=len(raw_forms),each_target_pos_neg_equal=True,
            sources_per_family_style={f:{st:strata[f,st] for st in STYLES} for f in families},
            wins_by_slot=signed_d,numeric_and_label_wins=comparisons,signed_token_length=token_offsets,
            equal_character_length_pairs=2*n,all_dual_first_last_winner_per_family_style=n//24,
            nuisance_held_source_accuracy=acc,physical_len=[min(lengths),max(lengths)])
    assert not set(TRAIN)&set(HELD)
    save(HOME/'checks/program-layouts.json',coords);save(HOME/'checks/data.json',audit)
    bs=blocks(read(HOME/'private/train-pairs.json'));save(HOME/'private/blocks.json',bs)
    assert len({x['program'] for x in bs if x['program']})==768
    assert [x['human'] for x in bs]==[x['pairs'] for x in read(CAL/'formal/verification/effective-blocks.json')]
    assert all(sum(coefficient(k) for b in bs if (k=='human' or (k=='program' and b['program']) or b['kl'][0]==k))/1277==mass for k,mass in MASS.items())
    print('verified',[(s,x['pairs'],x['nuisance_held_source_accuracy']) for s,x in audit.items()])
if __name__=='__main__':run()
