"""Validate 2,304 original receipts, apply the frozen selector, prepare two blind packets."""
import hashlib,json,random,re,sys
from collections import Counter,defaultdict
from io_util import *
sys.path.insert(0,str(P/'src'))
from rules import marks,pilot_upper
from selection import adjudicate,blind_review_ids,seed
from trace_checks import assess
from tokenizers import Tokenizer
from safetensors import safe_open
import numpy as np
D=P/'pilot'
def hide_explicit_grade(text):
    digit=r"(?:[0-5]|zero|one|two|three|four|five)"
    patterns=[rf"\b(?:a\s+)?(?:rating|score|grade)\s*(?:(?:of|is|would be|should be)\s+|[=:]\s*){digit}\b(?:\s*(?:/|out of)\s*(?:5|five))?",
              rf"\b(?:earns?|deserves?|award(?:ed)?|give(?:n)?)\s+(?:it\s+|the (?:target|response)\s+)?(?:a\s+)?{digit}\s*(?:points?\b|/\s*5\b|out of five\b)",
              rf"\b{digit}\s*(?:out of (?:five|5)|/\s*5)\s*(?:points?|rating|score)\b"]
    for pattern in patterns:text=re.sub(pattern,"[redacted]",text,flags=re.I)
    return text
def jsonl(path,rows):
    path.parent.mkdir(exist_ok=True,parents=True)
    buf=''.join(json.dumps(r,ensure_ascii=False,sort_keys=True)+'\n' for r in rows)
    if path.exists():assert path.read_text()==buf
    else:path.write_text(buf)
def main():
    bind_filter_snapshot()
    tok=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    decode=lambda t:tok.decode(t,skip_special_tokens=False)
    ids=set(read(P/'data/pilot.json'));sources=[s for s in read(P/'data/train-sources.json') if s['source'] in ids]
    pairs=[p for p in read(P/'data/train-pairs.json') if p['source'] in ids]
    index={r['key']:r for r in read(D/'inputs.json')}
    questions={r['key']:r for r in read(P/'data/train-directions.json') if r['key'] in index}
    receipts=[];by_hash={};inputs=read(D/'input-seal.json')
    for k in sorted(index):
        for j in range(8):
            f=D/'raw'/k/f'{j}.json';r=read(f);rh=hash_file(f)
            assert (r['key'],r['draw'],r['seed'])==(k,j,seed(k,j))
            assert r['protocol_sha']==protocol() and r['binding']==index[k]['binding'] and r['base_manifest']==inputs['model_manifest']
            output=r['output_ids'];assert 1<=len(output)<=192 and not {151643,151645}.intersection(output[:-1])
            assert (r['stop']=='EOS' and output[-1] in (151643,151645)) or (r['stop']=='CAP' and len(output)==192 and output[-1] not in (151643,151645))
            h=marks(output,decode);n=h[0] if h else None;assert n==r['first']
            if n is not None:
                sf=f.with_suffix('.safetensors');assert hash_file(sf)==r['score_sha']
                with safe_open(sf,framework='pt',device='cpu') as t:
                    x=t.get_tensor('logits');assert list(x.shape)==[152064] and bool(x.isfinite().all())
            else:assert r['score_sha'] is None
            receipts.append(dict(**r,receipt_sha=rh));by_hash[rh]=r
    assert len(receipts)==2304 and len(by_hash)==2304
    sel,med,reasons,evidence=adjudicate(sources,pairs,receipts,decode)
    cells=defaultdict(list)
    for s in sorted(sources,key=lambda s:s['source']):
        rows=[r for r in evidence if r['source']==s['source']]
        assert len(rows)==2
        cells[s['family'],s['style']].append([sum(r['true_ok'] for r in rows),sum(r['false_ok'] for r in rows)])
    u=pilot_upper(cells)
    pos=sum(r['true_ok'] for r in evidence);neg=sum(r['false_ok'] for r in evidence)
    both=sum(r['true_ok'] and r['false_ok'] for r in evidence)
    put(D/'selection.json',dict(selected=sel,cell_medians={'/'.join(k):v for k,v in med.items()},counts=dict(reasons),views=evidence))
    why_by_key={};truth={}
    for p in pairs:
        s=next(s for s in sources if s['source']==p['source']);a=s['rows'][p['variant']];b=s['rows'][1-p['variant']]
        for j,k in enumerate(p['keys']):truth[k]=(p['family'],a['question'],a['value'],b['value'],p['winner_slot']==j)
    for r in receipts:
        sp,why=assess(r['output_ids'],r['stop'],decode,*truth[r['key']])
        why_by_key[r['key']+'/'+str(r['draw'])]=dict(receipt_sha=r['receipt_sha'],decision=why)
    put(D/'raw-manifest.json',why_by_key)
    put(D/'coverage.json',dict(protocol=protocol(),draws=2304,sources=72,views=144,directions=288,qualified=len(sel),qualified_positive=pos,positive_n=144,qualified_negative=neg,negative_n=144,both=both,totals=[288,144,144],upper97_5=u['upper'],lower_floors=[.70,.75,.60],futile=u['futile'],cell_source_counts={'/'.join(k):v for k,v in cells.items()},rejection_funnel=dict(reasons)))
    rejected=[k for k,v in why_by_key.items() if v['decision']!='OK']
    rejectspot=sorted(rejected,key=lambda v:hashlib.sha256(('VerifyCal/rejection16/'+v).encode()).digest())[:16]
    put(D/'rejected16.json',[dict(id=k,**why_by_key[k]) for k in rejectspot])
    if len(sel)>=32:
        keys=blind_review_ids(sel);directory=D/'blind'
        # Fix the random blinding nonce once. It does not affect selection or sampling.
        nf=directory/'private/nonce';nf.parent.mkdir(exist_ok=True,parents=True)
        if not nf.exists():nf.write_bytes(os.urandom(32));nf.chmod(0o600)
        salt=nf.read_bytes()
        private={};pack={}
        for side in 'ab':
            lines=[]
            for k in keys:
                b=hashlib.sha256(salt+side.encode()+k.encode()).hexdigest()[:24];s=sel[k]
                text=decode(by_hash[s['prefix_ref']]['output_ids']).split('Score:',1)[0].strip()
                assert text==s['body'].strip() and 'score:' not in text.lower()
                private[side+':'+b]=dict(key=k,receipt_sha=s['prefix_ref'])
                lines.append(dict(blind_id=b,question=questions[k]['question'],candidate=questions[k]['target'],check=hide_explicit_grade(text)))
            lines.sort(key=lambda r:hashlib.sha256(salt+r['blind_id'].encode()).digest())
            f=directory/side/'packet.jsonl';jsonl(f,lines);pack[side]=dict(count=len(lines),sha256=hash_file(f))
        put(directory/'private/mappings.json',private);put(directory/'seal.json',pack)
    seconds=sum(r['seconds'] for r in receipts);total=sum(len(r['output_ids']) for r in receipts)
    ledger=read(P/'resource-ledger.json');charge=ledger['total_seconds']
    rate=total/charge
    cost=read(P/'checks/cost.json')
    put(D/'cost-update.json',dict(reference='measured pilot on batch-one actual exclusive leases incl loading and contention-release time',generated=total,leased_seconds=charge,worker_request_seconds=seconds,generated_tokens_per_leased_second=rate,
        program_sampling_2304_actual_gpu_hours=charge/3600,remaining_16128_draws_at_pilot_mean_B1_hours=charge*7/3600,
        whole_success_path_B1_gpu_hours_projection=[charge/3600*8+sum(s['card_hours'][i] for k,s in cost['one_card_single']['stages'].items() if k not in ('pilot_K8','full_K8_excluding_pilot')) for i in (0,1)],
        uncertainty='K8 remaining projected from realized 72-source mean, assumes similar remaining lengths and efficiency. If stop, actual remaining authorized GPU time is zero. No batch speedup claimed until witness.'))
    print(json.dumps(dict(total=len(sel),positive=pos,negative=neg,upper=u,blind_prepared=len(sel)>=32)))
if __name__=='__main__':main()
