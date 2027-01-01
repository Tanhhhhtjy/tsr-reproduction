"""Render only sealed CPU evidence. No checkpoint selection or generation."""
from pathlib import Path
import sys,collections
sys.path.insert(0,str(Path(__file__).resolve().parent))
from support import *
SEEDS=['42','43','mean'];CONTRASTS=['C5-vs-M1','C5-vs-A2','A2-vs-M1']
GROUPS={'M1':['M1'],'A2s42':['A2s42'],'A2s43':['A2s43'],'A2':CONTROL[1:],'C5s42':[MODELS[0]],'C5s43':[MODELS[1]],'C5':MODELS}
LABELS={'J-Raw':'J-Raw 限长 2W+T','J-PairCal':'J-PairCal 限长 2W+T','over':'开放题超过 2,500 字符','ifeval':'IFEval 严格整题通过','parsed':'GSM8K 终值可提取','exact':'GSM8K 终值匹配'}
LIMIT={'J-Raw':1836,'J-PairCal':1836,'over':918,'ifeval':1082,'parsed':1200,'exact':1200}
A2_VALUES={'J-Raw':1185,'J-PairCal':1229,'over':205,'ifeval':332,'parsed':575,'exact':223}
def pct(f):return f'{100*f:.2f}%'
def pp(f):return f'{100*f:+.2f}'
def pc(c,n):return str(c)+'/'+str(n)+' ('+pct(c/n)+')'
def num(v):return 'n/a' if v is None else f'{v:+.4f}'
def summaryci(g,style='p',lb=True):
 fmt={'p':pct,'s':num,'d':pp,'c':lambda x:f'{x:+.2f}'}[style]
 if g['point']is None or g['ci95'] is None:return 'n/a'
 out=fmt(g['point'])+' ['+', '.join(fmt(t) for t in g['ci95'])+']'
 if lb:out+=' ('+fmt(g['lower95'])+')'
 return out
def flag(v):return '通过'if v else '未过'
def table(columns,body):
 rows=['| '+' | '.join(map(str,columns))+' |','|'+'---|'*len(columns)]
 for line in body:
  assert len(line)==len(columns)
  rows.append('| '+' | '.join(map(str,line))+' |')
 return '\n'.join(rows)
def gates_table(g):
 d=g['verdict'];z=[]
 for k,label in LABELS.items():
  t=d['thresholds'][k];n=LIMIT[k];a=d['values'][k]
  z.append([label,pc(A2_VALUES[k],n),pc(a,n),('≤ ' if k=='over'else '≥ ')+str(t),f"{g['margins'][k]:+d}",flag(d['passed'][k])])
 return table(['指标','A2 对照','M2-Clean','整数线','余量','判定'],z)
def into_groups():
 bench=read(V/'benchmark-stats.json')['per_model']
 rows_by_actor={m:gen(m)for m in ALL}
 out={}
 for title,who in GROUPS.items():
  sides=collections.defaultdict(list)
  for m in who:
   for x in rows_by_actor[m]:sides[x['dataset']].append(x)
  obs={}
  for k,v in sides.items():
   shape=sc.volumes(v);second.same(shape,second.volumes(v))
   shape.update(n_over=sum(y['chars']>2500 for y in v),n_cap=sum(y['stop']=='CAP'for y in v),n_empty=sum(not y['text'].strip()for y in v),legal=sum(y['compliant']for y in v),chars=sum(y['chars']for y in v))
   obs[k]=shape
  vals={k:sum(bench[m][task][field]for m in who)for k,task,field in [('ifeval','IFEval','prompts'),('instructions','IFEval','constraints'),('unknown','GSM8K','unknown'),('correct','GSM8K','correct')]}
  vals['parsed']=len(who)*600-vals['unknown'];vals['wrong']=vals['parsed']-vals['correct']
  out[title]=dict(nseeds=len(who),lengths=obs,**vals)
 return out
def open_table(op,small=False):
 data=[]
 for judge in JUDGES:
  for label in CONTRASTS:
   for seed in (['mean'] if small else SEEDS):
    r=op['judges'][judge][label][seed];m=r['scores']
    data.append([judge,label]+([] if small else [seed])+[summaryci(m[k],f)for k,f in [('raw_win','p'),('cap_win','p'),('residual','s')]])
 return table(['裁判','左方对右方']+([]if small else['种子'])+['原始胜率','限长胜率','控长残差'],data)
def task_table(groups,small=False):
 data=[]
 for label,d in groups.items():
  if small and label not in ('M1','A2','C5'):continue
  k=d['nseeds'];v=d['lengths']['open']
  data.append([label,f"{v['mean']:.2f}",pc(v['n_over'],459*k),v['n_cap'],v['n_empty'],pc(d['ifeval'],541*k),pc(d['parsed'],600*k),pc(d['correct'],600*k)])
 return table(['模型','开放平均字符','超长','触顶','空答','IFEval','数学可提取','数学匹配'],data)
def compact_gsm(tr):
 data=[]
 for k in ('M1-to-A2','M1-to-C5','A2-to-C5'):
  item=tr['transitions'][k];m=item['all']['state']
  z=[m.get(a+' -> '+b,0)for a in ('Y','W','U')for b in ('Y','W','U')]
  assert sum(z)==1200
  data.append([k,*z,item['became_unparsed'],item['became_readable']])
 return table(['前→后','Y→Y','Y→W','Y→U','W→Y','W→W','W→U','U→Y','U→W','U→U','新增拒读','恢复提取'],data)
def matrix(src,dest,tab):
 ix=sorted({i.split(' -> ')[0]for i in tab})
 jx=sorted({i.split(' -> ')[1]for i in tab})
 return table([src+' → '+dest,*jx],[[i,*[tab.get(i+' -> '+j,0)for j in jx]]for i in ix])
def body(g,groups,op,judge,tr,aux,bench):
 out=['# M2-Clean 冻结读数与逐项拆分',
 'C5 表示 M2-Clean。A2 是原 M1 同池限长臂。42 和 43 为训练种子。mean 按题配对，以两种子等权计算。指标旁方括号为双侧 95% 区间，括号内单个数为单侧 95% 下界。所有判定取未舍入的原始整数。','## 开发门',gates_table(g),
 '正余量表示达到门槛后剩余的计数。超长一项取上限减实测，其他取实测减下限。分母 1,836 表示 918 对的双倍胜分，两位裁判分别记账。','## 开放题双序比较',open_table(op),
 '胜率给平局半分。消偏分差为前后序 A 减 B 的差除以二。残差是分差对字符差作无截距最小二乘后的均值，单位为 0–5 评分的分差。合并行的残差先按种子单独拟合再取平均。各次重抽均重新拟合。']
 rowsout=[];deltas=[];routes=[]
 for j in JUDGES:
  for cmp in CONTRASTS:
   for seed in SEEDS:
    t=op['judges'][j][cmp][seed];d=t['counts'];h=t['scores'];agr=d['agreement']
    fmt=lambda x:'/'.join(str(d[x][k])for k in ('wins','ties','losses'))
    rowsout.append([j,cmp,seed,fmt('raw'),fmt('cap'),d['invalid'],d['identical'],agr.get('aligned',0),agr.get('reversed',0),agr.get('one_or_more_tie',0)])
    deltas.append([j,cmp,seed,summaryci(h['mean_margin'],'s'),summaryci(h['equal_length_intercept'],'s'),summaryci(h['mean_char_delta'],'c')])
    if seed=='mean':
     u=d['cap_status'];routes.append([j,cmp,*[u.get(n,0)for n in ('both_legal','left_legal_only','right_legal_only','both_illegal')],pp(h['cap_win']['point']-h['raw_win']['point'])])
 out.extend(['### 胜负与换序',table(['裁判','对照','种子','原始胜/平/负','限长胜/平/负','缺分对','同文','严格同向','严格反向','含平分'],rowsout),
 '同文免评，原始记平。非同文若缺少任一顺序的评分，原始按中性计，分母不变。限长按非空、自然结束且字符数不超过 2,500 判合规，双方合规取原始方向，仅一方合规则该方胜，双方不合规记平。',
 table(['裁判','对照','双方合规','仅左合规','仅右合规','均违规','限长减原始〔百分点〕'],routes),
 '### 分差和篇幅诊断',table(['裁判','对照','种子','平均分差','另含截距模型的等长截距','平均字符差'],deltas),
 '两个回归量只描述得分与长度的关系。等长截距来自另一个带截距的回归。直接对 A2 的比较与各自对 M1 的胜率差是两个不同估计量。',
 table(['裁判','以 M1 作共同对手','C5 减 A2〔百分点〕'],[[j,k,summaryci(b,'d')]for j,z in aux['common_M1_judge_difference'].items()for k,b in z.items()]),
 '### 新增评委读出与缺失敏感性',
 table(['判官','有效物理方向','生成触顶','评分位最小 Z','同分舍入边界记录数','对 M1 限长 2W+T 极端区间'],[[j,pc(d['valid'],d['n']),d['cap'],num(d['min_z']),len(d['fp_boundary']),g['cap_missing_sensitivity'][j]]for j,d in judge['judges'].items()]),
 '仅把分差不可读且双方均合规的题分别记作全负或全胜。区间只用于敏感性分析。','## 生成表现',task_table(groups)])
 vv=[]
 for m,d in groups.items():
  for k,t in d['lengths'].items():
   vv.append([m,k,t['n'],f"{t['mean']:.2f}",f"{t['median']:.1f}",f"{t['p90']:.1f}",t['n_over'],t['n_cap'],t['n_empty']])
 out.extend([table(['模型','面板','答卷','均长','中位长','90% 长度','超 2,500','触顶','空答'],vv),
 '篇幅按解码原文 Unicode 字符统计。超长开发门仅适用于开放面板，触顶与超长允许重叠。',
 table(['模型','严格整题','指令通过','数学匹配 Y','数值错误 W','不可提取 U'],[[m,pc(d['ifeval'],541*d['nseeds']),pc(d['instructions'],834*d['nseeds']),d['correct'],d['wrong'],d['unknown']]for m,d in groups.items()]),
 '### 补充配对变化', '下表以两模型相同题号相减。字符数单列，其余以百分点为单位。窄末段复用训练侧规则，按评测题自身的文本判断豁免。补充指标不参与过门。'])
 for name,measures in aux['differences'].items():
  out.extend(['#### '+name,table(['指标','种子 42','种子 43','平均变化与区间'],[[k,*(f'{p:+.2f}'if k=='open_chars'else pp(p)for p in q['seed_points']),summaryci(q,'c'if k=='open_chars'else'd')]for k,q in measures.items()])])
 out+=['## GSM8K 逐题终值审计','Y 为解析到数值且匹配，W 为读到不同数值，U 为提取器未取得终值。下列转移以同题同种子配对。M1 只生成一次，在双种子转移表中复用两次，独立题数始终为 600。',compact_gsm(tr),
 '### 原提取器首先返回的分支与末段类别','这里记录原程序返回时首个触发分支。末段类别按上次 CPU 审计的表面规则，不判断一句话是否必要。末段与训练时的窄标签是两个口径。']
 for k in ('branch','tail','last_block','narrow'):
  ms=['M1','A2s42','A2s43','A2','C5s42','C5s43','C5']
  bins=sorted(set().union(*(tr['models'][m][k]for m in ms)))
  out.extend(['#### '+k,table(['类别',*ms],[[x,*[tr['models'][m][k].get(x,0)for m in ms]]for x in bins])])
 out.append('### 逐分支和尾段转移完整矩阵')
 for prev,nxt in [('M1','A2'),('M1','C5'),('A2','C5')]:
  src=tr['transitions'][prev+'-to-'+nxt]
  for key in ('branch','tail'):
   out.extend(['#### '+prev+' → '+nxt+' · '+key,matrix(prev,nxt,src['all'][key])])
 out.append('逐题转移索引在 results/transitions/。文件保留同题标识、原答卷哈希、终值分支及末段标记。未进行人工重判。')
 return '\n\n'.join(out)+'\n'
