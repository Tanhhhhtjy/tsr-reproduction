import gzip,json,random
from spec import OUT,write,digest,canonical
def main():
    with (OUT/'raw/train.jsonl').open() as f:rows=[(r['row'],r['id']) for r in map(json.loads,f)]
    assert len(rows)==6000 and len(set(rows))==6000
    random.Random(20261123).shuffle(rows);ids={k:[] for _,k in rows[:8]}
    with gzip.open(OUT/'raw/train-mirrors.jsonl.gz','rt') as f:
        for r in map(json.loads,f):
            key=r.pop('id')
            if key in ids:ids[key].append(r)
    assert all([v['flip'] for v in g]==[False,True] for g in ids.values())
    replay=json.loads((OUT/'inputs/replay.json').read_text())['block_positions']
    write('inputs/schedule.json',dict(seed=20261123,ordering='Python Random.shuffle over ascending original train row; both AB then BA',blocks=[
        dict(rows=[r[0] for r in rows[4*i:4*i+4]],pair_ids=[r[1] for r in rows[4*i:4*i+4]],replay_position=p) for i,p in enumerate(replay)]))
    write('inputs/pairs.json',[dict(row=i,pair=k,views=ids[k]) for i,k in rows[:8]])
if __name__=='__main__':main()
