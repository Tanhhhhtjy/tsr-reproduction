# 证据与复算

工作目录为 engineering/dream-check-20261215。模型、脚本、每次设备租约与输入均有哈希。原计划和补充计划分目录保存，后者在 cap/。下列命令只在 CPU 上核查，读取内容后比对已写入的结果。没有再运行模型。

```bash
sha256sum --quiet -c SHA256SUMS
bash src/replay.sh
sha256sum --quiet -c SHA256SUMS
```

第一步的模型调用由重建环境解释器执行 src/drive.py notes。src/pack.py audit 创建检查项盲包。原模型参数由前次 Mf1 逐文件 SHA 与大小、修改时间和重建清单联合确认。src/freeze.py 封存入组与布局。原协议 SHA-256 为 f0b233a542e1598dcacec1ca6fb68cfa731d9c581c27b42db1845e7504238ea5。GPU 从本机 A800 选择，连续两次确认闲置，以完整 UUID 绑定，监控重试与暂停，确认有外来进程立即释放。原始数值与令牌核对见 checks/notes-tokens.json。

触顶现象及个别例子已知后，在首次汇合任何盲票及启动第二步生成前执行 cap/src/freeze_cap.py，封存补充协议 185b5f985d5fa6cbaaadd9741a9ff6ff4f9eaab31e5cda682f6ebab5a6a0a3e6。补充计划只改变触顶建议是否传入。各临时审者按 audit/HOW.md 或 review/HOW.md 独立读取专属包。分别将异步审读回传值写入对应 logs/*-returns.txt，不按结果重审。

四份检查项裁定封存后，独立进程执行 bash src/run_answers.sh。先校验票据，只使用安全否决，自动生成原计划回答、制备盲包并核验令牌。随后补充计划复用原材料，逐一绑定未触顶时的同一回答，仅对输入有变化的方向生成并组包。设备命令及租用信息在 resource-ledger.json、cap/resource-ledger.json，合并账本在 checks/combined-ledger.json。运行日志含命令输出及退出码，时间为 UTC。

两次最终回答评价所用审者均与第一阶段分离。src/measure.py 用匿名映射汇总，src/verify.py 直接按题文及原始正文重建，独立对照交付哈希、配对结论和两套计算的区间。后者对每题改善、持平和变差的经验联合分布做多项式直接求和，前者逐题卷积。src/explain.py 计算事后归因，不改变原判据。原始文本和审阅理由限项目内部使用，密钥、GPU 运行时临时文件和锁不纳入校验清单。

### 延伸核对

trace/ 仅使用已封存文本，不读取新开发或评测数据，不运行任何生成。检查项和答卷的双审得到 578 票，随后的错误追踪有另外 152 票。两部分分账。追踪复核的第一实现用私有映射，第二实现逐字核对全部输入并还原答卷前后位置。命令如下。

```bash
python3 -IB trace/src/join.py
python3 -IB trace/src/verify.py
python3 -IB trace/src/tables.py
```

追踪核验通过后用 python3 -IB trace/src/consequences.py 和 python3 -IB trace/src/tables.py 对照整题合格率、还原分解表。两项均只读历史答卷，重复执行检查目标内容一致。
