"""Render measurements from independently reconstructed tensor summaries."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
from publish_tables import render
def tables():
    primary=read(F/'results.json')['models']
    extra=read(F/'supplement/results.json')['model'];kv=read(F/'cache-path/results.json')['models']
    state=read(F/'status.json');sections=[render()]
    sec=['## 数值参考、标签与原锚','',
         '| 原锚，只变可见参考或 Match | 原 Qwen 真答 / 错答 | Cal 真答 / 错答 |','|---|---:|---:|']
    for label,pat in [('D，空参考','anchor_U_D{t}'),('D，参考 4','anchor_prior_{t}_4'),('D，参考 6','anchor_prior_{t}_6'),('S，Expected 4，Match 固定 YES','anchor_factor_{t}_4_YES'),('S，Expected 4，Match 固定 NO','anchor_factor_{t}_4_NO'),('S，自然生成所有字段','anchor_U_S{t}')]:
        row=[label]
        for model in ('base','Cal'):
            a=primary[model]['anchor'];vals=[a[pat.format(t=t)]['score'] for t in (4,6)]
            row.append(' / '.join(f"{v['u']:.4f}" if v else '缺读' for v in vals))
        sec.append('| '+' | '.join(row)+' |')
    sec+=['','Match 交叉表包含与数值矛盾的格子。自然 S 的两份完整生成、全部交叉格与各档概率可在[主实验原始回执](raw/)和[CPU 重建值](checks/)核对。']
    sections.append('\n'.join(sec))
    sec=['## 已写分数对随后文字的影响','',
         '| Cal，固定题面及同一候选，自由续写最多 16 tokens | 前缀 0 | 前缀 5 |','|---|---:|---:|']
    a=extra['Cal']['G2_by_prefix']
    for label in ('positive','negative','unclassified'):
        sec.append('| '+{'positive':'首个可辨认的正向词','negative':'首个可辨认的负向词','unclassified':'未产生入表的极性词'}[label]+' | '+' | '.join(str(a[n]['lexical_polarity'].get(label,0))+'/16' for n in ('0','5'))+' |')
    sec+=['| 自然结束（其余触限） | '+' | '.join(str(a[n]['eos'])+'/16' for n in ('0','5'))+' |',
          '','| 10−6，强制前分后自由续写 | 强制 0 | 强制 5 |','|---|---|---|']
    for a in extra['Cal']['G2_rows']:
        if a['id']!='G2_anchor3':continue
        make=lambda v:(('“'+v['text'].replace('\n',' ↵ ').replace('|','／')+'”') if v['text'] else '空正文')+('（EOS）' if v['eos'] else '（触限）')
        sec.append('| '+('候选 4' if a['true_target'] else '候选 6')+' | '+make(a['at_0'])+' | '+make(a['at_5'])+' |')
    sec+=['','分类只匹配预先声明的首个显式英文极性词。固定形容词词干的主实验覆盖 16 个新源；这组自由续写覆盖 8 道已有题各两侧。[补充包、原文与核验](supplement/results.json)']
    sections.append('\n'.join(sec))
    sec=['## 原余数与最大公因数题上的独立验算','',
         '每族 8 源、每源两问。下表各格均要求同一源两问均成功。原 Q 一行回答；另外的 Q 允许写至多三行计算再输出参考值。两者同时改变指令和生成上限，单独作用无法从这组测量中拆开。','',
         '| 权重 / 族 | 原 Q 对 | 短验算 Q 对 | 两问参考可解析 | 原 D 排对 | 自产参考后排对 | 程序真值参考后排对 | 自产参考与排序均对 |',
         '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for mod in ('base','Cal'):
        for fam in ('remainder','gcd'):
            c=extra[mod]['G3_summary'][fam]['both_variants_per_source']
            sec.append('| '+' | '.join([('原 Qwen' if mod=='base' else 'Cal')+' / '+('余数' if fam=='remainder' else '最大公因数')]+[str(c[k])+'/8' if k in c else '未测' for k in ('Q_old','Q_scratch','ref_readable','D_old','G3model_correct','G3oracle_correct','own_joint')])+' |')
    sec+=['','Expected 必须独占最后一行、唯一且有自然 EOS；缺读仍占分母。真值由程序给出，仅用于诊断评分器在给定正确参考时能做什么。对应的模型自产参考先按哈希封存。[逐问答案与真值](supplement/results.json) · [参考值封存](supplement/raw/Cal/reference-seal.json)']
    sections.append('\n'.join(sec))
    sec=['## 首分最后一步的缓存互换','',
         '原 Qwen 字形结果可见后追加，独立封存。U 表示无空格 Unicode 减号，A 表示无空格 ASCII 连字符。第一字母指定所有层减号位置的 K/V 来源，第二字母指定其余历史位置的 K/V 来源。最后一个空格在四格中重新计算。表中数值为真答分减假答分。','',
         '| 权重 / 面板 | UU | AU（只换减号位置） | UA（只换其他位置） | AA |','|---|---:|---:|---:|---:|']
    for mod in ('base','Cal'):
        h=kv[mod];rr=h['source_rows'];panel=[v for k,v in rr.items() if k!='anchor' and v['usable']]
        for label,rows in [('原锚',[rr['anchor']] if rr['anchor']['usable'] else []),('16 源',panel)]:
            if len(rows)!=(16 if label=='16 源' else 1):
                sec.append(f'| {mod} / {label} | 缺少有效复现 | — | — | — |');continue
            sec.append('| '+('原 Qwen' if mod=='base' else 'Cal')+' / '+label+' | '+' | '.join(f"{sum(x['margin'][k] for x in rows)/len(rows):+.4f}" for k in ('UU','AU','UA','AA'))+' |')
    sec+=['','自然首分及前三步前缀与未干预回执逐位比较，原 Qwen 和 Cal 分别验证 '+str(kv['base']['clean_history_identity'])+'/34、'+str(kv['Cal']['clean_history_identity'])+'/34 个目标的两套历史。混合 K/V 是人为状态，结论限定在输出数字前这一步。此处每源只用一个焦点问法与一个错值，和主实验的两道等价算式、两个等距错值分开报告。[缓存交叉预案](cache-path/protocol.json) · [四格完整 logits](cache-path/raw/) · [逐源验证](cache-path/results.json)']
    sections.append('\n'.join(sec))
    z=state['raw_counts']
    sections.append(f"## 资源与复核\n\n主实验 {z['primary']} 个输入。补充包 {z['supplement_planned']} 个预定输入，实际 {z['supplement_forwarded']} 个有模型前向，余下的依预案标记上游参考缺失。另有 {z['cache_target_groups']} 个缓存对照目标、{z['cache_factorial_readouts']} 个末步读数。三组按同一 GPU 锁串行，含加载与所有尝试合计 {state['charged_A800_hours']:.4f} A800 卡时。训练 0，API 费用 $0。全量词表张量、token/mask/绝对位置、时间戳、权重标识、代码哈希和独立 CPU 复算见[总索引](status.json)与[资源账本](resource-ledger.json)。")
    return '\n\n'.join(sections)
if __name__=='__main__':
    (F/'TABLES.md').write_text('# 算术机制干预结果表\n\n'+tables().replace('(interventions/','(')+'\n')
