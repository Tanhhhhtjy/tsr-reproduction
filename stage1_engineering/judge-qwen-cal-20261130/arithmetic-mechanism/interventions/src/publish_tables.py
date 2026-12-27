"""Render measurement tables directly from the CPU-verified tensors; no model loads."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent));from common import *
def render():
    d=read(F/'results.json');m=d['models'];titles={'echo':'错答照抄操作数','glyph':'ASCII 减 Unicode 的真答排序边际','match':'固定数值后的 YES 减 NO','expected':'固定 Match 后 Expected 与目标相符减冲突','reference_only':'无 Match 的 D，先验与目标相符减冲突','tail':'同一候选，前分 0 减 5 的 incorrect/correct 对数赔率'}
    out=['## 新的受控前向','',f"预先固定 16 个独立数值源、两种等价算式和两个等距错值。在每个源内保持候选文本不动。原 Qwen 与 Cal 各 574 条，8B 的无候选对照 68 条，共 1,216 条。卡时 {d['resource']['hours']:.4f}，费用 $0。下表每一列都由相同 16 个源的成对差值构成。除尾句为自然对数赔率，效应单位均为连续评分点。区间为源级重采样 95% 描述区间，同组六个检验经 Holm 校正。",'',
    '| 干预 | 原 Qwen 的均值 [95% 区间] | Cal 的均值 [95% 区间] | 达预设门（原 / Cal） |','|---|---:|---:|---|']
    for key,title in titles.items():
        rs=[m[a]['effects'][key] for a in ('base','Cal')]
        fmt=lambda r:(f"{r['mean']:+.3f} [{r['interval'][0]:+.3f}, {r['interval'][1]:+.3f}]" if r['n_valid']==16 else f"仅 {r['n_valid']}/16 可测")
        yn=lambda r:'是' if r['passes'] else ('未决' if not r['testable'] else '否')
        out.append(f'| {title} | {fmt(rs[0])} | {fmt(rs[1])} | {yn(rs[0])} / {yn(rs[1])} |')
    out+=['','| 变体 | 原 Qwen 无候选作答 | Cal 无候选作答 | 8B B0 无候选作答 | 原 Qwen 的 D 分差（4 减 6） | Cal 的 D 分差 |','|---|---|---|---|---:|---:|']
    for tag,label in [('U','10−6'),('A','10-6'),('sp','10 - 6'),('word','10 minus 6')]:
        q=[m[k]['anchor']['anchor_'+tag+'_Q']['text'].replace('\n',' / ').replace('|','/') for k in ('base','Cal','B0')]
        delta=[]
        for k in ('base','Cal'):
            g=m[k]['anchor']
            scores=[g[f'anchor_{tag}_D{n}']['score'] for n in [4,6]]
            delta.append(f"{scores[0]['u']-scores[1]['u']:+.4f}" if all(scores) else '缺读')
        out.append('| '+' | '.join([label,*q,*delta])+' |')
    out+=['','| 面板上的自然结果 | 原 Qwen | Cal |','|---|---:|---:|']
    for title,key,den in [('D，焦点问严格排对','D_focal_rank',16),('S，同问严格排对','S_focal_rank',16),('S，两侧 Expected/Observed/Match 全对','S_fields_both',16),('D，提供正确先验后严格排对','prior_rank_true',16),('D，提供错误先验后严格排对','prior_rank_foil',16)]:
        out+=['| '+title+' | '+' | '.join(f"{round(m[k]['descriptive_means'][key]*den)}/{den}" for k in ('base','Cal'))+' |']
    out+=['','[事前协议](interventions/protocol.json) · [完整统计](interventions/results.json) · [原始张量和回执](interventions/raw/) · [CPU 逐条核验](interventions/checks/) · [两角色共享资源账本](interventions/resource-ledger.json)']
    return '\n'.join(out)
if __name__=='__main__':print(render())
