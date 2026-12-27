"""Verify masked reviewers share identical original texts, trace hashes and prespecified sample."""
import hashlib,json
from collections import Counter,defaultdict
from io_util import P,read,put,hash_file
def main():
    d=P/'pilot';b=d/'blind'; sel=read(d/'selection.json')['selected']; groups=defaultdict(list)
    def rank(k):return hashlib.sha256(('VerifyCal/blind32/20261207/'+k).encode()).digest()
    for k,r in sel.items():groups[(r['style'],r['positive'])].append(k)
    want={k for cell in groups for k in sorted(groups[cell],key=rank)[:4]}
    want.update(sorted(set(sel)-want,key=rank)[:32-len(want)])
    mapping=read(b/'private/mappings.json');sides={};orders=[]
    for side in 'ab':
        rows=[json.loads(x) for x in (b/side/'packet.jsonl').read_text().splitlines()]
        payload={}
        for r in rows:
            mp=mapping[side+':'+r['blind_id']]; k=mp['key']
            assert mp['receipt_sha']==sel[k]['prefix_ref']
            payload[k]=[r[x] for x in ('question','candidate','check')]
        assert set(payload)==want
        sides[side]=payload;orders.append(list(payload))
    assert sides['a']==sides['b'] and orders[0]!=orders[1]
    cells=Counter((sel[k]['style'],sel[k]['positive']) for k in want)
    put(b/'balance-verification.json',dict(identical_masked_text_by_hidden_key=True,independent_orders=True,selected_by_fixed_hash=True,n=len(want),training_only=True,allocation={s:{'true':cells[s,True],'false':cells[s,False]} for s in sorted(set(c[0] for c in groups))},packets=read(b/'seal.json')))
if __name__=='__main__':main()
