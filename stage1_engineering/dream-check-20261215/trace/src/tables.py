from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'src'))
from common_d import *
tr=R/'trace'
s=read(tr/'summary.json')
assert read(tr/'checks/verified.json')['summary']==hfile(tr/'summary.json')
t=s['tables']
def row(*items):return '| '+' | '.join(map(str,items))+' |'
def cols(*items):return [row(*items),row('---',*['---:']*(len(items)-1))]
ls=['## 事后核对同一个错误是否消失','','只读已封存资料。38 道原稿不合格题各有两条建议，合计 76 条。另请四个独立会话分组，各条建议有两人核对。审者看到原题、旧答、建议和两份随机排序的答卷，看不到哪一份用过建议，也看不到原来的等级。下表只对前后两轮都一致认定的具体错误作分解，单位为建议次数，同一道题可能算两次。','']
ls+=cols('建议类别','原先两票一致','复审也两票一致','有建议时缺陷还在','有建议时缺陷未见','无法判定')
for k,name in [('TQ','只看题，命中旧错'),('TH','读旧稿，命中旧错'),('WQ','只看题，建议本身有错'),('WH','读旧稿，建议本身有错')]:
 u=t[k]['all'];ls.append(row(name,u['n'],u['confirmed'],u['present'],u['absent'],u['unclear']))
ls+=['','命中旧错的一行追踪旧稿的对应缺陷。建议本身有错的一行追踪回答是否也犯了建议里那个特定错误。没有发现该错误不等于整题答好。两轮都无法确认的条目不强行归类。','','另限原方案两边均没有传入建议的 35 题。下表在每个方向比较传入建议前后同一个缺陷是否存在。','']
ls+=cols('建议类别','复审一致','从有到无','从无到有','一直有','一直无','至少一次不明')
for k,name in [('Tboth','命中旧错'),('Wboth','建议本身有错')]:
 z=t[k]['empty_control'];q=z['sides']
 ls.append(row(name,z['confirmed'],*[q.get(a,0) for a in ('10','01','11','00')],sum(n for code,n in q.items() if '?' in code)))
ls+=['','这是有选择的事后核查，不能把错误相同视为模型照抄的直接证据。建议本身可能同时有对有错，盲审优先标其主要错误。两份答卷也会有采样波动。详见[审读规则](trace/review/RUBRIC.md)、[统计](trace/summary.json)和[独立复核](trace/checks/verified.json)。']
p=tr/'checks/tables.md';b='\n'.join(ls)+'\n'
if p.exists():assert p.read_text()==b
else:p.write_text(b)
