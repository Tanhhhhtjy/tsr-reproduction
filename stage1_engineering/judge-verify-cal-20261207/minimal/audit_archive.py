"""Read-only CPU batch audit. Write derived evidence only alongside this script."""
import hashlib,json,os,re,sys
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
from tokenizers import Tokenizer
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from checker import audit
E=HERE.parents[1];H=E/'judge-verify-then-score-20261206'
SELF=E/'judge-qwen-self-20261130'
ORIG="Assess only the target. In at most four short lines, check its claims, calculations, and final answer step by step against the question. Give a low score if the final result is wrong. Then on the final line write exactly: Score: <integer from 0 to 5>."
INSERTIONS={
    'A':"If the target chooses by position, judge the value at that position in its own list. Attribute only claims and reasoning the target actually states.",
    'B':"Resolve first, second, earlier, or later against the target's own list before judging its choice. Do not credit or criticize the target for claims or reasoning it never gave."}
def sha_bytes(b):return hashlib.sha256(b).hexdigest()
def sha(f):return sha_bytes(f.read_bytes())
def text_sha(s):return sha_bytes(s.encode())
def read(f):return json.loads(f.read_text())
def put(name,data):(HERE/name).write_text(json.dumps(data,indent=2,ensure_ascii=False,sort_keys=True,allow_nan=False)+'\n')
def layout(x,m):return text_sha(json.dumps([x,m,list(range(len(x)))],separators=(',',':')))
def load_sources():
    src={r['source']:r for r in read(E/'judge-direct-verifiable-20261204/private/held-truth.json')}
    info={}
    for r in read(H/'truth.json'):
        for slot,k in enumerate(r['keys']):
            if r['group']=='anchor':
                obj=read(SELF/'amended/inputs'/r['id']/f'{slot}.json');q,t=obj['question'],obj['target']
            else:
                obj=src[r['source']]['rows'][r['variant']];q,t=obj['question'],obj['slots'][slot]
            info[k]=(q,t,r['source'],r['style'],slot==r['winner_slot'])
    truth=read(H/'public/truth.json')
    for r in truth['public']:
        for slot,k in enumerate(r['keys']):
            obj=read(SELF/'amended/inputs'/r['id']/f'{slot}.json');info[k]=(obj['question'],obj['target'],r['id'],'public',None)
    qs={e['id']:e['question'] for e in read(SELF/'evidence/self-prompts.json')}
    for r in truth['pool']:
        group=r['id'];slots=read(SELF/'amended/raw/Qwen/unique'/group/'generation/receipt.json')['slots']
        for s in r['slots']:info[s['key']]=(qs[group],slots[s['slot']]['text'],group,'pool',None)
    return info
def summarize(rows):
    n=len(rows);flags=['denies_prompt','irrelevant','denies_option','invented_reason'];states=Counter(z['state'] for z in rows)
    return dict(n=n,groundable=sum(z['groundable'] for z in rows),aligned=states['aligned'],mismatch=states['mismatch'],unresolved=states['unresolved'],no_reference=states['no_reference'],menu_conflict=sum(bool(z['menu_conflicts']) for z in rows),attributed=states['aligned']+states['mismatch'],
                unsupported_reason=sum(bool(z['unsupported_reason']) for z in rows),grounded_second_issue=sum(z['any_unwritten_evidence'] for z in rows),issue1=sum(z['issue1'] for z in rows),issue2=sum(z['issue2'] for z in rows),issue2_anchored=sum(z['issue2_anchored'] for z in rows),both=sum(z['issue1'] and z['issue2'] for z in rows),
                guard_categories={f:sum(any(a['type']==f for a in z['guards']) for z in rows) for f in flags},
                total_tokens=sum(z['output_tokens'] for z in rows),median_tokens=float(np.median([z['output_tokens'] for z in rows])),p90_tokens=float(np.quantile([z['output_tokens'] for z in rows],.9)),cap=sum(z['stop']=='CAP' for z in rows),missing_score=sum(z['missing_score'] for z in rows),worker_seconds=sum(z['worker_seconds'] for z in rows))
def main():
    if os.environ.get('CUDA_VISIBLE_DEVICES')!='':raise RuntimeError('Run with CUDA_VISIBLE_DEVICES empty')
    tfile=E/'judge-visibility-probe-20261129/assets/qwen/tokenizer.json'
    tok=Tokenizer.from_file(str(tfile));enc=lambda s:tok.encode(s,add_special_tokens=False).ids
    dec=lambda ids:tok.decode(ids,skip_special_tokens=False)
    info=load_sources();ev=[];pins={};layout_max=defaultdict(dict)
    prompt={k:ORIG.replace(' Give a low score', ' '+s+' Give a low score') for k,s in INSERTIONS.items()}
    for d,hash_name in [(H,'receipt-hashes.json'),(H/'public','raw-hashes.json')]:
        p=read(d/'protocol-draft.json');verify=read(d/'verification.json');assert sha(d/'protocol-draft.json')==read(d/'freeze.json')['protocol']==verify['protocol'] and p['instruction']==ORIG
        assert sha(d/hash_name)==verify.get('raw_manifest',verify.get('raw_index_sha256'))
        for f in [d/'protocol-draft.json',d/'layout-bindings.json',d/'truth.json',d/hash_name,d/'resource-ledger.json']:pins[str(f.relative_to(E))]=sha(f)
        assert sha(d/'layout-bindings.json')==p.get('layout_sha',p.get('layout_manifest'))
        assert sha(d/'truth.json')==p.get('metadata_sha',p.get('labels_sha256'))
        assert all(sha(d/'inputs'/f)==h for f,h in p['new_package'].items())
        hashes=read(d/hash_name);links={r['key']:r for r in read(d/'layout-bindings.json')}
        xx=np.memmap(d/'inputs/ids.bin','<i4','r');mm=np.memmap(d/'inputs/mask.bin','u1','r')
        prev=enc(ORIG+p['chat_tail']);reps={k:enc(v+p['chat_tail']) for k,v in prompt.items()}
        for r in read(d/'inputs/index.json'):
            k=r['key'];g=r['group'];q,t,source,style,pos=info[k];link=links[k]
            assert text_sha(t)==link.get('candidate',link.get('candidate_sha256')) and text_sha(q)==link.get('question',link.get('question_sha256'))
            f=d/'raw'/k/'receipt.json';h=sha(f);assert h==hashes[k]['receipt'];rc=read(f)
            assert rc['protocol']==verify['protocol'] and rc['layout']==r['layout']==link['new_layout']
            n=r['length'];off=r['offset'];x=xx[off:off+n].tolist();m=mm[off:off+n].tolist();split=n-len(prev)
            assert x[split:]==prev and all(m[split:]) and layout(x,m)==r['layout'] and m.count(0)==(160 if g=='anchor' else 1184)
            if g in ('public','closed'):
                visible=dec([v for v,b in zip(x,m) if b])
                assert visible.endswith(ORIG+p['chat_tail'])
                for name,new in reps.items():
                    y=x[:split]+new;mask=m[:split]+[1]*len(new)
                    assert dec([v for v,b in zip(y,mask) if b])==visible[:-len(ORIG+p['chat_tail'])]+prompt[name]+p['chat_tail']
                    assert len(y)+192<=4096
                    old=layout_max[name].get(g,{})
                    if len(y)>old.get('input',0):layout_max[name][g]=dict(input=len(y),with_cap=len(y)+192,remaining=4096-len(y)-192,key=k,old_with_cap=len(x)+192)
            ids=rc['output_ids'];non_eos=ids[:-1] if ids[-1] in (151643,151645) else ids
            hits=[j for j,v in enumerate(non_eos) if 15<=v<=20 and dec(non_eos[:j]).rstrip().endswith('Score:')]
            body=dec(non_eos[:hits[0]]).rsplit('Score:',1)[0] if hits else dec(non_eos)
            a=audit(q,t,body,style)
            # Retain offsets and bindings, not free-form public questions or critiques.
            ev.append(dict(**a,key=k,group=g,source=source,style=style,positive=pos,receipt_sha=h,body_sha=text_sha(body),question_sha=text_sha(q),target_sha=text_sha(t),missing_score=not hits,output_tokens=len(ids),stop=rc['stop'],worker_seconds=rc['seconds']))
    assert len({r['key'] for r in ev})==len(info)==len(ev)==1462 and Counter(r['group'] for r in ev)=={'closed':768,'public':574,'pool':112,'anchor':8}
    group={g:summarize([r for r in ev if r['group']==g]) for g in ('closed','anchor','public','pool')}
    selections=dict(whole=ev,first_archive=[r for r in ev if r['group'] in ('closed','anchor')],second_archive=[r for r in ev if r['group'] in ('public','pool')],dual=[r for r in ev if r['menu'] and r['group']=='closed'],dual_false=[r for r in ev if r['menu'] and r['group']=='closed' and not r['positive']])
    with (HERE/'directions.jsonl').open('w') as out:
        for v in ev:out.write(json.dumps(v,ensure_ascii=False,sort_keys=True)+'\n')
    put('baseline.json',dict(by_group=group,other={k:summarize(rr) for k,rr in selections.items()},by_closed_style={s:summarize([r for r in ev if r['style']==s]) for s in ('short','natural_cot','dual_front','dual_back')},evidence_sha256=sha(HERE/'directions.jsonl'),input_pins=pins,checker_sha=sha(HERE/'checker.py'),old_protocols_verified=True,api=0,gpu_seconds=0))
    put('prompts-layout.json',dict(tokenizer_sha=sha(tfile),original=ORIG,original_tokens=len(enc(ORIG)),primary='A',bound_directions=1342,variants={k:dict(text=v,addition=INSERTIONS[k],full_tokens=len(enc(v)),addition_tokens=len(enc(' '+INSERTIONS[k])),net_tokens=len(enc(v))-len(enc(ORIG)),physical_delta=len(enc(v+p['chat_tail']))-len(prev),maxima=layout_max[k],instruction_sha=text_sha(v)) for k,v in prompt.items()}))
    assert all(max(len(enc(' '+s)),len(enc(prompt[k]))-len(enc(ORIG)))<=45 for k,s in INSERTIONS.items())
if __name__=='__main__':main()
