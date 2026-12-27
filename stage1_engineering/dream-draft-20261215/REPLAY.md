# 复算说明

在本目录内用已封存回执即可核对，命令不会加载生成权重、再次推理或读入其他评测集。统计脚本已有目标文件时比较值，相异即报错。校验清单不含盲号密钥、进程锁或可再建的缓存。

```bash
sha256sum --quiet -c SHA256SUMS
bash src/recheck.sh
sha256sum --quiet -c SHA256SUMS
```

### 本次实际执行

使用重建环境的 env/bin/python，均以 -IB 启动。CPU 步骤对 CUDA 隐藏所有卡。工作目录为本目录。

1. 先在此前两次答卷诊断目录中各执行 sha256sum --quiet -c SHA256SUMS。src/intake.py select 按旧筛查、双审和题干哈希取样。src/intake.py assets 重验 10 个 Mf1 文件。src/freeze.py 同时绑定协议、指令、任务、词元、运行时及审阅手册。输入检查和冻结见 logs/。
2. 设备列表保存在 checks/devices.csv 和 checks/busy.csv。唯一一次生成由 ../judge-stage1-20261119/rebuild/env/bin/python -IBu src/drive.py gen 在独立进程组启动，实际命令、两次空闲复核后的 UUID、起止和进程状态在 resource-ledger.json 与 run/。原 vLLM 0.6.4.post1 的 NVML 查询沿用前一轮对单卡完整 UUID 的物理索引映射。原模型、采样实现与系统提示未改。
3. src/blind.py 封存两组盲审材料，src/check_outputs.py 从 D1/D2 和原始词元复核。src/reader.py 的用法见 review/HOW.md。审者交付摘要在 logs/returns.txt。独立进度统计只读票数，最后全部交付后才运行 src/measure.py。
4. src/independent.py 无需读取匿名密钥或关联表，按题文和答卷逐字关联双份审读。自举区间另以多项分布逐项列举交叉检查。src/detail.py 仅作描述，未改变入选标准。src/tables.py 从已核验数据输出表格，最后检查见 logs/recheck.log。
