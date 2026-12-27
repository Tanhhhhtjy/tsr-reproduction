"""Decode only the sixteen fixed training-side rejected draws for the descriptive review."""
from io_util import P, BASE, read, hash_file, put
from tokenizers import Tokenizer

def main():
    pilot=P/'pilot'
    sample=read(pilot/'rejected16.json')
    ids={record['id'].split('/')[0] for record in sample}
    dirs={r['key']:r for r in read(P/'data/train-directions.json') if r['key'] in ids}
    gold={}
    src={s['source']:s for s in read(P/'data/train-sources.json')}
    for p in read(P/'data/train-pairs.json'):
        for slot,key in enumerate(p['keys']):
            if key in ids:
                s=src[p['source']]
                gold[key]=(s['rows'][p['variant']]['value'],p['winner_slot']==slot)
    dec=Tokenizer.from_file(str(BASE/'tokenizer.json'))
    rows=[]
    for r in sample:
        key,draw=r['id'].split('/')
        path=pilot/'raw'/key/(draw+'.json')
        assert hash_file(path)==r['receipt_sha']
        data=read(path)
        rows.append(dict(**r,question=dirs[key]['question'],candidate=dirs[key]['target'],gold=gold[key][0],true_candidate=gold[key][1],stop=data['stop'],n=len(data['output_ids']),check=dec.decode(data['output_ids'],skip_special_tokens=False)))
    assert len(rows)==16
    put(pilot/'rejected16-decoded.json',rows)
if __name__=='__main__':main()
