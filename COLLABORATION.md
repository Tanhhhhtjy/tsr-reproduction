# 下一步并行探索与分支协作指南

结合前期实验闭环与复盘结论（详见 [`docs/ADVISOR_REPORT_20261227.md`](docs/ADVISOR_REPORT_20261227.md) 与根目录 [`STATUS.md`](STATUS.md)），团队三位同学基于本仓库最新 `main` 基线按“一人一分支”并行推进，先各自验证单点突破，走通后再合并回 `main` 开展多轮自奖励迭代实验：

| 研究方向 | 负责人 | 独立开发分支 | 核心目标与起点材料 |
| :--- | :--- | :--- | :--- |
| **自评判官改进** | `tjy` | `exp/judge-tjy` | 解决自评满分扎堆造成的同分漏选，挑准候选池内现成好回答，并防止判官在迭代中对自产回答普遍打高分；已随仓附带 `14B` 的 PairCal、ScoreCal 与 BlindCheck-Cal v4r 三套终态 LoRA（见 [`weights_archive/WEIGHTS_MANIFEST.md`](weights_archive/WEIGHTS_MANIFEST.md)）。 |
| **未来侧正例探索** | `tzd` | `exp/future-tzd` | 在不激增超长废稿的前提下真正提高候选池质量上限（重点突破常规多次采样仍答不好的难题），可参考 [Dream-RSI](https://arxiv.org/abs/2609.14858) 利用迭代历史构建回放环境筛选探索策略等思路；实验报告与分析归档见 `analysis/` 与 `stage1_engineering/`。 |
| **过去侧负例与训练改进** | `lcc` | `exp/past-lcc` | 解决直接搬用旧代回答主要在替满分平局凑数且混入代际文风差与篇幅偏差的问题，探索更干净的负例构造与不受结束符后词元干扰的偏好训练方式；训练脚本见 `tsr/`、`scripts/` 及 `stage1_engineering/`。 |

## 快速开始与分支切换

```bash
git clone https://github.com/Tanhhhhtjy/tsr-reproduction.git
cd tsr-reproduction

# 切换到各自负责的开发分支开展实验与代码提交
git checkout exp/judge-tjy   # tjy
git checkout exp/future-tzd  # tzd
git checkout exp/past-lcc    # lcc
```

- **权重获取**：`weights_archive/` 内已直接提供三套 `< 100 MB` 的 `14B` 判官终态 LoRA；如需使用 `8B` 重建链各阶段全参权重（`M0 / Mf0 / M1 / Mf1 / M2`）或 `14B` 基座权重，请查阅 [`weights_archive/WEIGHTS_MANIFEST.md`](weights_archive/WEIGHTS_MANIFEST.md) 中的集群路径，跨机器获取直接联系 `tjy`。
- **提交注意**：请勿将超过 `50 MB` 的新建大权重、大体积中间缓存（`.safetensors` / `.pt` / 大型 `.jsonl`）或受保护盲测原始题目直接 `git add` 进分支；日常提交实验脚本、配置、复算代码与实验结果报告，通过提交记录与 Pull Request 同步进展。


## 判官分支的复核入口

[BlindCheck-Cal v4r 末步权重](weights_archive/qwen25-14b-blindcal-v4r-step384/README.md)与[开发结果](experiments/blindcal_v4r/FIT_V4R_REPORT.md)使用相同配置。D0 至 D5 与各版离线复核代码见 [BlindCheck-Cal 路线索引](experiments/BLINDCAL.md)。本次单独批准收录 50,357,488 字节的终态适配器。训练快照、推理原始张量和受保护题包继续留在本地。
