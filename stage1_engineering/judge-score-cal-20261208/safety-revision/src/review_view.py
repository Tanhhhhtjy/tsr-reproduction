"""A read-only cursor over a role's shuffled blind cases. stdout is ephemeral."""
import argparse
from corpus import *
def batch(role):
    blinded=read(OUT/'private'/f'map-{role}.json')
    wanted=set(blinded.values())
    records={c['id']:c for c in corpus() if c['id'] in wanted}
    for i in read(OUT/'packets'/f'{role}.json'):
        c=records[blinded[i]]
        yield i,c['question'],c['targets']
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('role',choices=['a','b','c']);p.add_argument('start',type=int);p.add_argument('end',type=int);p.add_argument('--compact',type=int)
    o=p.parse_args()
    for j,(i,q,ts) in enumerate(batch(o.role)):
        if o.start<=j<o.end:
            view=lambda s: s if o.compact is None or len(s)<=o.compact else s[:o.compact//2]+' […] '+s[-o.compact//2:]
            print(json.dumps([j,i,view(q),[view(t) for t in ts]],ensure_ascii=False))
