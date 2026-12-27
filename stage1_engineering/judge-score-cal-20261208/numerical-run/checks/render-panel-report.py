"""Attach measured outcomes after the separate gate verifier has written its terminal receipt."""
import json
import time
from pathlib import Path

run = Path(__file__).resolve().parents[1]
def read(path):
    return json.loads((run / path).read_bytes())

def render():
    report = run / 'REPORT.md'
    while not (run / 'checks/terminal-independent.json').exists() or '## 独立终核' not in report.read_text():
        if (run / 'checks/terminal-verification-error.json').exists():
            raise RuntimeError('Independent terminal verification needs attention')
        time.sleep(5)
    check = read('checks/terminal-independent.json')
    s = read('summary.json')
    assert check['verified'] and check['route'] == s['route'] and s['terminal']
    if not all((run / 'panels' / (k+'.json')).is_file() for k in ('public','pool','closed')):
        return
    c, u, g = (read('panels/'+k+'.json') for k in ('closed','public','pool'))
    if any('error' in p for p in [c,u,g]):
        return
    rank, anchor = u['public'], u['anchors']
    n, d, v, k = c['counts']
    gain, loss = c['transitions']['raw_verify']
    pool = g['counts']['3']
    assembly = [
        '## 三个面板的末步结果', '',
        f"正式拟合步数 {s['formal_steps']}。终局为 **{s['route']}**。三个面板共封存 {read('checks/independent-panel-replay.json')['count']:,} 个方向。", '',
        '| 面板 | 实测 | 冻结判定 |','|---|---|---|',
        f"| 闭式 | 双变体均排对 {n}/192（门 168），双值 {d}/96（84），离散 {v}/96（84），自然演算 {k}/48（42）。相对同指令原 Qwen 改对 {gain}、改错 {loss}，单侧精确 p={c['p']:.6g} | {c['status']} |",
        f"| 公开人票 | {rank['correct']}/{rank['n']}，短胜 {rank['short']}、近等长 {rank['near']}、长胜 {rank['long']}、非平分 {rank['strict']}（门分别为 61、47、141、220），机械锚 {anchor['correct']}/4 | {u['status']} |",
        f"| 自产池 | 10 个结构可行组中合法配对 {pool['legal']}（门 8），合法且跨度 ≥0.30 共 {pool['legal_wide']}（门 6）。15 组不限长度时跨度达标 {pool['unfiltered_wide']}（门 11） | {g['status']} |",'',
        f"公开面板相对原 Qwen-D、Cal-D 的同题配对差单侧 95% 下界分别为 {100*u['paired']['raw_D']['one_sided_lower95']:+.2f} 和 {100*u['paired']['Cal_D']['one_sided_lower95']:+.2f} 个百分点，冻结条件分别为 >0 和 >−8。有效 Score 方向为 {rank['valid']}/544，机械锚为 {anchor['valid']}/8，自产池为 {pool['valid']}/105。闭式四个对照的仪器状态见 [闭式逐项结果](panels/closed.json)。",'',
        f"末步适配器 SHA-256 为 `{read('training/fit/result.json')['adapter']}`。此次恢复的正式拟合仅运行一次，训练用时 {sum(r['seconds'] for r in read('resource-ledger.json')['leases'] if r['stage']=='fit')/3600:.2f} 卡时。原 kernelcheck 停止回执的哈希已独立复核。",'',
        'CPU 准入回执的计数类型转换、漂移归约器读取已冻结正则文件的权限均有技术事件回执。漂移归约使用已完成的 64 个方向，复用现有模型输出。[计数修复](incidents/001-native-json-count/resolution.json) · [漂移归约回执](incidents/002-frozen-regex-read/resolution.json)','',
        '[公开逐对结果](panels/public.json) · [自产池逐组结果](panels/pool.json) · [全部逐方向读数](panels/directions.json) · [独立科学判定](checks/independent-panel-gates.json) · [最终协议](protocol-final.json)','']
    if (run / 'incidents/003-panel-native-boolean/resolution.json').exists():
        assembly.extend(['闭式计数器的 NumPy 布尔值已转换为原生 JSON 布尔值。全部 3,072 个闭式方向用原始 logits 在 CPU 重算，新增生成 0 次。[闭式归约回执](incidents/003-panel-native-boolean/resolution.json)',''])
    from datetime import datetime, timezone
    eta=run/'eta.json'
    final_eta={'stage':'terminal','terminal':True,'route':s['route'],'estimated_remaining_stage_seconds':0,'utc':datetime.now(timezone.utc).isoformat()}
    etmp=eta.with_suffix('.terminal.tmp')
    etmp.write_text(json.dumps(final_eta,sort_keys=True)+'\n')
    etmp.replace(eta)
    tmp=report.with_suffix('.terminal.tmp')
    tmp.write_text(report.read_text().split('\n## 三个面板的末步结果')[0].rstrip()+'\n\n'+'\n'.join(assembly))
    tmp.replace(report)

if __name__=='__main__':
    render()
