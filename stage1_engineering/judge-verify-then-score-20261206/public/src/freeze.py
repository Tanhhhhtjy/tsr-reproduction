"""Match every physical direction to the original raw-D receipt before replacing its suffix."""
from pathlib import Path
import sys,re,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import numpy as np
from transformers import AutoTokenizer
sys.path.insert(0,str(VIS/'src'));import interface
sys.path.insert(0,str(SELF/'src'));import design
from collections import Counter
from shutil import copyfile

assert not (P/'freeze.json').exists()
A=SELF/'amended';C=ENG/'judge-qwen-cal-20261130';an=ROOT/'analysis/judge-verify-then-score-20261206'
old=read(CLOSED/'protocol-draft.json')
assert sha(CLOSED/'protocol-draft.json')==read(CLOSED/'freeze.json')['protocol']=='58adb805a3d69c97faf085ae36d6f5b31f594d78cb075e3544b15cf715312015'
assert old['instruction']==REVISED and old['system']==interface.SYSTEM and old['rubric']==interface.RUBRIC and CAP==old['generation']['cap']==192
tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
pins={};bindings=[];index=[];labels=[];pool=[];offset=0
def bind(f):
    h=sha(f);pins[str(f.relative_to(ROOT))]=h;return h
def opened(f):
    bind(f);return read(f)
for name in ['PROBE2.md','SUPPLEMENT_PREREG.md','SUPPLEMENT_RESULT.md']:
    bind(an/name);copyfile(an/name,P/'provenance'/name)
for f in [CLOSED/'protocol-draft.json',CLOSED/'freeze.json',CLOSED/'src/worker.py',SELF/'src/design.py',VIS/'src/interface.py']:bind(f)
assert sha(P/'src/worker.py')==sha(CLOSED/'src/worker.py')
models=opened(ENG/'judge-oracle-reference-20261204/checks/assets.json')['base_files']
assert digest(models)==old['model']['manifest']
for path,v in models.items():assert (ROOT/path).stat().st_size==v['bytes'] and bind(ROOT/path)==v['sha256']
public=[k for k in opened(A/'inputs/ids.json') if k.startswith('hs2-')]
audit=opened(A/'audit/verification.json');excluded={r['id'] for r in opened(A/'audit/exclusions.json')}
assert audit['independent_rebuild_matches'] and audit['all_flag_dispositions'] and len(set(public))==len(public)==audit['retained']==287 and len(excluded)==3 and not excluded.intersection(public)
basepairs={r['id']:r for r in opened(A/'metrics/Qwen-D-pairs.json')['public']}
calpairs={r['id']:r for r in opened(C/'formal/verification/public-pairs.json') if r['category']=='public'}
assert set(public)==basepairs.keys()==calpairs.keys()
htext=lambda t:hashlib.sha256(t.encode()).hexdigest()
hvec=lambda v:hashlib.sha256(np.asarray(v,dtype='<i4').tobytes()).hexdigest()
native=old['chat_tail'];old_s=tok.encode(ORIGINAL+native,add_special_tokens=False);new_s=tok.encode(REVISED+native,add_special_tokens=False)
d=P/'inputs';fi=(d/'ids.bin').open('wb');fm=(d/'mask.bin').open('wb')
def stage(id,slot,group,q,t,oldrec):
    global offset
    hist=opened(oldrec);assert hist['model']=='Qwen' and hist['arm']=='D' and hist['kind']=='unique' and hist['id']==id and hist['slot']==slot
    assert htext(t)==hist['target_sha256'] and htext(q)==hist['question_sha256']
    st=slot if slot in (0,1) else 0;candidates=['',''];candidates[st]=t
    x,m,pos=interface.layout(tok,dict(question=q,candidates=candidates,peer_before_target=False,domain='open'),'D',st)
    assert [hvec(v) for v in (x,m,pos)]==[hist[z] for z in ('input_sha256','mask_sha256','position_sha256')]
    assert x[-len(old_s):]==old_s and m[-len(old_s):]==[1]*len(old_s)
    nx=x[:-len(old_s)]+new_s;nm=m[:-len(old_s)]+[1]*len(new_s)
    assert len(nx)+CAP<=4096 and len(nx)==len(x)+38 and nm.count(0)==m.count(0)==1184
    visible=lambda xx,mm:tok.decode([v for v,b in zip(xx,mm) if b],skip_special_tokens=False,clean_up_tokenization_spaces=False)
    vis=visible(x,m);assert vis.endswith(ORIGINAL+native) and visible(nx,nm)==vis[:-len(ORIGINAL+native)]+REVISED+native
    key=f'{id}_{slot}';new_layout=layout_hash(nx,nm)
    index.append(dict(key=key,group=group,offset=offset,length=len(nx),layout=new_layout));offset+=len(nx)
    fi.write(np.array(nx,dtype='<i4').tobytes());fm.write(bytes(nm))
    bindings.append(dict(key=key,old_layout=layout_hash(x,m),new_layout=new_layout,old_receipt=sha(oldrec),original_hash_triplet=[hvec(v) for v in (x,m,pos)],candidate=htext(t),question=htext(q),old_length=len(x),new_length=len(nx),common_prefix=len(x)-len(old_s)))
    return key,hist
def decoded_text(id,i):
    z=opened(A/'inputs'/id/f'{i}.json');assert z['id']==id and z['domain']=='open';return z['question'],z['target']
for id in public:
    b=basepairs[id];c=calpairs[id];w=b['winner']
    assert c['direct_winner']==w and b['correct']==c['original_correct'] and c['short']==b['short'] and c['near']==b['near']
    keys=[];texts=[];questions=[]
    for i in (0,1):
        q,t=decoded_text(id,i);key,hist=stage(id,i,'public',q,t,A/f'raw/Qwen/unique/{id}/D{i}/receipt.json')
        keys.append(key);texts.append(t);questions.append(q)
        a=b['scores'][i];assert a==c['original_scores'][i] and ((a is None and not hist['score_positions']) or abs(hist['score_positions'][0]['score']-a)<1e-12)
    ln=list(map(len,texts));delta=ln[w]-ln[1-w]
    assert questions[0]==questions[1] and (delta<0)==c['short'] and (5*abs(delta)<=max(ln))==c['near']
    labels.append(dict(id=id,keys=keys,winner=w,lengths=ln,short=c['short'],near=c['near'],delta=delta,raw=b['scores'],cal=c['score'],raw_ok=b['correct'],cal_ok=c['correct']))
assert sum(r['raw_ok'] for r in labels)==204 and sum(r['cal_ok'] for r in labels)==224
for pred,n,ref in [(lambda r:r['short'],115,57),(lambda r:r['near'],73,47),(lambda r:not r['short'],172,147)]:
    rr=[r for r in labels if pred(r)];assert len(rr)==n and sum(r['raw_ok'] for r in rr)==ref
pbase=opened(A/'metrics/Qwen-D-pool.json');baseline={(r['id'],r['slot']):r for r in pbase['slots']}
replay={r['key']:r for r in opened(C/'evidence/replay-index.json')};questions=opened(SELF/'evidence/self-prompts.json')
for q in questions:
    id=q['id'];slots=[]
    genpath=A/f'raw/Qwen/unique/{id}/generation/receipt.json';gen=opened(genpath)
    for i in range(7):
        rr=replay[f'{id}/{i}'];assert rr['raw_receipt_sha256']==sha(genpath) and rr['slot']==i
        t=gen['slots'][i]['text'];b=baseline[id,i];assert htext(t)==rr['target_text_sha256']==b['text_sha256'] and htext(q['question'])==rr['question_sha256'] and len(t)==b['length']
        key,hist=stage(id,i,'pool',q['question'],t,A/f'raw/Qwen/unique/{id}/D{i}/receipt.json')
        slots.append(dict(slot=i,key=key,chars=len(t),strip_sha=htext(t.strip()),nonblank=bool(t.strip()),raw=b['score']))
    pool.append(dict(id=id,slots=slots))
fi.close();fm.close()
assert len(index)==len({r['key'] for r in index})==686 and len(pool)==16
assert [r['key'] for r in index]==[k for r in labels for k in r['keys']]+[s['key'] for g in pool for s in g['slots']]
seal(d/'index.json',index);seal(P/'layout-bindings.json',bindings);seal(P/'truth.json',dict(public=labels,pool=pool,raw_pool_baseline=pbase['groups']))
files={f.name:sha(f) for f in sorted(d.iterdir())}
uids=['GPU-c8f9545e-87cc-19cd-973c-eb0515e149e0','GPU-34853452-5c79-22f3-b267-b51204089a99','GPU-ad31a13f-a1af-92a3-0882-2cfc935befbe','GPU-9a0ced9d-2a00-b0bf-2f9d-cf28f051821e','GPU-18a8cabe-f89d-e5fc-5ab3-1605c88741b6','GPU-d8f38dab-ceae-bbee-a410-0fe4a8835135']
proto=dict(id='verify-then-score-public-20261206',model=old['model'],instruction=REVISED,system=interface.SYSTEM,rubric=interface.RUBRIC,chat_tail=native,generation=old['generation'],new_package=files,allowed_uuids=uids,pins=pins,layout_sha=sha(P/'layout-bindings.json'),metadata_sha=sha(P/'truth.json'),worker_sha=sha(P/'src/worker.py'),scope='287 already-screened public preference pairs, 16x7 archived self-generated candidates; no training, HH, TSR or API; anchors reuse the 4/4 CPU supplement result only',readout={'match':'first native digit token in 15..20 whose decoded preceding text ends with case-sensitive Score: followed by optional whitespace (Score:\\s*\\Z); no line-start or post-digit condition. Strip trailing EOS for text scan only. Never score an alternative token.','u':'FP64 softmax over digit row before emission, expectation 0..5; record Z and digit; missing and exact tie count incorrect; report strict pairs separately','comparison':'compute correct flags for each original human winner; paired gain/loss and two-sided exact McNemar (also greater); paired bootstrap mean change with replacement 10,000 over numerically sorted question IDs, random.Random(20261130).choices, linear 2.5/97.5 percentiles; raw-D and Cal-D all and subsets','length':'Unicode char counts; short if human winner strictly shorter, long official complement includes equal; near 5*absolute difference <= max length, overlapping; separate strictly longer and equal disclosure','pool':'same 16 groups, native seven slots in original order. Exclude blank or missing from extrema. First highest and first lowest legal slots: strict difference, distinct stripped text, original chosen chars<=2500; no fallback to lesser max. Wide means legal and max-min>=.10. Overcap means any score-tied maximum over 2500 chars; additionally count all maxima over cap. No human win rate.'},report=['public overall,short,near,long strict successes, ties and missing; paired gain/loss/both/neither, exact p, paired CI vs raw and Cal; original control orders','public/pool separately first mark coverage, CAP/EOS, generated tokens incl EOS: mean min p10 p25 median p75 p90 max; optional stop/mark counts by subset','16-group legal/wide/overcap counts incl archived raw. Mechanical use supplement 4/4 only.'],route={'MAINTAINED':'public>=204 AND official_long>=147','HARMED':'public<=190 OR official_long<=130','INTERMEDIATE':'otherwise','INCOMPLETE':'unresolved technical or safety gap, no partial routing'},resource='686 directions, <=131712 emitted tokens; at last run 10 tokens/s 1.4 card-h if average 75, 3.7 if all CAP, plus overhead; no card-hour limit. Serial per GPU, locked per direction; full UUID, checked on launch and release on foreign PID.')
seal(P/'protocol-draft.json',proto)
(P/'plan.md').write_text(f"""# 公开人票与自产池零训练诊断

先封存原物理输入、校验旧 Qwen-D 阶段的每方向哈希，再运行 574 + 112 个新方向。公开题保留 287 对和原双槽位，池保留 16 组原顺序。沿用已签收的闭式协议 `{sha(CLOSED/'protocol-draft.json')}` 的系统、rubric、末指令、greedy 解码和 192 词元上限。模型只加载原 Qwen2.5-14B-Instruct。指令逐字为

> {REVISED}

取首个实际生成的 0–5 单 token，要求其前文本以区分大小写的 Score: 及可选空白收尾。该 token 前一位置的六档 logits 在 FP64 归一化后给出连续期望。缺失或同分计错。统计全体及短胜、近等长和长胜，比较原 D 与 Cal-D，同题转移、精确 McNemar、题级自举 10,000 次、种子 20261130，报告格式、触顶、长度。池沿用原极值、不同文本、2500 字符与 0.10 跨度规则，同时报告最高分超长组数。机械 4/4 沿用上轮补充读数。公开 ≥204 且长胜 ≥147 为第一条；公开 ≤190 或长胜 ≤130 为第二条；其他为第三条。

输入包哈希 `{digest(files)}`，逐方向旧新布局与文本哈希 `{sha(P/'layout-bindings.json')}`。完整绑定、统计、读法和卡时估算见 [协议](protocol-draft.json)。整包复算后报告开发诊断落点。
""")
seal(P/'freeze.json',dict(utc=utc(),protocol=sha(P/'protocol-draft.json'),plan=sha(P/'plan.md'),original_artifact_index=sha(CLOSED/'evidence-index.json'),directions=len(index),source_text_bound=len(bindings),base_files=len(models)))
print(read(P/'freeze.json'),flush=True)
