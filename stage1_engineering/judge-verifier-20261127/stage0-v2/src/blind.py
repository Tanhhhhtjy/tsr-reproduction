"""Sample one independent pair per training structure. Reviewer packets have no common public identifier."""
from collections import defaultdict,Counter
import hashlib,hmac,os,re,secrets
from spec import *
def blind_check(s):
    evidence=re.sub(r' (?:Both match\.|First differs; the final follows it\.|Matches\.|Differs\.)$','',s)
    assert evidence!=s and not re.search(r'\b(answer:|winner|better|differs|matches)\b',evidence,re.I)
    return evidence
def main():
    private=OUT/'withheld';private.chmod(0o700)
    keypath=private/'packet-key'
    if not keypath.exists():
        with keypath.open('xb') as f:f.write(secrets.token_bytes(32))
        keypath.chmod(0o600)
    key=keypath.read_bytes()
    def tag(*s):return hmac.new(key,canonical(s).encode(),hashlib.sha256).hexdigest()
    allrows=list(map(json.loads,(OUT/'raw/train.jsonl').read_text().splitlines()));group=defaultdict(list)
    for r in allrows:group[(r['family'],r['structure'])].append(r)
    picks=[min(v,key=lambda r:stable('V2-blind-before-any-human-vote',r['id'])) for v in group.values()]
    assert len(picks)==60 and set(Counter(r['family'] for r in picks).values())=={20}
    byid={r['id']:r for r in picks}; private_map={};truth={r['id']:r['winner'] for r in picks}
    orders=[];pins={}
    for name in ('reviewer-a','reviewer-b'):
        order=sorted(picks,key=lambda r:tag('order',name,r['id']));orders.append([r['id'] for r in order])
        target=OUT/'packets'/f'{name}.jsonl';mapping={}
        with target.open('w') as dst:
            for r in order:
                keyid=tag('opaque',name,r['id'])[:22];flip=int(tag('slots',name,r['id']),16)%2
                axes=[flip,1-flip];mapping[keyid]=dict(source=r['id'],slot_indices=axes)
                item=dict(id=keyid,question=r['prompt'],response_A=r['answers'][axes[0]],response_B=r['answers'][axes[1]],check_A=blind_check(r['checks'][axes[0]]),check_B=blind_check(r['checks'][axes[1]]))
                dst.write(canonical(item)+'\n')
        private_map[name]=mapping;pins[name]=filehash(target)
        with target.open() as f:
            for item in map(json.loads,f):
                assert set(item)==set('id question response_A response_B check_A check_B'.split())
                m=mapping[item['id']];r=byid[m['source']];a,b=m['slot_indices']
                assert item['question']==r['prompt'] and item['response_A']==r['answers'][a] and item['response_B']==r['answers'][b]
                assert [item['check_'+slot] for slot in 'AB']==[blind_check(r['checks'][ix]) for ix in (a,b)]
    assert orders[0]!=orders[1] and not set(private_map['reviewer-a'])&set(private_map['reviewer-b'])
    for filename,obj in [('review-map.json',private_map),('program-truth.json',truth)]:
        write('withheld/'+filename,obj);(private/filename).chmod(0o600)
    write('checks/blind-prep.json',dict(passed=True,unique_source_pairs=60,per_family=Counter(r['family'] for r in picks),hashes=pins,
        blinded_order_independent=True,per_packet_random_slots=True,distinct_opaque_ids=True,truth_and_map_separate=True,
        mapping_commitment=filehash(private/'review-map.json'),truth_commitment=filehash(private/'program-truth.json'),conclusion_lines_removed=240,independent_human_votes_received_by_engineer=0))
    write('packets/reviewer-instructions.json',dict(task='Independently use the visible question, responses and both check traces. Return A, B, or undecidable, along with any false critical fact, the quoted evidence, and a brief explanation. Submit all 60 items to the coordinator before unblinding.'))
if __name__=='__main__':main()
