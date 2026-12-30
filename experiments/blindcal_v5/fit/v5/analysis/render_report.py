"""Render measured facts only, after both independent checks and release."""
from pathlib import Path
import sys,os,subprocess,datetime,json,hashlib
A=Path(__file__).resolve().parent;J=A.parent;E=J.parents[1]
def at(p):return json.loads(p.read_bytes())
def value(n):
    return str(n) if isinstance(n,int) else f'{n:.9g}'
def render():
    assert os.getenv('CUDA_VISIBLE_DEVICES')==''
    proc=subprocess.run([sys.executable,'-IBu',str(A/'check_fit.py')],capture_output=True,text=True,check=True)
    x=at(E/'FIT_V5_SUMMARY.json')
    assert x==at(J/'summary.json') and json.loads(proc.stdout)['check']['route']==x['route']
    r=at(A/'resource.json')
    out=['# BlindCheck-Cal v5 · 最终开发轮', '', '**'+x['route']+'**。正式拟合 '+str(x['fit_count'])+' 次，完成 '+str(x['formal_steps'])+'/384 步。']
    if not x['fit_admitted']:
        out.extend(['','训练准入未过。触发项 '+str(x['block'])+'。四面板及监测均未测量，没有重试。'])
    else:
        card=at(A/'gatecard.json')
        assert card['route']==x['route'] and card['signed_summary_sha256']==hashlib.sha256((E/'FIT_V5_SUMMARY.json').read_bytes()).hexdigest()
        missing=card['unmet']
        s=x['panel_decisions'];m=x['monitor']
        out+=['',f"按未放宽的 44 项判据，得到 {card['n']} 项可判读数，其中 {len(missing)} 项未过。"+('未过项为 '+'、'.join(missing)+'。'if missing else''),
              f"闭式双变体同时正确 {s['closed'][0]}/192，公开排对 {s['public_correct']}/272，监测判定 {m['route']}。同温和多温组按底表各项共同判定。",
              '', '## 逐项判据','', '|模块|指标|实测|限制|通过|','|---|---|---:|---:|---|']
        for z in card['entries']:
            suffix=''if not z['denominator']else '/'+str(z['denominator'])
            out.append('|'+z['group']+'|'+z['key']+'|'+value(z['observed'])+suffix+'|'+z['comparison']+' '+value(z['threshold'])+'|'+('是'if z['passed']else'否')+'|')
        if card['n']<44:out.append('部分仪器读数无效，未判项目不计为通过。')
        out+=['','## 训练与读回','',
              f"从 Qwen2.5-14B-Instruct 零增量开始，q/v LoRA rank 16、alpha 32、seed 20261130，融合 AdamW，学习率 5e-5。全程使用末步权重 {x['weights']}。两卡逐步回执共 {x['training']['audited_receipts']} 份，实际初始 KL 为 {x['initial_kl']}。",
              f"Q、C、B 三阶段分别封存 {x['stages']['postq']['n']}、{x['stages']['postc']['n']}、{x['stages']['postb']['n']} 次读数。B 双向六档期望按 T=3 消偏。原始逻辑与独立读回比对结果为 {x['independently_checked']['official_vs_frozen']}。"]
    out+=['','## 固定训练清单与准入','',
          '1,536 对人票、65 对同层候补、64 对监测沿用 v4r。人票分层不变，新增的 24 个四项枚举源使程序源总数达到 312 个，624 个视图，另保留 26 对等长同源近邻。106 个历史单候选提取按物理哈希复核。为保持监测隔离，第 63、65 步交换完整程序源。']
    if 'Q'in x['controls']:
        z=x['controls']['Q']
        out+=['',f"首步命中 {z['eligible']}/624，要求至少 500，每族至少 24/48。各族按 48 计。",'','|训练族|命中|','|---|---:|']
        for name,count in sorted(z['family'].items()):out.append(f'|{name}|{count}/48|')
    if 'human'in x['controls']:
        z=x['controls']['human']
        out+=['',f"人票原生双序合规 {z['valid']}/1536，门槛 1,383。开放首步锚候选 {z['anchors']}/1536，门槛 1,152。"]
    out+=['','## 双卡借还','',
          '|段|任务|开始|释放|上游接回|秒|卡时|','|---:|---|---|---|---|---:|---:|']
    for v in r['all_legs']:
        out.append(f"|{v['segment']}|{v['mode']}|{v['start']}|{v['socket']['closed']}|{v['assigned']}|{v['seconds']:.3f}|{v['gpu_hours']:.6f}|")
    out+=['',f"含 D5 共 {r['gpu_hours']:.6f} A800 卡时，Fit 部分 {r['hours_not_including_D5']:.6f} 卡时。外部模型 API 为零，HH375 和 TSR 均未启封。",
          '', '## 证据与范围','',
          '结果仅限开发面板，未做独立确认。四个变化合并实施，无法单独识别每项的因果贡献。本轮不追加拟合、重测或改门。',
          '', f"协议 {x['protocol']}。详见 [汇总](FIT_V5_SUMMARY.json)、[资源账](fit/v5/analysis/resource.json)、[完整索引](fit/v5/analysis/index.json) 和 [独立只读复核](fit/v5/analysis/check_fit.py)。"]
    report=E/'FIT_V5_REPORT.md';body='\n'.join(out)+'\n'
    if report.exists():assert report.read_text()==body
    else:
        with report.open('x')as o:o.write(body)
    print(x['route'],report)
if __name__=='__main__':render()
