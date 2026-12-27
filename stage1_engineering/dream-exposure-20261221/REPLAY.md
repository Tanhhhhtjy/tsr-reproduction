# 复查入口与数据边界

2026 年 12 月 21 日。工程目录为 `engineering/dream-exposure-20261221`。资料是同协议重建的 Llama 3.1 8B 旧训练和已揭晓的开发审读，权重及人选都没有重新调用。只需原 CPU Python 环境、旧档目录及原权限。原始回答与题面在原项目内受控读取，用于哈希、词元、行序与长度比对。没有把原文复制到本次表格和页面。未读取保护测量、未发外部请求。结果文件均采用字节相等检查，已有文件不覆盖。

在项目根执行默认核验。它检查本轮指纹、数据绑定和发布清单，后两种命令只供有需要的复算。已经按阶段逐一运行了所有脚本，不需另跑一遍训练或模型测量。

```bash
cd engineering/dream-exposure-20261221
bash src/check.sh
# 仅在需用第二套算法复算时
bash src/check.sh verify
# 需从原档完成全部推导时
bash src/check.sh all
```

脚本用相对路径指向[原环境](../judge-stage1-20261119/rebuild/ENVIRONMENT.md)，空白 CUDA 可见列表，离线模式，Python 隔离执行，关闭字节码写入。调度核验只在整数索引上用 CPU DataLoader。数据处理只导入已核对摘要的本地文本筛选函数，不调用生成器。终态检查会逐字节核验大量原件，耗时取决于共享存储。全部路径需在项目根下保持原布局，部分历史来源含原绝对路径。

|证据|主程序与首次成功回执|第二套算法与结果|
|---|---|---|
|迭代 1 清单、顺序、123 步|[schedule](src/schedule.py) · [行序](checks/sealed.json) · [执行](logs/schedule.log) · [before](src/before.py) · [记录](logs/before.log)|[整数重放、事件标量和布尔枚举](src/replay_order.py) · [结果](checks/independent-order.json)|
|同题候选的逐词元概率和分解|[comparisons](src/comparisons.py) · [执行](logs/comparisons.log) · [contrast](src/contrast.py) · [执行](logs/contrast.log)|[用目标打分和归一化常数重算](src/verify_contrasts.py) · [结果](checks/independent-comparisons.json)|
|前一轮两张清单，来源与同题净差|[round_zero](src/round_zero.py) · [执行](logs/earlier.log) · [shared_order](src/shared_order.py) · [执行](logs/prior-order.log) · [shared](src/shared.py) · [执行](logs/shared.log)|[原评语再解析、独立枚举和行序](src/verify_prior.py) · [结果](checks/independent-prior.json)|
|没有凑成完整更新的一批|[tail](src/tail.py) · [执行](logs/tail-resolved.log)|[独立解析和牛顿恒等式](src/verify_tail.py) · [结果](checks/independent-tail.json)|
|最少有多少符号违反单一长短偏好|[length_bound](src/length_bound.py) · [执行](logs/bounds.log)|[从原训练句长逐步枚举](src/verify_lengths.py) · [结果](checks/independent-length-bound.json)|
|按步核对题文历史与错向|[link](src/link.py) · [执行](logs/links.log)|[倒排索引及原保存的对数概率](src/verify_links.py) · [结果](checks/independent-links.json)|
|有直接比较票的同题备选|[explicit](src/explicit.py) · [执行](logs/explicit.log)|[原匿名票按内容指纹定向](src/verify_explicit.py) · [结果](checks/independent-explicit.json)|
|离线图解与发布检查|[图解源码](src/figure.py) · [文档结构和数据核对](logs/figure.log) · [发布检查](src/seal.py)|[摘要](summary.json) · [指纹](SHA256SUMS)|

复算是同一工程会话中的不同算法，没有另派独立研究者。图解只有 HTML、CSS 和本地链接，按数据逐项校验结构和数字。未使用浏览器截图验收。

## 两处技术修正和一次早期运行失败

- [原始尾部脚本断言](logs/tail.log)误以为获选正例一定非空，源程序只检查去空白后文本不同与长度上限。[核对](checks/tail-assertion.json)发现前一轮三个纯空 H、七个纯空 R，后一轮零个纯空 H、四个纯空 R。修正前源码 SHA-256 为 `badd556c66c01018c20c71aec45ed4ae8a6729764fee7794cae0a3531462aa39`。只修正程序校验前提，所有空稿保留在槽数和原配对中。非空、长度合规稿数允许为零。独立程序另查全部 114,618 个原生成槽。
- [第一次链接复核](logs/independent-links.log)按整数检索原回执的字符串标识，因键类型不符停在 4250。修正前源码 SHA-256 为 `c9f7aa571eec3fcebe6cbd5ec41f7cfd46d544d6caf2a825a6abf0a0ba17fb2b`。仅改为用原字符串键。[复核](logs/independent-links-resolved.log)通过。主计算与分母不变。
- 旧训练的 Mf0 有一次失败尝试和随后成功的 131 步，两份早期事件没有拼接。见[来源及步骤](checks/earlier.json)。这不是本轮新运行。

## 如何查到数字

- [位置表](checks/schedule.json)中 i 是 5,000 个原行的零起下标，j 是筛选后 D1 的零起行号，position 为重建的全局顺序。step 从 1 开始，空值表示没有进入完整步。rank 为进程号。每步只有主进程可用于局部奖赏方向的推算。
- [逐步表](checks/prestep-rows.json)中 k 是四条正移总数，h 和 r 是局部平均相对奖赏，loss 是全局均值。平均量不回填给单一例子。[汇总](checks/prestep.json)中的 both_below 专指 R 比 H 更低且两者都低于零。[早轮汇总](checks/earlier.json)相同条件名为 both_down_r_more。
- [落选稿表](checks/peers.json)中 live 是逐词元自然对数概率平均，正文纳入首个 EOS，unscaled 取同段总和，body 仅正文平均，full 按原训练全长相加。候选边界由原词元重新检查，不改动答案。两票都认可记 YY，均不认可记 NN，其余归入未决。不会把未决等同于差稿。
- [分解表](checks/contrast-rows.json)的 D 是 H 相对 R 的变化，S 是 H 相对同题 U 均值的变化，T 为 D−S。direct 用另一批的 U 与本批 R 直接相减，batch 是两批的 H 变化差。T = direct + batch。[有直比的 A](checks/explicit.json)在原稿中按同一正文与槽核对，不等于该题所有 U。
- [尾部变化](checks/tail-rows.json)中 assigned 只指进入完整更新组。before 和 after 是各七份生成的计数，over 为超长，total 为总字符，size 为非空合规去重数，at_least 另要求原有效分、至少达到原 H 得分且去除同文 R。哈希键只用于身份一致性，不用于推断文本质量。

## 发布核对

首次写出发布日志时，外层管道抢先建立了一个零字节的日志，触发了日志必须非空的保护检查。保留了 `logs/first-release.log`。随后把标准输出先写到日志子目录之外，成功后再以 `logs/release.log` 保存，脚本与科学结果没有变化。共比对 925 项输入与代码指纹、169 处内部链接，其中包括离线图解。运行 `bash src/check.sh` 即可直接检查封存包，避免把新的输出重定向到本包内。
