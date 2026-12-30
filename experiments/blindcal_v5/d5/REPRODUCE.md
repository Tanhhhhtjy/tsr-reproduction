# BlindCheck-Cal v5 的复核范围

本轮有两份冻结协议。D5 的 48 步只检验更新兼容性，两进程退出后不留临时权重。只有 G1 至 G3 全部满足且双卡确认归还才允许从原基座启动一次 384 步正式训练。四个开发面板和 64 对监测的 44 条判据沿用 v4r，禁止事后改题、改门或按中间步选模型。

## 可移动的 CPU 检查

工作目录为包含 d5、fit 的本轮归档根目录。以下命令只使用 Python 标准库，无需模型或 GPU。静态检查核对运行时代码、两份协议及测试回执。D5 出结果后，去掉 --static 可依据独立读回的数字逐项重判门槛、核对未测部分及借还账。

```bash
export CUDA_VISIBLE_DEVICES=""
python3 -IB d5/analysis/check_delivery.py --static
python3 -IB fit/v5/analysis/test_relay.py
if test -e D5_SUMMARY.json; then python3 -IB d5/analysis/check_delivery.py; fi
if test -e FIT_V5_SUMMARY.json; then
  python3 -IB fit/v5/analysis/check_fit.py --public-archive
  if test -e fit/v5/analysis/gatecard.json; then python3 -IB fit/v5/analysis/gatecard.py; fi
fi
```

## 本机证据与解释边界

完整工程位于 engineering/judge-blindcal-20261228。两份 freeze.json 分别固定协议与运行时。d5/analysis/check.sh 复查私有输入、CPU 夹具及目录。d5/src/verify.py 在双卡释放后逐词元核验 BF16 全词表、标记坐标、T=3 分数、双序消偏、程序真值、更新记录和门槛。Fit 仅在已获放行时才有回执。末步复核见 fit/v5/src/check_train.py、score_post.py 和 analysis/check_fit.py。私有索引校验不带 --public-archive。

人票来自永久排除的 D2 切片，正式人票、候补和监测复用 v4r 的原字节。为在增加 24 个新程序源后保留 64 对监测且维持前 64 步隔离，整源交换第 63、65 步，两个变体始终在同一步。D5 的 48 对人票排对属于集内读数。独立盲测集和 TSR 不在本次范围。CPU 合成 KL 零值仅验证数值实现，实际基座需由运行回执证明。

归档不含候选原文、标签、训练清单、模型、原始 logits、握手凭证或个体比较文本。公开归档可复核汇总数到判定的映射，无法替代本机逐词元复核。任何静态或复算命令均无权申请新租约。
