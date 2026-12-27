# A800 节点的项目内训练环境

本次环境位于本目录的 `env/`。采用系统的 Python 3.10.12 与只读的 CUDA 12.4 / PyTorch 2.5.1 运行库，额外依赖安装在本目录。冻结的训练脚本与数据解析包装位于 `src/frozen/` 与 `src/isolated_entry.py`。大文件通过服务器直连获取，入口通过 `public_env.sh` 将临时文件、编译、模型与软件缓存指向工程目录。`env-spec.json` 记录构建前的声明，实际依赖见成功安装后生成的 `logs/actual-pip-freeze.txt`。

8 卡硬件已有实测。2026-11-19 18:18（UTC+8），各 rank 使用相同种子，bf16 矩阵乘积和均为 4275.62890625，八卡 NCCL 求和均为 34205.03125，退出码 0。首次命令及 GPU UUID 见 `logs/attempts/eight-gpu-witness-2026-11-19T18_18_28.648368+08_00.json`，逐 rank 输出见 `logs/eight-gpu-witness.log`。该次硬件验证发生在训练依赖安装完成前。训练与推理环境是否通过，分别以实际入口的退出记录及 `smoke/PASSED.json` 为准。

从工程根目录运行下面的硬件验证。入口在分配 GPU 前检查 8 卡的 UUID、显存、利用率和计算进程。遇到冲突将实际状态写入 logs/ 并退出。

```bash
cd /mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119
source rebuild/src/public_env.sh
"$rb/env/bin/python" -I -B "$rb/src/run_chain.py" witness
```

训练与生成测试使用同一解释器与独立的 `smoke/` 数据和模型目录。一小步 SFT、80 个真实 qa1 提示 × 7 候选的生成与自评、官方 D1 构造以及一小步 DPO 分开返回退出码。底座和 5 个数据文件在启动前做全量 SHA-256 核验。

```bash
cd /mnt/kcl/tjy/projects/tsr/engineering/judge-stage1-20261119
source rebuild/src/public_env.sh
"$rb/env/bin/python" -I -B "$rb/src/run_chain.py" smoke
```

正式训练使用 `run_chain.py full`。各阶段的科学超参来自归档的四份 YAML。为适配 40 GB 卡，训练用 ZeRO-3，单卡 microbatch 1、累积 4，八卡全局 batch 32。正式链由 Transformers 4.46.3 的 DefaultFlowCallback 在每段最后一步保存模型与 optimizer；save_steps 设为超过整段步数，避开中途重复写盘，原 run 的逐阶段回收操作未接入。单机的公开下载由 `src/direct_weights.py`、`src/fetch_locked.py` 与 `src/public_wheel.py` 保留版本和哈希证据；已校验的 wheel 由 `src/finish_env.sh` 在本环境安装。外部盲评使用独立的官方 API 配置与指定的 SOCKS 通道。

### 实际入口排障

八卡 SFT 第一次到达原生对齐包的 HumanEval 加载时，包装器对 `name` 的形参与数据集配置重名；改为按原 API 接收静态数据集路径。第二次进入多进程预处理时，NFS 上的临时 socket 路径超出 Linux 长度限制。临时目录缩短至工程根目录 `t/`，数据 worker 使用 Linux 抽象命名空间，避免 NFS unlink 产生临时文件残留。随后实际模板渲染发现继承的 Jinja2 3.0.3 无法满足 Transformers 要求，项目内补齐 PR #1 固定的 3.1.6。详细失败栈及每次退出码分别见 `smoke/logs/M0.log`、`smoke/logs/attempts/` 和 `logs/jinja-runtime.log`。第四次八卡运行已按原生 trainer 执行 1 个 SFT 优化器步，实际全局 batch 32、可训练参数 8,030,261,248；完整 smoke 还包括 vLLM 与 DPO。

vLLM 0.6.4.post1 默认把 CUDA_VISIBLE_DEVICES 的内容转成整数以读取 NVML 硬件信息，第一轮生成预检因此在八个进程初始化时退出。推理入口按当前 CUDA UUID 调用 NVML 查询 index，限定单卡 worker 的逻辑设备只能为 0。CUDA_VISIBLE_DEVICES 仍是刚检查的物理 UUID。修改限于当前进程的设备信息读取，归档生成函数、采样参数和分片种子沿用原值。逐进程 UUID 与 NVML index 均写入生成日志。

80 个 smoke 提示生成了 560 条回答和 560 条 T=0 评语。一优化步的 M0 产生 32 条合法评分，官方 D1 规则保留 0 对，原始报告在 `smoke/data/iter0/D1/stats.json`。为验证 DPO 优化器，从旧 S300 的 128 个固定开发行提取原始 current/past 记录，并用同一官方 D1 脚本在硬上限与严格分差下得到 114 对，最小分差 1、chosen 最长 2,455 字符。数据绑定在 `smoke/engineering-only-old-S300/binding.json`。这批数据只交给独立 smoke 权重的单步训练。正式链只从 `run/data/iter0/D1` 等本次重建路径取数，若某一正式 D1/D2 没有有效对，运行入口报错。
