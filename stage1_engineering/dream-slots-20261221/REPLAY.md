# 同一抽样编号的离线复查

只用旧 OASST1 开发档案，不运行模型，外部网络和 GPU 均不需要。项目根下运行第一条即可查供复算的摘要及数据版本。第二条是需要复查算法时才做的 CPU 全量复算，脚本要求已存文件逐字节匹配。统计和程序在同一工程会话内分别实现，无新审者。

```bash
cd engineering/dream-slots-20261221
bash src/check.sh check
bash src/check.sh replay
```

## 文件对应

|要核对的内容|脚本|留存|
|---|---|---|
|原始输入、采样种子、输出指纹、顺序与安全撤出|[数据绑定](src/bind.py)|[源文件指纹](checks/binding.json)、[按题七个位置](checks/paired-slots.json)|
|共同合法和对方超长的位置、按题共同覆盖|[可行范围](src/count.py)|[题级数据](checks/slots.json)、[统计](checks/counts.json)|
|首个位置、合规顺延、评分选择、实际机会|[未知票逐一枚举](src/first.py)|[每种规模](checks/first-rows.json)、[分层结果](checks/first.json)|
|共同位置及前缀的不同算法|[用集合、组合及整数卷积核算](src/verify.py)|[核验](checks/independent.json)|
|只交首选时，评分何时已经固定|[按档案前缀截停](src/early.py)|[按题](checks/early-rows.json)、[请求量](checks/early.json)|
|逐份核对原始推理和评语的长度|[由原获选稿位置反推](src/verify_early.py)|[输入与输出词元账](checks/early-independent.json)|
|图表与数字|[图表](src/view.py)|[离线图](index.html)、[图表检查](checks/chart.json)|

原始 6,720 次生成由前次工作完成。这里只用 459 根的 6,426 份输出摘要，取旧安全账的整题撤出，不输出题面、回答或审读正文。以原始采样种子、格式化输入指纹和输入编码比对同题对应位置。原先合规的 5,592 份回答没有同标识重复。已审的 2,942 份里 601 双认可、2,213 双否、128 分歧或未决。另一撤出题的 4 份票不计。首次绑定时保留标记的正则多转义了一次，[原断言](logs/bind.log)拒绝生成报表。已按原代码修复，[复查](logs/binding.log)核对全部位置，未改任何输入及已存投票。

每道题、每侧一个明确命中即可确认至少一份合格。没有命中而仍有合规稿未审，允许整侧有或无命中。确定共同位置集合后，重新选择最高档第一份，是否合格也按已有票或未知处理。联合事件要求同一稿的状态不变。跨两侧的可行极值可相减，依据是已核对没有共享的未知文本。比例的上下界反映缺票。分层重抽样对题目变化计量，不是把未读稿作为随机缺失。各层用离散差的概率多项式作整数卷积，检验重抽的两个端点。

[事后研究范围](../../analysis/dream-slots-20261221/DECISION.md)、[缺票算法](../../analysis/dream-slots-20261221/CHECKS.md)、[补充的首份与七稿](../../analysis/dream-slots-20261221/FIRST.md)、[请求计算](../../analysis/dream-slots-20261221/COST.md)。全部保留旧协议和原始研究的 `NO_DEMONSTRATED_GAIN_REVIEW_LABELS`，不给未知结果补票。
