"""Independent recovery of candidate spans from source bytes, blind maps and packet bindings."""
import sys
from collections import Counter
from pairprobe import *
from build_inputs import CLOSED, SAFETY, VIS, SEAL

def r(p):
    return json.loads(p.read_bytes())
def lines(p):
    return [json.loads(x) for x in p.read_text().splitlines()]

def main():
    protocol=r(OUT/'protocol-draft.json')
    for name,sha in protocol['files'].items():
        assert filehash(OUT/name)==sha,name
    sources=r(OUT/'checks/source-hashes.json')
    for name,sha in sources.items():
        assert filehash(ROOT/name)==sha,name
    sys.path.insert(0,str(SAFETY/'closed-generator-audit/src'))
    from restored_guard import Admission
    gate=Admission.from_seal(SEAL)
    assert protocol['prompt']['instruction']==PROMPT and tokenizer().encode(PROMPT,add_special_tokens=False)==encode(PROMPT)
    assert [encode(str(i)) for i in range(6)]==[[i] for i in DIGITS]
    dec=lambda ids:tokenizer().decode(ids,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    blinded={x['key']:x for x in r(CLOSED/'blind-directions.json')}
    prompts={v['id']:v['question'] for v in r(VIS/'evidence/self-prompts.json')}
    pkts=lines(OUT/'pair-index.jsonl')
    oldrows={v['key']:v for v in r(ENG/'judge-score-cal-20261208/postmortem/pool-candidates.json')}
    requests={(x['pair_id'],x['order']):x for x in lines(OUT/'layout-bindings.jsonl')}
    cache={}
    totals=Counter();maxlen=Counter();wide=0
    for p in pkts:
        panel=p['panel'];gid=p['group'];u=gate.index[p['keys'][0]][0];keys=u['keys']
        if (panel,gid) not in cache:
            if panel in ('public','anchor'):
                rows=[r(VIS/f'amended/inputs/{gid}/{s}.json') for s in (0,1)]
                question=rows[0]['question']; texts=[x['target'] for x in rows]
                assert question==rows[1]['question']
            elif panel=='closed':
                question=blinded[keys[0]]['question'];texts=[blinded[k]['target'] for k in keys]
                assert question==blinded[keys[1]]['question']
            else:
                assert panel=='pool'
                question=prompts[gid]
                texts=[v['text'] for v in r(VIS/f'amended/raw/Qwen/unique/{gid}/generation/receipt.json')['slots']]
            for s,k in enumerate(keys):
                assert texts[s]==gate.dispatch('evaluate',k,u['id'],question,texts,lambda _,q,t:t)
            cache[panel,gid]=(question,texts)
        question,ts=cache[panel,gid]
        i,j=p['slots']
        assert p['keys']==[keys[i],keys[j]]
        assert p['candidate_sha256']==[digest(ts[k].encode()) for k in (i,j)] and p['question_sha256']==digest(question.encode())
        if panel=='pool':
            wide+=abs(oldrows[keys[i]]['readout']['raw_verify'][1]-oldrows[keys[j]]['readout']['raw_verify'][1])>=0.30
        for order,first,second in [('AB',i,j),('BA',j,i)]:
            b=requests[p['pair_id'],order]
            seq,mask,pos,spans=layout(question,ts[first],ts[second],panel=='anchor')
            assert b['ids_i32le_sha']==tid_hash(seq) and b['mask_u8_sha']==digest(bytes(mask)) and b['rope_i32le_sha']==tid_hash(pos)
            visible=dec([t for t,m in zip(seq,mask) if m])
            body=('Question: '+compact(question)+'\nPrior from question alone (if present):\n\nResponse A: '+compact(ts[first])
                  +'\nResponse B: '+compact(ts[second])+'\n'+RUBRIC+'\n'+PROMPT)
            expected=tokenizer().apply_chat_template([{'role':'system','content':SYSTEM},{'role':'user','content':body}],
                           tokenize=False,add_generation_prompt=True)
            assert visible==expected, (p['pair_id'],order)
            assert pos==list(range(len(seq))) and len(seq)+CAP<=4096
            assert b['physical']==len(seq) and b['attended']==sum(mask)
            totals[panel]+=1;maxlen[panel]=max(maxlen[panel],len(seq)+CAP)
    assert totals=={'pool':630,'public':544,'closed':768,'anchor':8} and len(requests)==1950
    assert wide==1 and protocol['interpretation']['resolution']['wide_edges_min']==63
    print(json.dumps(dict(verified=True,source_files=len(sources),pairs=len(pkts),layouts=len(requests),
        all_masked_visible_decodes_match_native_template=True,panels=totals,max_with_generation=maxlen,
        archived_pool_wide=wide,safety_sha256=SEAL,protocol_sha256=filehash(OUT/'protocol-draft.json')),sort_keys=True))
if __name__=='__main__':main()
