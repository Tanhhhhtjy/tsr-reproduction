"""Static rendering of the sealed comparison bodies and diagnostic readings."""
from decode import *
import csv,html
a=read(D/'results.json'); rows=a['rows']
def escape(s):
    return html.escape(str(s).strip(),quote=False).replace('|','&#124;').replace('\n','<br>').replace('\x60','&#96;').replace('*','&#42;')
def good(x):return '吻合' if x else '不吻合'
def textquality(x):
    if x=='?':return '取舍不明'
    if x=='X':return '未判出唯一正确项'
    return x
def meta(z):
    return textquality(z['old'])+' → '+textquality(z['live'])
def add_case(r):
    code=r['case']; nm='程序真值' if r['kind']=='program' else '人票'
    target=(str(r['gold'])+'，' if r['kind']=='program' else '')+r['target']
    ot=('未定' if r['old']=='?' else good(r['s_ok0']))
    pt=good(r['s_ok1'])
    A(f"### {code}　{r['type']}\n")
    A(f"原记录 \x60{r['key']}\x60。距离 {r['d']}/{r['den']} = {r['ratio']:.4f}。{nm}为 {target}。正文指向 {meta(r)}（{ot} → {pt}）。")
    if 'program_input' in r:
        src=r['program_input']
        A('\n> '+escape(src['question'])+'  \n> A　'+escape(src['A'])+'  \n> B　'+escape(src['B']))
    A('\n|原模型比较正文|64 步后现场比较正文|\n|---|---|')
    A('|'+escape(r['before']['text'])+'|'+escape(r['online']['text'])+'|\n')
    A(f"**核查**　{r['comment']}  ")
    A(f"**连续分差**　原始 {r['b_gap']:+.5f}，固定前缀 {r['f_gap']:+.5f}，现场 {r['a_gap']:+.5f}。原始与现场发出的数字依次为 {r['before']['score']} → {r['online']['score']}。")
    A(f"\n[原始回执](../{r['before']['receipt']}) · [现场回执](../{r['online']['receipt']})\n")
lines=[]; A=lines.append
A('# 漂移见证逐条对照\n')
A('A、B 表示该次输入的实际槽位，BA 已同步交换候选和目标。X 表示否定两者或自相矛盾，? 表示未明确取舍。只展示原生评分标记之前的比较正文，去除首尾显示空白，原词元、计数和解码结果不变。人票只表示偏好方向。注释为本次工程人工复读，未另聘盲审。连续分差为实际槽位第一项减第二项，正值选 A。固定前缀与现场均用同一临时权重。\n')
for label,grp in [('程序题大改写', [r for r in rows if r['large'] and r['kind']=='program']),('人票大改写',[r for r in rows if r['large'] and r['kind']=='human']),('另外四个固定前缀与现场反向的低编辑方向',[r for r in rows if r['flip'] and not r['large']])]:
    A(f'## {label}（{len(grp)}）\n')
    for z in grp:add_case(z)
assert sum(t.startswith('### ') for t in lines)==21
(D/'COMPARISONS.md').write_text('\n'.join(lines))
lines=[]; A=lines.append
A('# 全部 64 个方向\n')
A('P 为程序题，H 为人票。各行目标均按当前槽位重映射。正文的 X 为双否或冲突，? 为取舍不明确。分差列按原模型生成、临时模型固定前缀、临时模型现场生成依次排列。末列同向判定以 T3 连续分差为准，按题观察时请勿重复计算 AB 和 BA。\n')
A('|方向|目标|编辑比|原文→现场结论|三个分差|固定与现场反向|双序同向 前→后|复读说明|\n|---|---|---:|---|---:|---|---|---|')
for r in rows:
    A('|{}|{}|{:.4f}|{}→{}|{:+.4f} / {:+.4f} / {:+.4f}|{}|{}→{}|{}|'.format(r['case'],r['target'],r['ratio'],r['old'],r['live'],r['b_gap'],r['f_gap'],r['a_gap'],'是' if r['flip'] else '否','是' if r['b_agree'] else '否','是' if r['a_agree'] else '否',r['comment']))
A('\n明细、文件位置、原始 ID 和 SHA-256 均见 [results.json](results.json)。')
(D/'ALL64.md').write_text('\n'.join(lines)+'\n')
with (D/'directions.tsv').open('w',newline='') as f:
    cols='case key kind style target gold d den ratio large old live s_ok0 s_ok1 b_gap f_gap a_gap b_ok f_ok a_ok b_agree a_agree digit_change weak_fixed flip type comment'.split()
    w=csv.DictWriter(f,fieldnames=cols,delimiter='\t',extrasaction='ignore')
    w.writeheader()
    for r in rows:w.writerow(r)
print('comparisons=21, summary directions=64')

