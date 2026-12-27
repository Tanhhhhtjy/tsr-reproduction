# 证据路径与复算

[工程报告](REPORT.md) · [主控结论](../../analysis/dream-peer-20261218/OUTCOME.md) · [清单](SHA256SUMS) · [机器核对](checks/release.json)

## 先查现成证据

工作根为本文件所在目录。上游档案必须与原相对路径同在，并保有原权限。普通核验只读现有表格和指纹即可，无需重新跑任何研究任务。

```bash
cd /mnt/kcl/tjy/projects/tsr/engineering/dream-peer-20261218
sha256sum --check --quiet SHA256SUMS
cat checks/release.json
```

需要核对外部输入绑定和本轮结果关系时，可执行 `../judge-stage1-20261119/rebuild/env/bin/python -IB src/release.py`。核对本轮档案用到的文件，不递归跑原实验。当前 [summary.json](summary.json) 只记录两个写定主项。新数据联接和解释性拆分都有自己的计算回执。入口给出各项相对路径和计数。

## 仅发生具体冲突时才重放

```bash
bash src/replay.sh
```

这是各步实际使用的 Python 命令汇编，使用原工程的 CPU 环境，Python 3.10.12、NumPy 2.0.2、SciPy 1.15.3、tokenizers 0.20.3。各步均已有输出和日志。本次结束时只检查合并入口语法、输入绑定、产物交叉关系及清单，未为签收再重跑一遍全部研究计算。文件已存在时比较新旧字节。入口强制关闭 GPU 和在线加载。没有请求外部模型、安全裁定、训练、采样或质量盲审。复算只在已授权本地进行，原文和身份映射不随报告导出。

|阶段|可复算的量|记录|
|---|---|---|
|mark，join，summary|先不读质量票标记，再按原题、回答摘要、来源和槽位联接已读结果，精确卷积和题级区间|[标记封存](checks/prejoin.json)、[联表](checks/join-receipt.json)、[汇总](summary.json)|
|attribution，order，check_new|可救回上限、实际换稿、未知第一稿两极。另立程序按原槽位及分数重建，独立算分层与同题概率|[归因](checks/attribution.json)、[顺序](checks/order.json)、[独立实现](checks/verification.json)|
|cues，cues_audit，reasons，trace，check_accounting，issues|原自评警告、双否理由与纠正、复发、现成余稿立场|[警告](checks/cues.json)、[理由](checks/reason-summary.json)、[交点](checks/trace-summary.json)、[核对](checks/secondary-verification.json)、[片段](checks/issues.json)|
|mix，enumerate_mix，hash_sensitivity|固定七次与十四次、最省票必要数、哈希读取随机性的敏感性|[边界](checks/mix-bounds.json)、[枚举与独立整数规划](checks/mix-verification.json)、[附加假设](checks/order-sensitivity.json)|
|feasibility，contrast，local_bind|已有同源成对对照可用性，独立答案的既有理由，原文位置在概率读回前固定|[选择](checks/feasibility.json)、[对应](checks/contrast.json)、[位置](checks/local-bound.json)|
|local，verify_local|已有 M1 正文目标词元对数概率的固定宽度定位，独立用前缀和计算全部窗口，复核配对、精确随机期望和换稿得失|[局部结果](checks/local.json)、[核对](checks/local-verification.json)|

`checks/codes.txt`、`trace-codes.txt`、`issues.txt`、`contrast-codes.txt`、`local-keys.txt` 是本次人工分析的输入。可以复现哈希、定位和统计，不能用代码复核分析者的语义判断。实际说明见 [CONTENT](CONTENT.md) 和 [LOCAL](LOCAL.md)。独立程序与主程序都由当前会话编写，不是第二名独立评审。交互页用 `src/ui_check.js` 在 V8 对轻量 DOM 替身测试全部 180 种整数设置、4 组预设和重置，未在浏览器实机验收外观。[记录](checks/ui.json)

## 保留的问题与修复

- [联表首次自检](logs/join-mixed-reference.txt)比较了两代同分时优先临时侧的 42 与本次只取当前侧的 44。改为用旧表中同来源的首选校验，见[联表记录](logs/join.txt)。封存的标记和票都不变。
- [独立实现的虚拟夹具](logs/test-data-tie.txt)有两稿同为最低却期望唯一。修正夹具，保留并列不标记。随后[独立复核的槽位](logs/test-score-fields.txt)使用了评判任务位置而未取生成槽，改用答案摘要连接原生成槽再排序。[核对结果](logs/check_new.txt)
- [局部定位的首次输入核对](logs/local-typo.txt)在读原位置概率前发现手抄上游清单摘要缺四位。以[旧验收原文](../../analysis/dream-history-read-20261216/OUTCOME.md)和原清单一致的完整值修复。正文定位表的摘要不变。[完整读回](logs/local.txt)
- 无科学规则修改、旧文件替换、未定票补写或新计算任务申请。
