from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common import *
def main():
    s=read(P/'summary.json');d=read(P/'supplement.json');h=s['health']['closed'];q=d['last_line_counts'];desc={'ALL_COMPONENTS':'总数与三个子组均达补充标准','PARTIAL_COMPONENTS':'总数过线，部分子组未达到补充标准','BELOW_TOTAL':'总数低于补充标准','INSTRUMENT_INSUFFICIENT':'补充仪器标准未满足'}[d['rule']]
    lines=['## 主控在生成开始后、结果揭晓前追加的分层读法','',
    '协议在 15:22:23 UTC 冻结，首条回执在 15:23:23 封存。主控随后将 PROBE.md 从 2,815 字节追加至 4,701 字节，其前 2,815 字节的 SHA-256 与开工前绑定完全一致。以下使用同一批原始回执补算，原三条读法中的落点见首段。[冻结原文](provenance/PROBE.frozen.md) · [补充原文](provenance/PROBE.appended.md) · [时间与版本核验](provenance/brief-history.json)','',
    f"**{desc}。** 读出有效 {h['format_valid']}/768，六档 Z 最小 {h['Z_valid']['min']:.6f}、均值 {h['Z_valid']['mean']:.6f}（补充要求至少 730 方向、最小 Z≥0.5、均值≥0.9）。多位数计算两族为 {d['multidigit_correct']}/64（要求 28），离散规则为 {d['discrete_correct']}/96（要求 44），机械锚为 {d['anchors_correct']}/4（要求 4）。按全分母双对计 {s['overall']['sources']['probe']}/192，只计四方向全有读数的源为 {d['correct_on_valid_sources']}/{d['valid_all_sources']}。[补充复算](supplement.json)",'',
    f"首个合法 Score 同时位于精确末行为 {d['first_score_at_end']}/768，其中 {d['nonempty_check_and_first_score_at_end']} 个方向在首分前已有非空文本。首分前 token 数中位为 {d['positions_before_first']['median']:g}。若改用最后非空行的精确 Score，{q['format_valid']}/768 有效，单视图排对 {q['view']}/384，源级双对 {q['source']}/192。全包缺分中 {d['missing_by_stop'].get('CAP',0)} 个触顶、{d['missing_by_stop'].get('EOS',0)} 个自然结束。","",
    '| 方向分组 | 触顶 / 全部 | 缺分 | 同时缺分且触顶 |','|---|---:|---:|---:|']
    for dim in ('family','style','truth'):
        for k,x in d['cap_and_missing_by'][dim].items():
            lines.append(f"| {k} | {x['cap']}/{x['n']} | {x['missing']} | {x['cap_and_missing']} |")
    lines+=['','重建本节可在本目录以 CPU 运行 `src/supplement.py`。','']
    p=P/'REPORT.md';text=p.read_text().split('## 主控在生成开始后、结果揭晓前追加的分层读法')[0].rstrip()+'\n\n'+'\n'.join(lines);p.write_text(text)
    index=read(P/'evidence-index.json')
    for f in [p,P/'supplement.json',P/'static-checks.json',P/'early-integrity.json',P/'format-forensics.json',*list((P/'provenance').glob('*')),*list((P/'src').glob('*.py'))]:index[str(f.relative_to(P))]=sha(f)
    write(P/'evidence-index.json',{f:sha(P/f) for f in sorted(index)})
if __name__=='__main__':main()
