# 只读复算和来源

本次工程根目录为 `engineering/dream-claim-20261221`。这里的相对路径以该目录为准。复查既有结论先用下列 CPU 入口，不调用推理驱动。重放程序要求同一工作台保留原档；单稿原文、票、密集输出和模型不放到公开包。

```bash
export CUDA_VISIBLE_DEVICES="" PYTHONDONTWRITEBYTECODE=1 TOKENIZERS_PARALLELISM=false
export HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
py=../judge-stage1-20261119/rebuild/env/bin/python
"$py" -IB src/verify_archives.py
"$py" -IB src/verify_past.py
"$py" -IB src/independent.py
sha256sum --check --quiet SHA256SUMS
```

三个入口在原回执存在时比对字节，不覆盖。最后一条只在终版清单生成后可用。前两项为历史分账与同预算枚举，第三项载入已经完成的单稿原始数组，用词表和数值复原首选与所有位置，再检查动作、题级统计和出口。没有给同一模型重发请求。独立是算法实现独立，代码与运行均由兼任工程的同一会话完成。静态图可直接开 [index.html](index.html)，无外链脚本；做了 HTML 标签及选项映射检查，未做浏览器截图测试。

## 命令、证据和边界

|工作|已用入口（均为上述环境的 Python，加 `-IBu`）|对应回执|
|---|---|---|
|题与原稿、模型和安全清单|[prepare.py](src/prepare.py)|[题稿摘要](checks/binding.json)、[模型版本](checks/assets.json)、[绑定日志](logs/binding.log)|
|允许的原文引用、独立模板核对、封存|[spans.py](src/spans.py)、[preflight.py](src/preflight.py)、[lock.py](src/lock.py)|[索引](inputs/index.json)、[预检](checks/preflight.json)、[冻结](freeze.json)、[清单](protocol.json)|
|单次租约和条件运行|[drive.py](src/drive.py)，子进程为 [worker.py](src/worker.py)，参数 `read`，内嵌 [check_controls.py](src/check_controls.py)|[进度](logs/progress.jsonl)、[资源](resource-ledger.json)，具体完整 UUID、命令与进程号在租约里。等待时不计卡时。驱动有文件锁、二次空闲检查和重复执行保护|
|封存后读数|[score.py](src/score.py)、[independent.py](src/independent.py)、[mechanism.py](src/mechanism.py)|[主结果](summary.json)、[独立核验](checks/independent.json)、[解释项](checks/decomposition.json)|
|同题两侧能否构对|[opportunity.py](src/opportunity.py)、[pool.py](src/pool.py)、[verify_archives.py](src/verify_archives.py)|[上界](checks/opportunity.json)、[缺失范围](checks/pool.json)、[独立解法](checks/archive-verification.json)|
|原训练数据去掉旧代、等机会比较|[past.py](src/past.py)、[fixed_seven.py](src/fixed_seven.py)、[verify_past.py](src/verify_past.py)|[行级摘要](checks/past.json)、[整数枚举](checks/fixed-seven.json)、[无压缩复核](checks/past-verification.json)|
|图表|[visual.py](src/visual.py)|[结构检查](logs/visual.log)|

- 预先固定的 [项目决定](../../analysis/dream-claim-20261221/DECISION.md)与[原提议](../../analysis/dream-peer-20261218/NEXT.md)仅对应单稿测试。其他脚本是分开登记的旧档案计数，不作为改单稿判据的依据。
- 旧 M1 权重分片复用[上一轮签名](../dream-disagreement-20261216/checks/assets.json)，逐个核对长度及文件系统纳秒时间戳，配置及词表再核 SHA-256。未为同一分片反复读取十余 GB。单稿首词一律取原词表唯一最高项，归一化两类概率只作解释；保存格式为 16 位无符号整数，逐位保留 BF16。独立检查器不导入原判分工具。
- 32 个对照方向采用 16 个独立小场景。开发上的 124 个题来自另一批特选审读资料。前选题的 459 道是不同材料。真实 D1 的 5,000 个输入行来自训练档案。这些母体不可合并。质量票的 Y 表示获认可，单稿首词的 Yes 表示**提出质疑**，两个记号含义相反。
- 修正记录保留在 [模板检查](logs/preflight-newline.log)、[联表检查](logs/pool.log)、[未决码检查](logs/verify-archives.log)。分别对应独立模板校验多写换行、把评语摘要错当答案摘要、把旧档问号误当未审。修复的是 CPU 复查器，没有改变冻结提示、题文、历史票或触发科学重试。


## 设备冲突的处理

北京时间 12 月 21 日 12:06:48，在 GPU 0 空闲检查通过后开始装载。12:08:13 出现外来进程，监控随即只释放本组进程，用时计入 85.8084 秒。首次进程没有完成模型搬运，没有出现装载完成标记，没有模型结果、控制题重复记录、题号进度或评分。原始 [租约](run/1797826008057822155-read-lease.json)、[终止日志](logs/launch.log)、[现场快照](checks/interruption-1.json) 保留。

接续采用一次性的 [空闲核验入口](src/resume_idle.py)，调用同一份已冻结的租约及推理函数，只在先前租约均因外来占用、且没有执行过任何判断时开放。在原有二次快照前增加 120 秒持续空闲观察，避免撞上同机其他任务换批次。计时包含失败尝试，不包含未租用时等候。原上限、控制题、正文、顺序、权重和科学门不变。

## 封存后归因和审读预算

以下均为 CPU，只用上述只读环境。前三项只查旧档和刚刚封存的数字。后两项只作预算、题文摘要和撤出交集核对，不抽样、不生成送审文件。

|入口|证据与用途|
|---|---|
|[control_path.py](src/control_path.py)|[对照题引文轨迹](checks/control-path.json)，验证照抄能否产生同样命中|
|[budget.py](src/budget.py)|[历史词元用量](checks/token-accounting.json)，原 16 个分片摘要与调用顺序|
|[contrast_inventory.py](src/contrast_inventory.py)|[两层旧票与替代反例交集](checks/contrast-inventory.json)，按题和答案字节核对|
|[design_budget.py](src/design_budget.py)|[绝对差和审读量](checks/design-budget.json)，逐题与矩阵复查，超几何整数求和与 SciPy 交叉核验|
|[availability.py](src/availability.py)|[既有安全限制及暴露交集](checks/availability.json)，仅给可用题数上限|
|[close.py](src/close.py)|最终复核文件 `checks/verify-final.json`，协议、独立回执、摘要、路由、链接与终态进度|

最后一项在本轮封存时生成。终态复查优先直接核对 SHA256SUMS，若重算单项，不要用覆盖式重定向改写日志。

- 首次收尾检查遇到说明页指向尚未生成的核验回执，改成文件名后重查所有链接。见[初次日志](logs/close.log)。未改动协议或读数。
