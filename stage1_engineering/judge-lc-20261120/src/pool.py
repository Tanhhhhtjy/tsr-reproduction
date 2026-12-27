"""Freeze new rows only after the old-cache feasibility check."""
from collections import Counter
from datetime import datetime
from hashlib import sha256
import json
import os
from pathlib import Path
import random
from statistics import mean
import sys
import tempfile

W=Path(__file__).resolve().parents[1]
OLD=W.parent/'judge-stage1-20261119'
RUN=OLD/'rebuild/run'
PREREG=W.parents[1]/'writing/superaris/judge-stage1-20261119/judge-lc-prereg-v2.md'
sys.path.insert(0,str(OLD))
import replay
import j1
SEED=20261120
STAGE1_PIN='0a1b674a57840314469cccdeaf2afd4bb6b371fde1790b333e4fd15bd0033f81'
D2='5f2e8e49de5e2d436f23fead1bdadbf5571475994deef0088467e7a821b24848'
read=lambda p:json.loads(p.read_bytes())
now=lambda:datetime.now().astimezone().isoformat()
sha=replay.sha


def put(path, data):
    path=Path(path)
    if not path.resolve().is_relative_to(W):raise ValueError('output outside new project')
    path.parent.mkdir(parents=True,exist_ok=True)
    b=(json.dumps(data,sort_keys=True,ensure_ascii=False,allow_nan=False)+'\n').encode()
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as fp:
        tmp=Path(fp.name)
        try:
            fp.write(b);fp.flush();os.fsync(fp.fileno())
            try:os.link(tmp,path)
            except FileExistsError:
                if path.read_bytes()!=b:raise ValueError('immutable file differs '+str(path))
        finally:tmp.unlink(missing_ok=True)


def lc(row):
    cs=row['candidates']
    assert cs[0]['id']==row['default']
    return [c for c in cs if len(c['text'])<=len(cs[0]['text'])]


def near(cs):
    # LC is ordered by native source and original slot. max() keeps the first exact tie.
    return max(cs[1:],key=lambda c:len(c['text'])) if len(cs)>1 else cs[0]


def old_holdout():
    old,pin=replay.load_frozen()
    if pin!=STAGE1_PIN or old['d2_sha256']!=D2 or old['n_retained']!=3903:
        raise ValueError('stage1 pin or lineage mismatch')
    return old


def sampling_frame(old):
    olddev=set(old['excluded_with_text']);oldtest=set(old['holdout'])
    prompts=replay.qa_rows()
    development=olddev|oldtest
    blocked_text={prompts[i] for i in development}
    blocked=[i for i,p in enumerate(prompts) if p in blocked_text]
    if len(olddev)!=574 or len(oldtest)!=300 or olddev&oldtest:raise ValueError('old membership changed')
    raw,hashes=replay.load_pools(RUN/'data/iter1',False)
    if hashes!=old['cache_hashes']:raise ValueError('raw judgement cache changed')
    rows={};h=sha256()
    for i,p in enumerate(prompts):
        row=replay.legal_row(i,p,*(pool[i] for pool in raw))
        if row:
            rows[i]=row
            h.update((json.dumps(replay.canonical_row(row),ensure_ascii=False)+'\n').encode())
    if len(rows)!=3903 or h.hexdigest()!=D2:raise ValueError('fixed retained/rejected D2 differs')
    frame=[i for i,r in rows.items() if i not in blocked and len(r['candidates'])>=2]
    return rows,frame,blocked


def step0():
    old=old_holdout();counts=Counter();agreements=[];matches=[];z=[];lock=[]
    for r in old['rows']:
        cs=lc(r);scores=read(OLD/'formal/j1'/f"{r['row']}.json")
        assert scores['pin']==STAGE1_PIN and scores['row']==r['row']
        assert [e['id'] for e in scores['entries']]==[c['id'] for c in r['candidates']]
        byid={e['id']:e for e in scores['entries']}
        selected=j1.select([byid[c['id']] for c in cs])['id']
        agrees=selected==near(cs)['id'];counts[len(cs)]+=1;agreements.append(agrees)
        if len(cs)>1:matches.append(agrees)
        for c in cs:z.append(byid[c['id']]['Z']);lock.append(byid[c['id']]['prob'][4]>.99)
    rows,frame,blocked=sampling_frame(old)
    nondeg=sum(len(lc(rows[i]))>=2 for i in frame)
    hist={i:counts[i] for i in range(1,15)}
    d=dict(seed=SEED,stage1_pin=STAGE1_PIN,d2=D2,prereg=sha(PREREG),old_rows=len(agreements),histogram=hist,
           mean_pool=sum(z*n for z,n in hist.items())/len(agreements),singleton=hist[1],
           agreement=sum(agreements),agreement_rate=mean(agreements),nondegenerate=len(matches),
           nondeg_agreement=sum(matches),nondeg_agreement_rate=mean(matches),mean_Z=mean(z),locked5=mean(lock),
           remaining_original_frame=len(frame),remaining_nondegenerate=nondeg,excluded_rows=blocked,
           extra_text_siblings=sorted(set(blocked)-set(old['excluded_with_text'])-set(old['holdout'])),
           GO=nondeg>=300)
    put(W/'step0.json',d)
    lines=['# 第 0 步零成本退化检查','',f"**{'GO' if d['GO'] else 'STOP'}。** 排除开发行及同文本行后，原合法池至少两条的抽样框有 {len(frame):,} 行，其中限长后至少两条的有 {nondeg:,} 行。停止线为 300 行。",'',
        f"旧 300 题限长池均值 {d['mean_pool']:.3f}。仅余 Default 的题有 {hist[1]}/300（{hist[1]/300:.2%}）。按槽位先排除 Default 后，J1-LC 与 Near 在全体一致 {sum(agreements)}/300（{mean(agreements):.2%}），在非退化子集一致 {sum(matches)}/{len(matches)}（{mean(matches):.2%}）。",
        '', '|限长合法池槽位数|'+'|'.join(map(str,hist))+'|','|---|'+'|'.join(['---:']*len(hist))+'|','|题数|'+'|'.join(map(str,hist.values()))+'|','',
        f"原开发关联行 574 行，第一阶段揭盲题 300 行，新增同文本关联行 {d['extra_text_siblings']}，共排除 {len(blocked)} 行。其余结构量只读取原始评语、候选与 qa2，用完整 D2 SHA-256 校验 3,903 个固定 retained/rejected 配对。旧题指标只使用第一阶段缓存。外部请求数与 GPU 前向次数均为 0。"]
    (W/'STEP0.md').write_text('\n'.join(lines)+'\n')
    print({k:d[k] for k in ('histogram','mean_pool','singleton','agreement','nondeg_agreement','nondegenerate','remaining_original_frame','remaining_nondegenerate','extra_text_siblings','GO')},flush=True)


def freeze():
    check=read(W/'step0.json')
    if not check['GO'] or check['prereg']!=sha(PREREG):raise SystemExit('STOP: feasibility or prereg mismatch')
    old=old_holdout();rows,frame,blocked=sampling_frame(old)
    if blocked!=check['excluded_rows'] or len(frame)!=check['remaining_original_frame']:raise ValueError('draw frame changed')
    ids=sorted(random.Random(SEED).sample(frame,300));items=[]
    for i in ids:
        r=rows[i];cs=lc(r)
        items.append(dict(**{k:r[k] for k in ('row','prompt','rejected','default')},candidates=cs,near=near(cs)['id'],
                          n_original=len(r['candidates'])))
    obj=dict(seed=SEED,run_id=old['rebuild']['run_id'],stage1_pin=STAGE1_PIN,d2_sha256=D2,qa2_sha256=old['qa_sha256'],
        raw_pool_sha256=old['cache_hashes'],m1_manifest=old['rebuild']['m1_manifest'],prereg_sha256=sha(PREREG),
        step0_sha256=sha(W/'step0.json'),retained=3903,frame=frame,excluded=blocked,holdout=ids,
        nondegenerate=sum(len(r['candidates'])>1 for r in items),rows=items)
    put(W/'holdout.json',obj);put(W/'holdout-pin.json',sha(W/'holdout.json'))
    print(now(),sha(W/'holdout.json'),len(frame),obj['nondegenerate'],sum(len(r['candidates']) for r in items),flush=True)


def frozen():
    p=W/'holdout.json';pin=read(W/'holdout-pin.json');h=read(p)
    if sha(p)!=pin or h['d2_sha256']!=D2 or h['stage1_pin']!=STAGE1_PIN or h['prereg_sha256']!=sha(PREREG):raise ValueError('pin mismatch')
    assert h['holdout']==sorted(random.Random(SEED).sample(h['frame'],300))==[r['row'] for r in h['rows']]
    return h,pin

if __name__=='__main__':
    {'step0':step0,'freeze':freeze}[sys.argv[1]]()
