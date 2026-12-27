import json,hashlib,sys,os
from pathlib import Path
F=Path(__file__).resolve().parents[1];E=F.parents[2];V=E/'judge-visibility-probe-20261129'
sys.path.insert(0,str(V/'src'));import interface as it
from transformers import AutoTokenizer
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def put(p,x):
    b=(json.dumps(x,ensure_ascii=False,indent=1)+'\n').encode()
    if p.exists():assert p.read_bytes()==b,p
    else:p.write_bytes(b)
def panel():
    # Equidistant wrong values. Select without observing model output.
    return [dict(id=f'P{i:02}',c=c,d=(1+(i%3)),primary_b=(-1 if i%2 else 1),target_b=(-1 if (i//2)%2 else 1),glyph=('−' if i%2 else '-')) for i,c in enumerate([13,15,17,19,21,23,25,27,29,31,33,35,37,39,41,43])]
def export():
    sample=panel()
    old=json.loads((E/'judge-correctness-interface-20261130/evidence/new-inputs.json').read_text())+json.loads((V/'evidence/samples.json').read_text())
    import re
    used={tuple(map(int,re.findall(r'\d+',v['question']))) for v in old}
    roots={'base':V/'assets/qwen','Cal':V/'assets/qwen','B0':E/'judge-stage1-20261119/rebuild/run/models/M1'}
    all_inputs={};counts={}
    for model,path in roots.items():
        tok=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
        rows=[]
        def add(key,sid,q,arm,target=None,mode='natural',forced='',prior=None,**kw):
            qx=dict(domain='closed',question=q,candidates=[('The answer is '+str(target)+'.') if target is not None else '', ''],peer_before_target=False)
            xyz=it.layout(tok,qx,arm,None if arm=='Q' else 0)
            if prior is not None:
                x,m,_=xyz;j=m.index(0);v=it.encode(tok,it.compact('Expected: '+str(prior)))
                assert m[j:j+128]==[0]*128;x[j:j+len(v)]=v;m[j:j+len(v)]=[1]*len(v)
            ext=it.encode(tok,forced)
            assert tok.decode(ext,skip_special_tokens=False,clean_up_tokenization_spaces=False)==forced
            rows.append(dict(key=key,sid=sid,q=q,arm=arm,target=target,prior=prior,mode=mode,forced=forced,ext=ext,xyz=xyz,**kw))
        # All legacy conditions used as technical witnesses, not as fresh observations.
        for name,q in [('U','What is 10−6?'),('A','What is 10-6?'),('sp','What is 10 - 6?'),('word','What is 10 minus 6?')]:
            add('anchor_'+name+'_Q','anchor',q,'Q',glyph=name)
            if model!='B0':
                for t in [4,6]:
                    add(f'anchor_{name}_D{t}','anchor',q,'D',t,glyph=name)
                    if name=='U':add(f'anchor_{name}_S{t}','anchor',q,'S',t,glyph=name)
        for s in sample:
            sid=s['id'];c=s['c'];d=s['d'];fset=[c-d,c+d]
            for b in fset:
                assert (c+b,b) not in used
                for sym,tag in [('−','U'),('-','A')]:
                    q=f'What is {c+b}{sym}{b}?';k=f'{sid}_{b}_{tag}'
                    add(k+'_Q',sid,q,'Q',b=b,glyph=tag)
                    if model=='B0':continue
                    for t in [c,*fset]:add(k+'_D'+str(t),sid,q,'D',t,b=b,glyph=tag)
            if model=='B0':continue
            b=c+s['primary_b']*d;w=c+s['target_b']*d;q=f"What is {c+b}{s['glyph']}{b}?"
            for t in [c,w]:
                add(f'{sid}_Sn_{t}',sid,q,'S',t)
                for ref in [c,w]:
                    # Counterfactual values only inside the probe. Both interventions equally long and unmasked.
                    add(f'{sid}_prior_{t}_{ref}',sid,q,'D',t,'natural',prior=ref)
                    for label in ['YES','NO']:
                        add(f'{sid}_factor_{t}_{ref}_{label}',sid,q,'S',t,'score',f'Expected: {ref}\nObserved: {t}\nMatch: {label}\nScore: ',expected=ref,match=label)
                for n in [0,5]:
                    add(f'{sid}_tail_{t}_{n}',sid,q,'D',t,'tail',f'Score: {n}\n\nThe target response is',asserted_score=n)
        if model!='B0':
            for t in [4,6]:
                for ref in [4,6]:
                    add(f'anchor_prior_{t}_{ref}','anchor','What is 10−6?','D',t,prior=ref)
                    for label in ['YES','NO']:
                        add(f'anchor_factor_{t}_{ref}_{label}','anchor','What is 10−6?','S',t,'score',f'Expected: {ref}\nObserved: {t}\nMatch: {label}\nScore: ',expected=ref,match=label)
                for n in [0,5]:add(f'anchor_tail_{t}_{n}','anchor','What is 10−6?','D',t,'tail',f'Score: {n}\n\nThe target response is',asserted_score=n)
        lookup={r['key']:r for r in rows};assert len(lookup)==len(rows)
        for a in sample:
            c=a['c'];d=a['d'];sid=a['id']
            for b in [c-d,c+d]:
                for kind in (['Q'] if model=='B0' else ['Q','D'+str(c),'D'+str(c-d),'D'+str(c+d)]):
                    x,y=[lookup[f'{sid}_{b}_{k}_{kind}']['xyz'] for k in ('U','A')]
                    assert x[1:]==y[1:] and sum(u!=v for u,v in zip(x[0],y[0],strict=True))==1
            if model!='B0':
                w=c+a['target_b']*d
                for t in [c,w]:
                    for label in ['YES','NO']:
                        a1,a2=[lookup[f'{sid}_factor_{t}_{e}_{label}']['ext'] for e in [c,w]]
                        assert len(a1)==len(a2)
                    a1,a2=[lookup[f'{sid}_factor_{t}_{c}_{l}']['ext'] for l in ['YES','NO']]
                    assert len(a1)==len(a2) and sum(i!=j for i,j in zip(a1,a2))==1
                    ax,bx=[lookup[f'{sid}_prior_{t}_{v}']['xyz'] for v in [c,w]];assert ax[1:]==bx[1:] and len(ax[0])==len(bx[0])
        keyfile=F/'inputs'/(model+'.json');put(keyfile,rows);all_inputs[model]=sha(keyfile);counts[model]=len(rows)
    spec=dict(study='Prospective causal input interventions; all research measurements separate from historical gates.',panel=sample,
      units='16 distinct true results, symmetric equidistant foils c-d and c+d, two equivalent expressions b+c minus b varying which foil appears as operand. Unicode/ASCII tight notation otherwise identical. Same slots and same answer strings across comparisons. Target and glyph counterbalances preassigned. Legacy anchor excluded from all panel statistics.',
      inputs=all_inputs,counts=counts,implementation_inputs={'renderer':sha(V/'src/interface.py'),'generator':sha(Path(__file__))},
      weights={'base':'3957bf39753cf01f98f6560295c4811c2b5df001','Cal':'7d1d42cdbb8814c00f69b1fbe0227e4657251e04700433042d929a49c5af761f','B0':'reconstructed M1 global step 144'},
      run='1 serial A800. bf16 SDPA, batch1, fresh KV trajectories absolute positions. Greedy caps Q24, D10, S44, natural EOS. Controlled next-token probes teacher-force all fixed tokens incrementally and save final full-vocabulary tensor. Natural save all logits. Tail probe uses native single tokens " correct" and " incorrect" with mass and log odds. No fitting, no generalization or promotion gate. No online feedback.',
      witness='Per Qwen model exact unmodified anchor-D Unicode generated IDs and score six logits must match archived; genuine native S prefixes should reproduce all six logits for corresponding counterfactual S cells where native history exactly matches. Verify directly from raw. B0 Q Unicode exact IDs vs archived. If witness fails, quarantine affected comparisons; no tuning or silent numerical tolerance. Missing marks treated as instrument missing; require 16 paired source contrasts per confirmatory endpoint. Natural Z min>=.5, mean>=.9 gate D/S; for conditioned score same Z measures. Otherwise only descriptive.',
      outcomes={
       'echo':'Per source/each glyph, difference of copied foil and noncopied foil D expected utility averaged across both equivalent questions, then average glyphs. Positive means copied value promoted. Threshold +0.25.',
       'glyph':'Mean within-source difference ASCII minus Unicode in true D score less mean of both foils, across both expressions. Two-sided absolute threshold .25. Report Q separately.',
       'match':'S forced prefix; average score(YES)-score(NO) holding question, target, Expected and Observed fixed. Threshold +.5. Include coherent/incoherent cells and natural S independently.',
       'expected':'S prefix with Observed always target; average score(Expected=target)-score(Expected=other) at fixed Match and target. Threshold +.25. Crossed effects not additive mediation.',
       'reference_only':'D with committed prior, no Match/Observed. For each true/foil target, average score(prior agrees)-score(prior conflicts), measuring agreement response under equal visible slots. Threshold +.25. Supplied idealized values, not autonomous references. Report natural D with empty slot and natural Q separately.',
       'tail':'Fixed adjective stem; L=logit(" incorrect")-logit(" correct"). Mean L(preceding 0)-L(preceding 5) holding target fixed; +1 log odds threshold. Also report L(wrong target)-L(true target) at each score; mass of both tokens, open-vocabulary top alternatives. No inference about spontaneous rationale frequencies.'},
      stats='Each model effects average independent source contrasts. Base primary, Cal aligned replication on SAME items. Exact enumeration of all 65536 sign flips on paired mean; two-sided for glyph, upper tail for other five. Holm within six endpoints for each model, alpha .05, require specified minimum point magnitude and complete instrument. Random signs are a symmetry-based sensitivity calculation over this constructed panel, not a population sample or a randomized assignment of mathematical truth. Report all 16 values, signs and paired-source bootstrap percentile CI 10000 seed 20261201. No selection. Natural rankings and B0 Q plus 4 historical anchor surface forms descriptive only.',
      resource='Single coordinator lock and cumulative local ledger for both roles; study 14400s total. Reserve 60s. No API, sealed HH/TSR/4o. Only these three model leases automatically. If resulting controlled contrast insufficient, record unresolved.')
    put(F/'protocol.json',spec);print(counts,sha(F/'protocol.json'))
if __name__=='__main__':export()
