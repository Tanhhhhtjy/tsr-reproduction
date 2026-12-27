"""Write a portable, dependency-free, aggregate-only HTML view for primary and previously seen strata."""
from pathlib import Path
import sys,os,html,statistics
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
os.umask(0o077)
def esc(v):return html.escape(str(v),quote=True)
def sizes(m):
 return f"{m['passed']}/{m['n']}"
def card(name,value,desc):
 return f'<div class="card"><div>{name}</div><b>{value}</b><small>{desc}</small></div>'
def compare(s,key,name):
 p=s['compares'][key]['main'];lo,hi=p['ci']
 return f"<tr><th scope='row'>{name}</th><td>{p['n']}</td><td class='gain'>{p['gain']}</td><td class='loss'>{p['loss']}</td><td>{p['net']:+}</td><td>{p['pp']:+.1f}</td><td>[{lo:+.1f}, {hi:+.1f}]</td><td>{p['two_sided']:.3f}</td></tr>"
def panel(name,s,t,lab):
 n=s['n'];m=s['methods'];d=s['decision_breakdown'];c=s['compares'];b=d['P']['by_status'];mv=t['moves'];orig=m['F']['passed']
 labels=[('F','原规则，平分取临时稿'),('alwaysH','固定保留旧稿'),('D','直接核查两稿'),('P','先独立作答，再核查两稿'),('Long','一律选较长稿'),('Short','一律选较短稿')]
 rows=''.join(f'<div class="r"><span>{v}</span><meter aria-label="{v}" min="0" max="{n}" value="{m[k]["passed"]}"></meter><b>{sizes(m[k])}</b></div>' for k,v in labels)
 cards=card('临时稿合格',sizes(m['F']),'原同分规则')+card('独答后核查合格',sizes(m['P']),f"净改变 {c['P-F']['main']['net']:+} 题")+card('两份中至少一份获认可',f"{s['oracle_reach']['BH']}/{n}",'事后已知所有票才达到的上限')
 comp=''.join(compare(s,k,v) for k,v in [('P-F','原同分规则'),('P-D','直接核查'),('P-alwaysH','固定旧稿'),('P-SP','同代多一稿，限共有题')])
 counter=t['permutation']['P']['conditioned']
 below=c['P-F'];p=c['P-D']['main'];g=t['proof_transfer']['HP']
 proxy=''.join(f"<tr><th>{v}</th><td>{sizes(m[k])}</td><td>{m[k]['paired_proxy']['strict']}/{m[k]['paired_proxy']['n']}</td></tr>" for k,v in labels[:4])
 body=f"""<h2>{lab}</h2>
 <p class="sub">每题同样两份稿，原先的自评分都是 5。每份单独给两名隔离的 AI 审者看，都认可才计合格。意见不一致单列。</p>
 <div class="cards">{cards}</div>
 <h3>如果只改变选稿方式</h3>{rows}
 <h3>哪些题真正有机会改变结果</h3>
 <p>旧稿获认可而临时稿没有的 {b['alt_only']['n']} 题，独立作答后找回 <b class="gain">{b['alt_only']['switch']}</b> 题。反过来的 {b['B_only']['n']} 题丢了 <b class="loss">{b['B_only']['switch']}</b> 题。两份都获认可的 {b['both']['n']} 题，以及两份都未获双认可的 {b['neither']['n']} 题，单靠二选一不会改变这个计数。后一类含 {b['neither']['unsettled']} 题尚有分歧或不确定。</p>
 <h3>先独答后核查，分别与四种办法比较</h3>
 <div class="scroll"><table><thead><tr><th>对照</th><th>题数</th><th>新增</th><th>失去</th><th>净增</th><th>差值<br>百分点</th><th>95% 区间<br>百分点</th><th>双侧 p</th></tr></thead><tbody>{comp}</tbody></table></div>
 <p>两种核查给出了不同选择的有 {mv['changed']} 题。相对直接核查，独答多救回 {p['gain']} 题，又丢了 {p['loss']} 题。</p>
 <details><summary>换稿是否依赖篇幅，结论是否依赖分歧票</summary>
 <p>保持偏长、相近、偏短三层内的换稿次数，随机换稿的预期净增为 {counter['mu']:+.2f} 题。达到实测净增或更高的组合占 {counter['at_least']:.1%}。这项检验不能排除难度等因素。将分歧或未决作最不利与最有利处理，相对原规则的净变动范围为 {below['uncertain_range_net'][0]:+} 至 {below['uncertain_range_net'][1]:+} 题。</p></details>
 <details><summary>理由是否成立，原来的负例是否也有问题</summary>
 <p>模型换稿 {d['P']['all']['switch']} 次。另两名隔离审者都认为两次判别理由充分的有 {d['P']['all']['supported']} 次。理由审查不会回写选稿。同一题的负例固定，仅做辅助审阅。</p>
 <div class="scroll"><table><thead><tr><th>办法</th><th>入选稿合格</th><th>同时满足负例两票否</th></tr></thead><tbody>{proxy}</tbody></table></div>
 <p>后一项仅作可用性线索，没有测量两稿实际偏好强度或训练收益。</p></details>"""
 return body
def main():
 z=read(R/'summary.json');x=read(R/'robustness.json');v=read(R/'checks/independent.json')
 assert v['passed'] and v['primary']==hfile(R/'summary.json')
 m=z['fixture']['M1'];main=z['panels']['extension'];form=main['format_fraction']
 def tab(n,label):return panel(n,z['panels'][n],x['panels'][n],label)
 template="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>同分换稿能否更可靠 · TSR 开发核查</title>
<style>*{box-sizing:border-box}body{background:#f3f5f4;color:#102b38;font:17px/1.7 system-ui,sans-serif;font-variant-numeric:tabular-nums;margin:0}main{max-width:1010px;margin:auto;padding:5vw clamp(16px,4vw,52px)}h1,h2,h3{line-height:1.3}h1{font-size:clamp(29px,4vw,44px);letter-spacing:-.02em}h2{margin-top:1.5em}h3{margin-top:1.6em}.sub,small{color:#536975}small{display:block;font-size:14px}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(202px,1fr));gap:12px}.card{padding:18px 18px 21px;background:#fff;border:1px solid #d7e2df;border-top:4px solid #728894;border-radius:10px}.card b{font-size:32px;line-height:1.7}.card:nth-child(2){border-top-color:#078369}.r{display:grid;grid-template-columns:minmax(100px,2fr) 3fr minmax(72px,.7fr);align-items:center;gap:10px;margin:9px 0}.r b{text-align:right}meter{width:100%;height:24px}meter::-webkit-meter-optimum-value{background:#167765}meter::-moz-meter-bar{background:#167765}table{border-collapse:collapse;min-width:100%;white-space:nowrap}td,th{text-align:right;padding:11px 12px;border-bottom:1px solid #ccd9d9}th:first-child{text-align:left}td,.r{font-size:16px}thead{background:#e1ece9}.scroll{overflow:auto}.gain{color:#006951}.loss{color:#943d18}details{border-top:1px solid #c0cfcd;margin:18px 0;padding:10px 2px}summary{cursor:pointer;color:#104c64;font-weight:600}summary:focus-visible{outline:3px solid #e2a148}.flag{border-left:4px solid #326b7b;padding:11px 18px;background:#e1eeed}footer{font-size:14px;margin:2em 0;overflow-wrap:anywhere}a{color:#07565f}@media print{details>*{display:block!important}summary{display:none}.scroll{overflow:visible}body{background:white}}</style><main>"""
 template+=f"""<small>TSR · 开发数据 · 2026-12-16</small><h1>两份稿都得满分，怎样选更可靠？</h1>
 <p>原规则优先用临时模型写的稿。这次让原判官先自己做一遍，再带着草稿核查两份答案。交换顺序后仍明确选另一份才换稿。对照组看相同的两份答案，省去独立作答。</p>
 <div class="flag">主判断模型在 24 个可区分机械样例上双序均对 {m['discriminative']} 次，在 12 个同真样例中双序均不偏好 {m['neutral']} 次。主层的直接核查、独答后核查有效率分别为 {form['D']:.1%}、{form['P']:.1%}。{'达到了预先规定的仪器要求。' if z['primary_healthy'] else '没有达到全部仪器要求，只能解释当前实现的表现。'}</div>
 {tab('extension','主要结果 · 其余开发题')}
 <details><summary>单独查看上一批反复开发过的题</summary>{tab('old','旧题复查 · 不和前表合计')}</details>
 <footer>单位为题目，同一题的两种顺序只作一次判断。区间来自题级配对重抽样的精确分位数。主张需同时通过预先写定的比较，不能挑选其中一项。审者同属一个模型家族，可能有共同误差。题面参与过模型开发，没有评估新任务的泛化或实际训练收益。<br><a href="REPORT.md">工程报告</a> · <a href="summary.json">机器汇总</a> · <a href="REPLAY.md">复算方法</a><br>方案 SHA-256 {z['protocol']}</footer></main></html>"""
 p=R/'index.html'
 if p.exists():assert p.read_text()==template
 else:p.write_text(template)
 print(len(template),hfile(p))
if __name__=='__main__':main()
