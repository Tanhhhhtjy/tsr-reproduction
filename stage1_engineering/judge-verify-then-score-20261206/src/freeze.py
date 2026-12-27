"""Freeze one prompt and prove original-to-new physical inputs before inference."""
from pathlib import Path
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
import numpy as np
from transformers import AutoTokenizer
sys.path.insert(0,str(VIS/'src'))
import interface
assert not (P/'freeze.json').exists()
tok=AutoTokenizer.from_pretrained(BASE,local_files_only=True,trust_remote_code=False)
nativetail='<|im_end|>\n<|im_start|>assistant\n'
encode=lambda s:tok.encode(s,add_special_tokens=False)
suffixold=encode(ORIGINAL+nativetail)
suffixnew=encode(REVISED+nativetail)
asc=read(RUN/'checks/package-held.json')
oldpkg=RUN/'packages/held'
pins={}
def bind(path):
    sig=sha(path);pins[str(path.relative_to(ROOT))]=sig;return sig
for name,h in asc['files'].items():assert bind(oldpkg/name)==h
bindings=[OLD/'protocol-draft.json',RUN/'checks/package-held.json',OLD/'private/held-truth.json',OLD/'private/held-pairs.json',RUN/'checks/raw-held-values.json',RUN/'checks/raw-held-seal.json',VIS/'src/interface.py',SELF/'src/design.py',RUN.parent/'src/generate.py',ROOT/'analysis/judge-verify-then-score-20261206/PROBE.md']
for path in bindings:bind(path)
assert bind(OLD/'protocol-draft.json')=='e60adf139debddb35ff93416b37421ee0320fe5654a419d30b4b7e10f5612eb2'
assert sha(RUN/'checks/raw-held-values.json')==read(RUN/'checks/raw-held-seal.json')['values']
model=read(ENG/'judge-oracle-reference-20261204/checks/assets.json')['base_files']
assert digest(model)==read(OLD/'protocol-draft.json')['model']['base_manifest_sha256']
for path,v in model.items():assert (ROOT/path).stat().st_size==v['bytes'] and bind(ROOT/path)==v['sha256']
bank={r['key']:r for r in read(oldpkg/'index.json')}
disk_ids=np.memmap(oldpkg/'ids.bin','<i4','r');disk_mask=np.memmap(oldpkg/'mask.bin','u1','r')
pairs=read(OLD/'private/held-pairs.json')
sources={s['source']:s for s in read(OLD/'private/held-truth.json')}
rows=[];catalog=[];judgments=[]
def install(key,group,q,slot,arch,anchor=None):
    orig,mask,pos=interface.layout(tok,q,'D',slot)
    assert orig[-len(suffixold):]==suffixold and mask[-len(suffixold):]==[1]*len(suffixold)
    if anchor:
        hv=lambda v:hashlib.sha256(np.array(v,dtype='<i4').tobytes()).hexdigest()
        assert [hv(v) for v in (orig,mask,pos)]==[anchor[k] for k in ('input_sha256','mask_sha256','position_sha256')]
        for k,t in [('question',q['question']),('target',q['candidates'][slot])]:assert hashlib.sha256(t.encode()).hexdigest()==anchor[k+'_sha256']
    else:
        a=arch['offset'];b=a+arch['length']
        assert disk_ids[a:b].tolist()==orig and disk_mask[a:b].tolist()==mask and layout_hash(orig,mask)==arch['layout']
    x=orig[:-len(suffixold)]+suffixnew
    m=mask[:-len(suffixold)]+[1]*len(suffixnew)
    assert len(x)+CAP<=4096 and len(x)==len(m)
    assert sum(z==0 for z in m)==(160 if anchor else 1184)
    # Independently check whole visible native transcript with only the final sentence replaced.
    dec=lambda a:tok.decode(a,skip_special_tokens=False,clean_up_tokenization_spaces=False)
    oldvisible=dec([v for v,t in zip(orig,mask) if t]);newvisible=dec([v for v,t in zip(x,m) if t])
    assert oldvisible.endswith(ORIGINAL+nativetail) and newvisible==oldvisible[:-len(ORIGINAL+nativetail)]+REVISED+nativetail
    rows.append((key,group,x,m))
    catalog.append(dict(key=key,group=group,old_layout=layout_hash(orig,mask),new_layout=layout_hash(x,m),shared_leading_positions=len(orig)-len(suffixold),old_tokens=len(orig),new_tokens=len(x),hidden_tokens=m.count(0),candidate_sha256=hashlib.sha256(q['candidates'][slot].encode()).hexdigest(),question_sha256=hashlib.sha256(q['question'].encode()).hexdigest()))
for p in pairs:
    s=sources[p['source']];v=s['rows'][p['variant']]
    assert v['slot']==p['winner_slot'] and v['id']==p['id']
    q=dict(question=v['question'],candidates=v['slots'],peer_before_target=False,domain='open')
    for i,key in enumerate(p['keys']):install(key,'closed',q,i,bank[key])
    judgments.append(dict(**p,group='closed'))
assert len(rows)==len(bank)==768
# Filter by explicit historical anchor IDs; the rest of the public panel is never an input.
ids={f'anchor-{i}' for i in range(1,5)}
controlfile=ENG/'judge-continuous-20261123/cot/sample.json'
originals=read(controlfile)['controls'];bind(controlfile)
for j,r in enumerate(originals,1):
    key=f'anchor-{j}'
    input_paths=[SELF/f'amended/inputs/{key}/{slot}.json' for slot in (0,1)]
    for path in input_paths:bind(path)
    qa,qb=map(read,input_paths)
    assert qa['question']==qb['question']==r['question'] and qa['target']==r['A'] and qb['target']==r['B']
    assert qa['domain']==qb['domain']=='closed'
    q=dict(question=qa['question'],candidates=[qa['target'],qb['target']],domain='closed',peer_before_target=False)
    klist=[]
    for slot in (0,1):
        rc=SELF/f'amended/raw/Qwen/unique/{key}/D{slot}/receipt.json';bind(rc)
        k=key+'_'+str(slot);install(k,'anchor',q,slot,None,read(rc));klist.append(k)
    judgments.append(dict(group='anchor',source=key,id=key,variant=0,keys=klist,winner_slot='AB'.index(r['correct']),family='mechanical',style='mechanical',label_type='numeric'))
assert len(rows)==776 and len(set(r[0] for r in rows))==776
root=P/'inputs';index=[];offset=0
with (root/'ids.bin').open('wb') as fi,(root/'mask.bin').open('wb') as fm:
    for k,g,x,m in sorted(rows,key=lambda v:v[0]):
        fi.write(np.array(x,dtype='<i4').tobytes());fm.write(bytes(m))
        index.append(dict(key=k,group=g,offset=offset,length=len(x),layout=layout_hash(x,m)));offset+=len(x)
write(root/'index.json',index);write(P/'layout-bindings.json',catalog);write(P/'truth.json',judgments)
pack={str(f.name):sha(f) for f in sorted(root.iterdir())}
proto=dict(id='verify-then-score-20261206',intent='exploratory only; labeled historical panel',model=dict(name='Qwen/Qwen2.5-14B-Instruct',revision='3957bf39753cf01f98f6560295c4811c2b5df001',adapter=None,manifest=digest(model),load='BF16 SDPA, local trusted transformers, no autocast, batch=1, no quantization'),system=interface.SYSTEM,rubric=interface.RUBRIC,old_instruction=ORIGINAL,instruction=REVISED,chat_tail=nativetail,serialization='physical D unchanged until terminal instruction: masked prior/peer, absolute RoPE incl. pads, same candidate and question; native assistant delimiter preserved. See per-direction hashes.',generation=dict(cap=CAP,temperature=0,mode='deterministic greedy incl first native EOS or stop at cap',seed=20261130,eos=sorted(EOS)),readout=dict(regex=r'(?:^|\n)Score: ([0-5])(?=$|\s|[.,;:!?)](?!\d))',method='first naturally emitted valid aligned digit 15..20. FP64 over six pre-digit logits gives u; full-vocab mass Z. Missing and exact tie are incorrect with fixed denominators. Preceding check and final-line/EOS compliance descriptive only.',format='located first valid Score divided by 768 closed directions; anchors separate'),test='exact two-sided McNemar + one-sided greater, baseline matched on original id/variant and slot, both view and source unit. Source is independent unit; two views share a source. No p-value gate.',report=['paired overall and by family, style, numeric/discrete; source both strict correct and per-view strict correct, gained/lost/both/neither','separate 4 mechanical pairs fully itemized','format and hard-cap rates with fixed 768/8 denominators; actual emitted lengths incl EOS min, linear q10/q25/q50/q75/q90/max and mean; full stop reasons','true/false utility distributions on valid records with missing counts, five unit-width intervals incl 5, greedily emitted digits, Z; describe permissiveness without asserting causation','secondary exact terminal line and EOS, number tokens preceding mark; never replaces official first-mark route'],route=dict(high='both>=96 AND valid/768>=.95',low='both<=50 OR valid/768<.80',middle='otherwise',incomplete='missing technical record or corrupt and unresolved: report INCOMPLETE, no partial interpretation'),resource='no hard cap; single direction per model forward. Up to 3 independent free A800 UUIDs with per-direction advisory locks and active foreign-PID release; actual lease sums, 0 training/API, no HH/TSR/public or self-pool evaluation.',budget_estimate={'directions':776,'maximum_new_tokens':148992,'theoretical_decode_gpu_hours_if_all_hit_cap_at_20_to_40_tps':[1.035,2.070],'plus':'prefill, model load, full logits and I/O'},raw='one native full-vocabulary tensor per generated step; actual token IDs, EOS/cap, layout, model, protocol, raw SHA per direction',inputs=pins,new_package=pack,layout_manifest=sha(P/'layout-bindings.json'),labels_sha256=sha(P/'truth.json'))
write(P/'protocol-draft.json',proto)
plan=f"""# 先核对再评分的冻结执行计划

原 Qwen2.5-14B-Instruct，版本 `{proto['model']['revision']}`，BF16、SDPA、单方向批量 1、无适配器，贪心 T=0。768 个闭式方向和 8 个机械方向各生成一次，192 个新 token 封顶，含自然 EOS。开工估计最多 148,992 个 token，若全触顶，按 20–40 token/s 约需 1.0–2.1 A800 卡时解码，另计预填充和全词表保存。实际卡时不设上限。

末条英文指令逐字固定为

> {REVISED}

System 与 rubric 全文、原 D 指令和原文件 SHA 在 [协议](protocol-draft.json)。输入包哈希为 `{digest(pack)}`，逐布局对照哈希为 `{proto['layout_manifest']}`。逐方向保留候选/题面、前段 token、原始与新物理布局的哈希。两处隐槽均沿用，各自 mask 值与位置保留。

用首个自然行首合法 Score 数字前的六档 logits 计算连续期望。缺失或同分均计错。闭式 384 个变体以严格排对计数，192 个源两变体均对才计一源。复用原 D 的同一 768 个方向，对视图与源分别报告改对、改错和精确 McNemar，按家族、文体、标签类型拆分。机械 4 题单列。报告两组格式有效率、触顶率、生成长度分位数、真假效用分布和缺失数。另报最后一行与 EOS 合规性，仅作描述。原始回执含全词表 logits、token、停止原因和输入绑定。

仅以闭式分母分流。双对至少 96 源且格式有效率至少 95% 为第一条。至多 50 源或有效率低于 80% 为第二条。其余为第三条。技术包缺失则不给科学落点。已揭盲开发题只作诊断。原判定、公开 287+4、112 池、HH 与 TSR 不进入本次测量。
"""
(P/'plan.md').write_text(plan)
seal(P/'freeze.json',dict(utc=utc(),protocol=sha(P/'protocol-draft.json'),plan=sha(P/'plan.md'),bytes_verified_base_files=len(model),counts={'closed':768,'anchor':8},source_count=len(sources)))
print(read(P/'freeze.json'))
