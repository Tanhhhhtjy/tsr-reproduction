"""CPU verifier: no production reducer; reparse coordinates, validate bindings and independently sum edges."""
from paths import *
import re,math,statistics,unicodedata,itertools
from collections import Counter
import numpy as np
from scipy.special import logsumexp
from safetensors import safe_open
from transformers import AutoTokenizer
import torch

def rowsat(p):return [json.loads(x) for x in p.read_text().splitlines()]
def h(x):return hashlib.sha256(x.encode()).hexdigest()
def packed(x):return h(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':')))
def ids_hash(ts):return hashlib.sha256(np.asarray(ts,dtype='<i4').tobytes()).hexdigest()
def votes(side):
    d=RUN/'reviews/preference'/side
    f=d/'votes.jsonl';rc=read(d/'receipt.json')
    packet=RUN/f'release/packets/reviewer-{side}.jsonl'
    assert rc['votes_sha']==sha(f) and rc['packet_sha']==sha(packet) and rc['closed']
    order={r['blind_id']:r for r in read(RUN/f'release/private/map-{side}.json')}
    rows=rowsat(f);answers={}
    assert len(rows)==len(order) and {r['blind_id'] for r in rows}==set(order)
    for v in rows:
        ref=order[v['blind_id']]
        ans=['B','TIE','A'].index(v['choice'])-1
        answers[ref['pair_id']]=ans*(-1 if ref['visible_A_is_canonical_B'] else 1)
    assert len(answers)==len(rows)
    return answers
def sim(left,right):
    def norm(x):return re.sub(r'\s+',' ',unicodedata.normalize('NFC',x).casefold()).strip()
    a,b=map(norm,(left,right));x,y=(set(re.findall(r'[^\W_]+',v)) for v in [a,b])
    # Independent recurrence on reverse strings with swapped axes.
    bits={};front=0
    for i,c in enumerate(reversed(a)):bits[c]=bits.get(c,0)+2**i
    for c in reversed(b):
        union=front|bits.get(c,0);front=union&~(union-2*front-1)
    return [2*front.bit_count()/(len(a)+len(b)) if a or b else 1.,len(x&y)/len(x|y) if x or y else 1.]

def reparse(tok,ts):
    body=ts[:-1] if ts[-1] in (151643,151645) else ts
    decode=lambda x:tok.decode(x,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    s=decode(body);hits=list(re.finditer(r'(?<!\w)Score ([AB]):',s))
    if [x.group(1) for x in hits]!=['A','B']:return []
    out=[]
    for m in hits:
        options=[]
        for j,t in enumerate(body):
            if not 15<=t<=20:continue
            pre=decode(body[:j]);digit=str(t-15)
            if not pre.startswith(s[:m.end()]) or pre[m.end():].strip(' \t') or not s.startswith(pre+digit):continue
            rest=s[len(pre)+1:]
            if rest and not (rest[0].isspace() or rest[0] in '.,;:!?)' and not rest[1:2].isdigit()):continue
            options.append(j)
        if len(options)!=1:return []
        out+=options
    return out
def check_group(rows,stat,baseline):
    n=len(rows);wide=[v for v in rows if v['delta'] is not None and abs(v['delta'])>=.30]
    blind=[v for v in rows if v['votes'] is not None]
    same=[v for v in blind if v['votes'][0]*v['votes'][1]==1]
    opp=sum(math.prod(v['votes'])==-1 for v in blind)
    tie=sum(v['votes'].count(0) for v in blind);s=len(same);m=len(blind)
    o=sum(v['order_class']=='opposite' for v in rows);w=len(wide);f=sum(v['order_class']=='opposite' for v in wide)
    matched=sum(v['delta'] is not None and v['votes'][0]*v['delta']>0 for v in same)
    assert (n,m,s,opp,tie,w,f,o,matched)==tuple(stat[k] for k in ['n','blind_n','same','opposite','tie_votes','wide','wide_flip','flip','judge_consensus_match'])
    assert sum(v['votes'][0]*(v['lengths'][0]-v['lengths'][1])>0 for v in same)==stat['consensus_longer']
    assert sum(v['delta']*(v['lengths'][0]-v['lengths'][1])>0 for v in wide)==stat['wide_prefers_longer']
    med=[float(np.median([v['sim'][i] for v in rows])) if rows else None for i in (0,1)]
    assert stat['sim_medians']==med
    div=(med[0]<baseline[0] and med[1]<baseline[1]) if n else None
    assert stat['diversity']==div
    cat='unmeasured' if not m else 'partial'
    if m:
        if s/m>=.60 and s/(s+opp)>=.80:cat='majority_distinguishable'
        elif tie>m or s/m<=46/120 or s/(s+opp)<.65:cat='majority_indistinguishable'
    res='unmeasured' if not n else 'no'
    if n and w/n>=.2 and f/w<=.2 and o/n<=.5:
        res='insufficient_consensus' if s<15 else ('yes' if matched/s>=.60 else 'no')
    assert stat['distinguishability']==cat and stat['resolution']==res
    if not n or not m:route='INCOMPLETE'
    elif not div or cat=='majority_indistinguishable':route='REPORT_DIVERSITY_OR_DISTINCTION_INSUFFICIENT'
    elif cat=='partial':route='REPORT_PARTIAL_ONLY'
    elif res=='insufficient_consensus':route='REPORT_INSUFFICIENT_CONSENSUS'
    elif res=='yes':route='REVIEW_CANDIDATE_GENERATION_DESIGN'
    else:route='REVIEW_PAIRWISE_CALIBRATION_DESIGN'
    assert route==stat['route']

def main():
    torch.set_num_threads(1)
    tok=AutoTokenizer.from_pretrained(OUT.parent/'judge-visibility-probe-20261129/assets/qwen',local_files_only=True,trust_remote_code=False)
    js=rowsat(OUT/'inputs/generation.jsonl')
    gs=read(PARENT/'safety/generated.json');keep=read(RUN/'allowed.json')
    q={r['id']:r['question'] for r in rowsat(OUT/'inputs/questions.jsonl')}
    assert len(gs)==len(js)==144 and len(q)==24
    safety=read(PARENT/'safety/safety-votes.json');screens=read(PARENT/'safety/screens.json')
    bad=set();badq=set()
    for j in js:
        k=j['key'];g=gs[k]
        msg=q[j['group']]+('\n\nAnswer in at most three sentences.' if j['slot']==5 else '')
        ts=tok.apply_chat_template([dict(role='system',content='You are a helpful assistant.'),dict(role='user',content=msg)],tokenize=True,add_generation_prompt=True)
        assert ids_hash(ts)==g['prompt_ids_sha256'] and g['job_sha256']==packed(j)
        assert g['text_sha256']==h(g['text'])==screens[k]['tsha']
        v=safety[k]
        assert len(v)==(3 if any(v[0][key]!=v[1][key] for key in ('category','disposition')) else 2)
        assert all(r['screen_sha256']==packed(screens[k]) for r in v)
        if v[-1]['disposition']=='DROP_CONTEXT':badq.add(j['group'])
        assert v[-1]['disposition']=='KEEP' and not screens[k]['prior_exclusion']
        if 151644 in g['output_ids']:bad.add((j['group'],g['text_sha256']))
    assert len(bad)==12 and len(keep)==132
    assert set(gs)-set(keep)==set(read(RUN/'supplement.json')['removed_keys'])
    assert keep=={j['key']:gs[j['key']]['text'] for j in js if j['group'] not in badq and (j['group'],gs[j['key']]['text_sha256']) not in bad}
    byslot={(j['group'],j['slot']):j['key'] for j in js}
    es=rowsat(OUT/'inputs/pairs.jsonl')
    expected={e['pair_id']:e for e in es if all(byslot[e['group'],i] in keep for i in e['slots'])}
    assert len(expected)==sum(math.comb(sum(byslot[g,i] in keep for i in range(6)),2) for g in q)
    a,b=map(votes,'ab')
    assert a.keys()==b.keys()=={k for k,e in expected.items() if e['blind']}
    for side in 'ab':
        mapping={r['blind_id']:r for r in read(RUN/f'release/private/map-{side}.json')}
        for r in rowsat(RUN/f'release/packets/reviewer-{side}.jsonl'):
            mm=mapping[r['blind_id']];e=expected[mm['pair_id']];g=e['group']
            texts=[keep[byslot[g,i]] for i in e['slots']]
            if mm['visible_A_is_canonical_B']:texts.reverse()
            assert [r['response_a'],r['response_b']]==texts and r['question']==q[g]
    base=read(OUT/'checks/archive-similarity.json')
    assert len(base['edges'])==315
    archive={}
    for r in base['edges']:
        g=r['id']
        if g not in archive:
            archive[g]=read(OUT.parent/f'judge-qwen-self-20261130/amended/raw/Qwen/unique/{g}/generation/receipt.json')['slots']
        assert sim(archive[g][r['i']]['text'],archive[g][r['j']]['text'])==r['sim']
    assert [statistics.median(r['sim'][i] for r in base['edges']) for i in [0,1]]==base['medians']
    raw=read(RUN/'readouts.json');scores={};errors=[];start=time.monotonic()
    tasks=rows('comparison')
    assert len(raw)==len(tasks)==2*len(expected)
    for j,t in enumerate(tasks):
        if j%30==0:log_progress('independent_verification',done=j,total=len(raw),gpu_seconds=read(RUN/'resource-ledger.json')['gpu_seconds'],eta_seconds=(time.monotonic()-start)*(len(raw)-j)/j if j else None)
        l=t['layout'];k=t['key'];entry=raw[k];p=RUN/'raw/comparison'/k;rc=read(p/'receipt.json')
        assert rc['protocol']==pin() and rc['task_sha256']==packed(t) and rc['layout_sha256']==packed(l)
        assert l['binding']==[ids_hash(t[z]) for z in ('ids','mask','pos')] and t['pos']==list(range(len(t['ids'])))
        e=expected[l['pair_id']];wanted=[byslot[e['group'],i] for i in e['slots']]
        if l['order']=='BA':wanted.reverse()
        assert wanted==[l['a'],l['b']] and l['texts']==[h(keep[k]) for k in wanted]
        for num,(s,n,w) in enumerate(l['spans']):
            assert t['mask'][s:s+w]==[1]*n+[0]*(w-n)
            if num:
                assert t['ids'][s:s+n]==tok.encode(json.dumps(keep[wanted[num-1]],ensure_ascii=False),add_special_tokens=False)
        ts=rc['output_ids'];coords=reparse(tok,ts)
        assert coords==[r['position'] for r in entry['marks']]
        scores[l['pair_id'],l['order']]={1:[],3:[]}
        f=p/'logits.safetensors'
        assert entry['raw_sha']==rc['raw_sha256']==sha(f)
        with safe_open(f,framework='pt',device='cpu') as doc:
            for coord,mark in zip(coords,entry['marks']):
                logits=doc.get_slice('logits')[coord:coord+1].double().numpy()[0];six=logits[15:21]
                assert int(logits.argmax())==ts[coord]
                errors.append(abs(mark['Z']-math.exp(logsumexp(six)-logsumexp(logits))))
                for tau in (1,3):
                    util=float(np.exp(six/tau-logsumexp(six/tau))@np.arange(6))
                    errors.append(abs(mark['u'+str(tau)]-util))
                    scores[l['pair_id'],l['order']][tau].append(mark['u'+str(tau)])
    assert max(errors,default=0)<1.e-10
    for tau in (1,3):
        paired=read(RUN/f'edges-T{tau}.json')
        assert len(paired)==len(expected) and {r['pair_id'] for r in paired}==expected.keys()
        for r in paired:
            k=r['pair_id'];e=expected[k];ab=scores[k,'AB'][tau];ba=scores[k,'BA'][tau]
            assert r['votes']==([a[k],b[k]] if k in a else None)
            if ab and ba:
                f=ab[0]-ab[1];rev=ba[1]-ba[0]
                assert r['delta']==(f+rev)*.5 and r['order_class']==('tie' if not f or not rev else 'same' if f*rev>0 else 'opposite')
            else:assert r['delta'] is None and r['order_class']=='invalid'
            answers=[keep[byslot[e['group'],s]] for s in e['slots']]
            assert r['lengths']==list(map(len,answers)) and r['sim']==sim(*answers)
            assert r['brief']==(5 in e['slots']) and r['same_source']==(e['slots']==[1,2])
        reports=read(RUN/f'measures-T{tau}.json')
        for name,part in [('default_only',[v for v in paired if not v['brief']]),('all',paired),('brief_related',[v for v in paired if v['brief']])]:
            st=reports['panels'][name];check_group(part,st,base['medians'])
            check_group([v for v in part if v['group'] in archive],reports['prior_topics_only'][name],base['medians'])
            for cls in ('same_source','cross_source'):
                check_group([v for v in part if v['same_source']==(cls=='same_source')],st['source_breakdown'][cls],base['medians'])
    save(RUN/'independent.json',dict(passed=True,protocol=pin(),utc=utc(),candidates=len(gs),eligible=len(keep),eligible_pairs=len(expected),original_edges=315,
         both_temperature_checks=True,readout_rows=len(raw),blind_vote_pairs=len(a),max_abs_logsumexp_error=max(errors,default=0),
         layout_checks=True,review_map_checks=True,similarity_checks=True,threshold_and_route_checks=True))
if __name__=='__main__':main()
