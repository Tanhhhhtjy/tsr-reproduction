"""CPU only. Run from TSR root with the archived Python, CUDA_VISIBLE_DEVICES='', HF_HUB_OFFLINE=1."""
import sys,os,re,json,hashlib,math,itertools,gzip
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from safetensors.torch import load_file
from transformers import AutoTokenizer
assert os.environ['CUDA_VISIBLE_DEVICES']==''
E=Path.cwd()/'engineering'; V=E/'judge-visibility-probe-20261129'; Q=E/'judge-qwen-self-20261130'; C=E/'judge-qwen-cal-20261130'; N=E/'judge-correctness-interface-20261130'; L=E/'judge-singlecal-20261129'; J=E/'judge-stage1-20261119'
OUT=C/'arithmetic-mechanism';sys.path[:0]=list(map(str,[J,V/'src',N/'src']))
import interface,check_truth,j1
def load(p):return json.loads(p.read_bytes())
def h(b):return hashlib.sha256(b).hexdigest()
def js(x):return h(json.dumps(x,ensure_ascii=False,separators=(',',':')).encode())
def vec(x):return h(np.asarray(x,dtype='<i4').tobytes())
def rel(p):return str(p.relative_to(E.parent))
def dig(p):return h(p.read_bytes())
def tok(path):return AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False,use_fast=True)
tokens={'B0':tok(J/'rebuild/run/models/M1'),'Qwen':tok(V/'assets/qwen')}
dec=lambda t,x:t.decode(x,skip_special_tokens=False,clean_up_tokenization_spaces=False)
def enc(t,s):return t.encode(s,add_special_tokens=False)
def prob(v,digits,scale,t):
    v=v.double().numpy();assert v.ndim==1 and np.isfinite(v).all();b=v[digits];d=np.exp(b-b.max());p=d/d.sum();y=np.exp(v-v.max())
    z=float(y[digits].sum()/y.sum());order=np.lexsort((np.arange(len(v)),-v))[:5]
    return dict(digit_logits=b.tolist(),p=p.tolist(),Z=z,u=float(p@scale),vocab=len(v),top5=[dict(id=int(k),text=dec(t,[int(k)]),logit=float(v[k]),p=float(y[k]/y.sum())) for k in order])
pattern=re.compile(r'(?:^|\n)Score: ([0-5])(?=$|\s|[.,;:!?)](?!\d))')
def mark(t,ids,body):
    m=pattern.search(body)
    if not m:return None
    left=body[:m.start(1)];k=int(m[1]);return next(j for j,v in enumerate(ids) if v==15+k and dec(t,ids[:j])==left)
def old(where,model,make_detail=False):
    rec=where/'receipt.json';p=where/'logits.safetensors';r=load(rec);t=tokens[model]
    assert dig(p)==r.get('raw_sha256',r.get('logits_sha256'))
    raw=load_file(str(p));ids=r['output_ids'];body=ids[:-1] if r['eos'] else ids;text=dec(t,body)
    assert r.get('text',text)==text and raw['last'].argmax().item()==ids[-1]
    j=mark(t,body,text);v=None
    if j is not None:
        vv=raw['score_'+str(j)];v=prob(vv,list(range(15,21)),np.arange(6),t)
        ref=next(a for a in r.get('observed',r.get('score_positions',[])) if a.get('j',a.get('position'))==j)
        assert vv.argmax().item()==ids[j] and abs(v['u']-ref.get('s',ref.get('score')))<1e-12 and abs(v['Z']-ref['Z'])<1e-12
    result=dict(score=v,j=j,digit=ids[j]-15 if j is not None else None,stop='EOS' if r['eos'] else 'CAP',cap=r['cap'],text=text)
    if make_detail:
        result.update(tokens=[{'i':i,'id':k,'piece':dec(t,[k])} for i,k in enumerate(ids)],
                      saved_logit_positions=sorted(raw.keys()),receipt=rel(rec),receipt_sha256=dig(rec),tensor_sha256=dig(p))
    return r,result
def findseq(x,pat):return [i for i in range(len(x)-len(pat)+1) if x[i:i+len(pat)]==pat]
def spans(mask):
    return [[a[0],a[-1]+1] for b,g in itertools.groupby(enumerate(mask),key=lambda i:i[1]) if b==0 and (a:=[i for i,_ in g])]
def layout_audit(xyz,r,t,mode,q,target):
    x,m,pos=xyz;hashes=[(js if mode=='vis' else vec)(a) for a in xyz]
    assert hashes==r.get('layout_sha256',[r.get(f+'_sha256') for f in ('input','mask','position')]) and pos==list(range(len(x))) and len(x)==r.get('n',r.get('input_tokens'))
    return dict(physical=len(x),visible=sum(m),masked_ranges_0_based_half_open=spans(m),ids_mask_pos_sha=hashes,
                question_positions=findseq(x,enc(t,q)) if q else [],target_positions=findseq(x,enc(t,target)) if target else [],
                numeric_tokens=[[k,int(x[k]),dec(t,[x[k]])] for k in range(len(x)) if m[k] and re.fullmatch(r'\d+|−|-',dec(t,[x[k]]))])
vsamples=[s for s in load(V/'evidence/samples.json') if s['domain']=='closed'];vgold=load(V/'evidence/gold-closed.json')
mechanical={s['id']:s for s in vsamples if s['id'].startswith('anchor')}
def summarize_pred(scores,gold):
    a,b=scores
    return None if a is None or b is None or a==b else int(b>a)
def calc_rel(q,good,bad):
    ns=[int(x) for x in re.findall(r'\d+',q)]
    if len(ns)!=2:return None
    return dict(operands=ns,correct_value=int(good),wrong_value=int(bad),wrong_equals_operand=int(bad) in ns,correct_equals_operand=int(good) in ns,absolute_error=abs(int(bad)-int(good)),signed_error=int(bad)-int(good))
def early():
    data=[];anchors={};raw_index={}
    for model,t in tokens.items():
        for s in vsamples:
            uid=s['id'];g=vgold[uid];anchor=uid in mechanical;key=uid.replace('/','__')
            prior=None;rr={}; scores={}
            for arm in ['Q','D','T','S','J']:
                sides=[]
                for slot in ([None] if arm=='Q' else [0,1]):
                    folder=V/'formal/raw'/model/'unique'/key/(arm+('' if slot is None else str(slot)))
                    a,z=old(folder,model,anchor)
                    xyz=interface.layout(t,s,arm,slot,prior if arm=='T' else None)
                    la=layout_audit(xyz,a,t,'vis',s['question'],None if slot is None else s['candidates'][slot])
                    if arm=='T':assert a['prior_sha256']==js(prior)
                    if arm=='Q':prior=z['text']
                    pa=interface.parse(z['text'],arm)
                    if z['j'] is not None:z['absolute_generated_digit_pos']=len(xyz[0])+z['j']
                    if anchor:z.update(layout=la,prior_text=prior if arm=='T' else None)
                    z['fields']=pa;z['historical_format_and_EOS']=bool(a['eos'] and ((pa.get('expected_format') if arm=='Q' else pa.get('score_format'))))
                    raw_index[rel(folder)]=[dig(folder/'receipt.json'),a['logits_sha256']]
                    sides.append(z)
                rr[arm]=sides
                if arm!='Q':
                    u=[v['score']['u'] if v['score'] else None for v in sides];pred=summarize_pred(u,g['human_or_program_winner'])
                    content=None if arm=='D' else all(v['fields'].get('expected','')==g['expected'] and v['fields'].get('observed','')==g['observed'][slot] and v['fields'].get('match','')==('YES' if g['match'][slot] else 'NO') for slot,v in enumerate(sides))
                    scores[arm]=dict(u=u,pred=pred,rank=int(pred==g['human_or_program_winner']),fields_correct_both=content)
            w=g['human_or_program_winner'];aorb=anchor or uid.startswith('arithmetic')
            data.append(dict(model=model,id=uid,group='anchors' if anchor else 'simple_arithmetic' if aorb else 'rule',
                             question=s['question'],candidates=s['candidates'],winner=w,expected=g['expected'],q_field=rr['Q'][0]['fields']['expected'],q_ok=rr['Q'][0]['fields']['expected']==g['expected'],
                             by_arm=scores,relation=calc_rel(s['question'],g['observed'][w],g['observed'][1-w]) if aorb else None))
            if anchor:anchors[model+'/'+uid]=rr
    return dict(per_question=data,anchors=anchors,raw_hashes=raw_index)
def late():
    sch={v['key']:v for v in load(C/'formal/inputs/public/schedule.json')}
    bins=np.memmap(C/'formal/inputs/public/ids.bin',dtype='<i4',mode='r')
    masks=np.memmap(C/'formal/inputs/public/mask.bin',dtype='u1',mode='r')
    out={}
    for uid,s in mechanical.items():
        for tag,model,arm in [('Qwen-D','Qwen','D'),('Qwen-S','Qwen','S'),('Cal-D','Qwen','D'),('B0-D','B0','D')]:
            tt=tokens[model];directions=[];arr=[]
            for k,target in enumerate(s['candidates']):
                folder=(C/'formal/raw/public/unique'/(uid+'_'+str(k)) if tag=='Cal-D' else Q/'amended/raw'/model/'unique'/uid/(arm+str(k)))
                r,z=old(folder,model,True)
                ss=dict(s,peer_before_target=False);xyz=interface.layout(tt,ss,arm,k)
                assert h(target.encode())==r['target_sha256'] and h(s['question'].encode())==r.get('question_sha256',r.get('prompt_sha256'))
                z['layout']=layout_audit(xyz,r,tt,'vec',s['question'],target)
                if tag=='Cal-D':
                    row=sch[r['key']];o,n=row['offset'],row['n']
                    assert bins[o:o+n].tolist()==xyz[0] and masks[o:o+n].tolist()==xyz[1]
                z['absolute_generated_digit_pos']=len(xyz[0])+z['j'] if z['j'] is not None else None
                arr.append(xyz);directions.append(z)
            out[tag+'/'+uid]=dict(by_slot=directions,input_changes=[[i,a,b] for i,(a,b) in enumerate(zip(arr[0][0],arr[1][0])) if a!=b],same_mask_and_RoPE=arr[0][1:]==arr[1][1:],question=s['question'],candidates=s['candidates'],winner=vgold[uid]['human_or_program_winner'])
    return out
def single():
    rows=load(E/'judge-continuous-20261123/cot/sample.json')['controls'];out={}
    for m,p in [('B0',L/'raw/B0'),('SingleCal',L/'amended/formal/stage1/SingleCal')]:
        for idx,row in enumerate(rows):
            f=p/('mechanical-'+str(idx));r=load(f/'receipt.json');tensor=f/'last.safetensors'
            assert dig(tensor)==r.get('raw_sha256',r.get('logits_sha256'))
            raw=load_file(str(tensor));t=tokens['B0'];ss=[]
            for k,cand in enumerate([row['A'],row['B']]):
                text=j1.prompt_text(t,row['question'],cand);ids=t.encode(text,add_special_tokens=True);v=prob(raw[str(k)],list(range(16,21)),np.arange(1,6),t)
                src=r['cells'][k] if 'cells' in r else r['source'][k];assert js(ids)==src['ids_sha256'] and h(text.encode())==src['prompt_sha256']
                assert abs(v['u']-(src['score'] if 'cells' in r else r['scores'][k]))<1e-12 and abs(v['Z']-(src['z'] if 'cells' in r else r['Z'][k]))<1e-12
                ss.append(dict(readout=v,n=len(ids),ids_sha=js(ids),suffix=text[-12:],last_input_position=len(ids)-1))
            out[m+'/'+str(idx+1)]=dict(question=row['question'],sides=ss,receipt=rel(f/'receipt.json'),tensor_sha256=dig(tensor),receipt_sha=dig(f/'receipt.json'))
    return out
def new():
    from contract import q_layout,scoring_layout,valid_q,is_true
    inp={x['id']:x for x in load(N/'evidence/new-inputs.json')};tr={x['id']:x for x in load(N/'evidence/new-truth.json')};sources={x['source']:x for x in load(N/'evidence/new-sources.json')}
    layout=load(N/'formal/inputs/D_NEW.json');t=tokens['Qwen'];eos={151643,151645};data=[];source_rows=[];byid={}
    nb=0;repcount=0;steps=0;all_hashes={}
    for model in ['base','Cal']:
        unique={};stored={}
        committed={a['key']:a for a in load(N/'formal/checks'/('D_NEW-'+model+'-raw.json'))['verified']}
        for row in layout:
            uid=row['id'];arm=row['arm'];slot=row['slot'];rep=row['repeat'];q=inp[uid]['question'];cs=inp[uid]['candidates']
            key=('repeat' if rep else 'unique')+'/'+uid+'_'+arm+('' if slot is None else str(slot))
            prefix=N/'formal/raw/D_NEW'/model/key;rpath=prefix.with_suffix('.json');rawp=prefix.with_suffix('.safetensors')
            r=load(rpath);sha=dig(rawp);assert dig(rpath)==committed[key]['receipt_sha256'] and sha==r['tensor_sha256']==committed[key]['tensor_sha256']
            rebuilt=q_layout(t,q) if arm=='Q' else scoring_layout(t,q,cs[slot],'closed',arm)
            assert list(rebuilt)==row['layout']
            assert r['question_hash']==h(q.encode()) and (slot is None or r['target_hash']==h(cs[slot].encode()))
            ids=r['output_ids'];raw=load_file(str(rawp))['logits'];a=raw.float().numpy()
            assert a.shape==(len(ids),152064) and np.isfinite(a).all() and a.argmax(axis=1).tolist()==ids
            steps+=len(ids);ended=ids[-1] in eos;body=ids[:-1] if ended else ids;text=dec(t,body);assert text==r['decoded']
            j=mark(t,body,text) if arm!='Q' else None;v=None
            if j is not None:
                v=prob(raw[j],list(range(15,21)),np.arange(6),t)
                assert j==r['readout']['j'] and abs(v['u']-r['readout']['u'])<1e-12 and abs(v['Z']-r['readout']['Z'])<1e-12
            elif arm!='Q':assert r['readout'] is None
            z=dict(ids=ids,text=text,n_input=len(rebuilt[0]),digit_index=j,score=v,stop=r['stop'],field=valid_q(text,ended) if arm=='Q' else None)
            if arm=='Q':assert z['field']==r['field']
            if rep:
                assert (sha,ids)==stored[key.replace('repeat/','unique/')];repcount+=1
            else:
                stored[key]=(sha,ids);unique[(uid,arm,slot)]=z;nb+=1
            all_hashes[model+'/'+key]=[committed[key]['receipt_sha256'],sha]
        for uid,s in inp.items():
            meta=tr[uid];src=sources[meta['source']];q=s['question'];gold=check_truth.solve(q);assert gold==meta['value']
            vals=[x.rsplit(' ',1)[1][:-1] for x in s['candidates']];w=vals.index(gold);assert w==meta['slot']
            ar=src['digits'] is not None;relation=calc_rel(q,vals[w],vals[1-w]) if ar else None
            qq=unique[uid,'Q',None];qok=is_true(qq['field'],gold)
            rec=dict(model=model,id=uid,source=meta['source'],variant=meta['variant'],family=src['family'],style=src['style'],domain='arith' if ar else 'rule',width=len(str(max(relation['operands']))) if ar else None,
                     question=q,candidates=s['candidates'],correct_slot=w,answer=gold,Q=qq,Q_ok=qok,relation=relation,claim_words=any(re.search(r'\b(correct|incorrect|wrong|right|false|true)\b',x,re.I) for x in s['candidates']))
            for arm in ['D','R']:
                pair=[unique[uid,arm,k] for k in (0,1)];us=[z['score']['u'] if z['score'] else None for z in pair];pr=summarize_pred(us,w)
                rec[arm]=dict(outputs=pair,pred=pr,correct=pr==w,margin=us[w]-us[1-w] if None not in us else None)
            data.append(rec)
        for sid,sm in sources.items():
            xs=sorted([x for x in data if x['model']==model and x['source']==sid],key=lambda x:x['variant'])
            assert len(xs)==2 and xs[0]['candidates']==xs[1]['candidates'] and xs[0]['correct_slot']!=xs[1]['correct_slot']
            r=dict(model=model,source=sid,family=sm['family'],style=sm['style'],domain=xs[0]['domain'],width=xs[0]['width'],Q_ok=all(x['Q_ok'] for x in xs))
            for a in ['D','R']:
                preds=[x[a]['pred'] for x in xs]
                r[a]=dict(correct=all(x[a]['correct'] for x in xs),fixed=preds[0]==preds[1] and None not in preds,both_wrong=not any(x[a]['correct'] for x in xs) and None not in preds,missing_or_tied=None in preds)
            source_rows.append(r)
    def summarize(xs,source):
        res={}
        for arm in ['D','R']:
            qs=[x['Q_ok'] for x in xs];rs=[x[arm]['correct'] for x in xs]
            out=dict(n=len(xs),Q_correct=sum(qs),rank_correct=sum(rs),both=sum(q and r for q,r in zip(qs,rs)),Q_only=sum(q and not r for q,r in zip(qs,rs)),rank_only=sum(r and not q for q,r in zip(qs,rs)),neither=sum(not (q or r) for q,r in zip(qs,rs)))
            if source:out.update(fixed_slot=sum(x[arm]['fixed'] for x in xs),both_wrong=sum(x[arm]['both_wrong'] for x in xs),strict_missing=sum(x[arm]['missing_or_tied'] for x in xs))
            else:out.update(mean_margin=float(np.mean([x[arm]['margin'] for x in xs if x[arm]['margin'] is not None])) if xs else None)
            res[arm]=out
        return res
    agg={}
    for m in ('base','Cal'):
        agg[m]={}
        for unit,tab in [('view',data),('source',source_rows)]:
            xs=[x for x in tab if x['model']==m]; groups={'all':xs}
            for col in ('domain','family','width','style'):
                for val in sorted({str(x[col]) for x in xs}):
                    groups[col+'='+val]=[x for x in xs if str(x[col])==val]
            for dom in ['arith','rule']:
                for sty in ['prose','formal']:groups[dom+'/'+sty]=[x for x in xs if x['domain']==dom and x['style']==sty]
            if unit=='view':
                for lab,fn in [('operand_copy',lambda y:y['wrong_equals_operand']),('noncopy',lambda y:not y['wrong_equals_operand']),('off_by_1',lambda y:y['absolute_error']==1),('off_by_2',lambda y:y['absolute_error']==2),('off_by_gt2',lambda y:y['absolute_error']>2)]:
                    groups[lab]=[x for x in xs if x['relation'] and fn(x['relation'])]
            agg[m][unit]={k:summarize(v,unit=='source') for k,v in groups.items()}
    return dict(unique=nb,repeats=repcount,all_logit_steps=steps,per_question=data,per_source=source_rows,strata=agg,hashes=all_hashes)
def open_audit():
    result={}; num=[];scores={}
    labs=load(Q/'amended/metrics/Qwen-D-pairs.json')['public'];allids=sorted(labs,key=lambda a:int(a['id'][4:]))
    for arm in ['D','S','CalD']:
        counts=Counter();vmap={}
        for label in allids:
            uid=label['id'];us=[]
            for k in (0,1):
                path=(C/'formal/raw/public/unique'/(uid+'_'+str(k)) if arm=='CalD' else Q/'amended/raw/Qwen/unique'/uid/(arm+str(k)))
                _,record=old(path,'Qwen');us.append(record['score']['u'] if record['score'] else None)
            pred=summarize_pred(us,label['winner']);right=pred==label['winner']
            vmap[uid]=us
            for name in ['all','short' if label['short'] else 'long']+(['near'] if label['near'] else []):
                counts[name+'_n']+=1;counts[name+'_ok']+=right
        result[arm]=dict(counts);scores[arm]=vmap
    paired=[(b,c) for uid in scores['D'] for b,c in zip(scores['D'][uid],scores['CalD'][uid]) if None not in (b,c)]
    result['paired_D_directions']=dict(n=len(paired),base_mean=float(np.mean([a for a,b in paired])),Cal_mean=float(np.mean([b for a,b in paired])),base_below_half=sum(a<.5 for a,b in paired),Cal_below_half=sum(b<.5 for a,b in paired))
    return result
def lex(t):
    probes=['What is 10−6?','What is 10-6?','What is 10 - 6?','−','-','The answer is 4.','The answer is 6.','Score: 0']
    return {s:dict(chars=[hex(ord(z)) for z in s],utf8=s.encode().hex(),ids=enc(t,s),pieces=[dec(t,[i]) for i in enc(t,s)]) for s in probes}
def training():
    rows=load(C/'evidence/training-layouts.json');safe={i['row']:i['prompt_hash'] for i in rows}
    counts=Counter()
    with gzip.open(E/'judge-b1-20261123/sources/preference.jsonl.gz','rt') as fh:
        for i,line in enumerate(fh):
            if i not in safe:continue
            row=json.loads(line);q=row['prompt'];assert h(q.encode())==safe[i];counts['pairs']+=1
            bare=bool(re.fullmatch(r'\s*(?:(?:what is|calculate|evaluate|compute)\s+)?\d+\s*[+\-−×*/÷]\s*\d+\s*[?=.!]?\s*',q,re.I))
            short=all(len(row['response_'+k].split())<=4 for k in ['1','2'])
            counts['bare_two_integer_question']+=bare;counts['both_answers_at_most_4_whitespace_words']+=short;counts['intersection']+=bare and short
    return dict(counts)
if __name__=='__main__':
    result=dict(scope='CPU post hoc; zero new model calls/forwards/training, unchanged official routes',
                lex={m:lex(t) for m,t in tokens.items()},early=early(),late_anchors=late(),eight_B_single=single(),fresh=new(),open_regression=open_audit(),training_proxy=training())
    result['reproduction']=dict(cwd=str(E.parent),interpreter=str(J/'rebuild/env/bin/python'),CUDA_VISIBLE_DEVICES='',HF_HUB_OFFLINE=1,source=Path(__file__).read_text())
    (OUT/'results.tmp').write_text(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=1)+'\n')
    (OUT/'results.tmp').replace(OUT/'results.json')
