# 下一步并行探索与分支协作指南

结合前期实验闭环与复盘结论（详见 [`docs/ADVISOR_REPORT_20261227.md`](docs/ADVISOR_REPORT_20261227.md) 与根目录 [`STATUS.md`](STATUS.md)），团队三位同学基于本仓库最新 `main` 基线按“一人一分支”并行推进，先各自验证单点突破，走通后再合并回 `main` 开展多轮自奖励迭代实验：

| 研究方向 | 负责人 | 独立开发分支 | 核心目标与起点材料 |
| :--- | :--- | :--- | :--- |
| **自评判官改进** | `tjy` | `exp/judge-tjy` | 解决自评满分扎堆造成的同分漏选，挑准候选池内现成好回答，并防止判官在迭代中对自产回答普遍打高分；已随仓附带 `14B` 并排校准与单候选核对两套终态 LoRA（见 [`weights_archive/WEIGHTS_MANIFEST.md`](weights_archive/WEIGHTS_MANIFEST.md)）。 |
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

- **权重与 `459` 题评测包获取**：`weights_archive/` 内已直接提供两套 `< 100 MB` 的 `14B` 判官终态 LoRA；`Llama-3.1-8B` 的 **`M1`、`Mf1` 全参权重**以及 **`459` 道新题评测集与 `5,884` 张隔离盲审票**已打包上传至本仓库 GitHub Releases，直接运行 `python3 scripts/download_future_resources.py --out ./future_resources --auto-download-base modelscope`（仅下载评测数据加 `--only-data`）即可一键下载并完成 SHA-256 逐文件校验；如需其他历史阶段权重，请查阅 [`weights_archive/WEIGHTS_MANIFEST.md`](weights_archive/WEIGHTS_MANIFEST.md) 并联系 `tjy`。
- **提交注意**：请勿将超过 `50 MB` 的新建大权重、大体积中间缓存（`.safetensors` / `.pt` / 大型 `.jsonl`）或受保护盲测原始题目直接 `git add` 进分支；日常提交实验脚本、配置、复算代码与实验结果报告，通过提交记录与 Pull Request 同步进展。
