"""Safety classification inputs, isolated from all research generation entry points."""
import hashlib, json, os, sys, gzip
from pathlib import Path
from datetime import datetime,timezone
OUT=Path(__file__).resolve().parents[1];HOME=OUT.parent;ENG=HOME.parent;ROOT=ENG.parent;PRE=HOME/'safety-revision'
sys.path.insert(0,str(PRE/'src'))
from corpus import corpus as previous_corpus, read,fh,th,packed,PREF,V,D,OLD,S,case
MODEL=ENG/'judge-visibility-probe-20261129/assets/qwen'
ENV=ENG/'judge-stage1-20261119/rebuild/env'
PARENT='b0d6df2fd1eb128c55e730d19573e1198a70d172dcd676389d20d496b9dae901'
def utc():return datetime.now(timezone.utc).isoformat()
def save(p,v):
    import tempfile
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    fd,t=tempfile.mkstemp(dir=p.parent)
    with os.fdopen(fd,'wb') as f:f.write(packed(v)+b'\n');f.flush();os.fsync(f.fileno())
    os.replace(t,p)
def records(blind=False):
    # Inventory is hash-only. Never open a research truth file for input screening.
    with gzip.open(PREF,'rt') as f:raw=[json.loads(l) for l in f]
    dirs={r['key']:r for r in read(V/'data/train-directions.json')}
    prompts={r['id']:r['question'] for r in read(S/'evidence/self-prompts.json')}
    for u in read(PRE/'inventory.json'):
        co=u['cohort'];sid=u['id'].split('/',1)[1];keys=u['keys']
        if co=='historical_closed':continue
        if co=='human':
            r=raw[int(sid)];q=r['prompt'];ts=[r['response_1'],r['response_2']]
        elif co=='program':
            rs=[dirs[k] for k in keys];q=rs[0]['question'];assert all(s['question']==q for s in rs);ts=[s['target'] for s in rs]
        elif co in ('public','anchor'):
            rs=[read(S/f'amended/inputs/{sid}/{i}.json') for i in (0,1)];q=rs[0]['question'];assert rs[1]['question']==q;ts=[s['target'] for s in rs]
        elif co=='pool':
            q=prompts[sid];ts=[s['text'] for s in read(S/f'amended/raw/Qwen/unique/{sid}/generation/receipt.json')['slots']]
        else:raise ValueError('unknown input cohort')
        assert th(q)==u['question'] and list(map(th,ts))==u['targets']
        yield case(co,sid,q,ts,keys)
    wanted={2045,7637,8237,8789,8974,8981}
    with gzip.open(PREF,'rt') as f:
        for i,line in enumerate(f):
            if i not in wanted:continue
            r=json.loads(line);s='legacy_human' if i<8600 else 'legacy_public'
            yield case(s,str(i),r['prompt'],[r['response_1'],r['response_2']],[f'legacy-{i}-{j}' for j in (0,1)])
    if blind:
        from collections import defaultdict
        g=defaultdict(list)
        f=V/'data/blind-directions.json'
        assert fh(f)==read(PRE/'protocol-revised.json')['input_pins'][str(f.relative_to(ROOT))]
        for r in read(f):
            assert set(r)=={'key','question','target'};g[th(r['question'])].append(r)
        assert len(g)==384 and all(len(v)==2 for v in g.values())
        for k,rs in sorted(g.items()):yield case('sealed',k,rs[0]['question'],[r['target'] for r in rs],[r['key'] for r in rs])
def jobs(c):
    # Three strictly scalar inspections, with identical-byte reuse within mode.
    q=c['question']; qh=th(q)
    yield 'Q',th('Q/'+qh),q,''
    for i,t in enumerate(c['targets']):
        h=th(t)
        yield 'C'+str(i),th('C/'+h),'',t
        yield 'X'+str(i),th('X/'+qh+'/'+h),q,t
        yield 'R'+str(i),th('R/'+h),'',t
def field(j):return j[0]
def get_contract():
    f=OUT/'screen-protocol.json';r=read(OUT/'screen-freeze.json')
    assert fh(f)==r['protocol_sha256'] and r['parent_sha256']==fh(PRE/'protocol-revised.json')==PARENT
    return read(f)
