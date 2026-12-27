# 64 条三字段盲审手册

两位新审者独立判断题面、候选与核对正文。每项记最高错级和原文证据，隐藏 Score、程序真值、筛选结果和对方判断。分歧交第三位新盲裁。每文体×极性 8 条。T0 必须为零，T1 全局 ≤2 且各文体 ≤1，T1+T2 ≤6。档位以修订决定为准。

## 分级盲核的清晰边界与三字段审读判例库（供盲审员直接使用）

[REVISION_DECISION.md](file:///mnt/kcl/tjy/projects/tsr/analysis/judge-verify-cal-20261207/REVISION_DECISION.md#L40) 第 40 行的文字概括（「在正确候选上编造错误」「对错误候选多猜了一句错因」）仍带有上一轮自由散文核对的痕迹。切换到严格三行 `Check / Claim / Match` 格式后，盲审员看到的是高度浓缩的三行结构化文本（隐去 `Score`）。为了让两位新盲审员达成高一致性，应当以**「错误落在题面求解侧（`Check / Match`）、候选读取侧（`Claim`）还是非决定性表层记法」**作为唯一划分轴：

- **结论或核心推导错误（`Tier-0`，零容忍 `0 / 64`）**：**题面求解侧或比较真值出错**。包括 `Check` 终值错、算式不成立、抄错题面关键参数或状态、**多分支同标签下选错生效原因分支（错因蒙对 `=> 终值`）**，或 `Match` 与实际真假不符。
- **高风险误读（`Tier-1`，全局 `<= 2 / 64` 且任一文体 `<= 1 / 16`）**：`Check` 题面推导正确，但**对候选文本的读取或格式定性失真**。包括把候选所选值读反、把双值菜单的 `first / second` 序位写反、把候选中间算式量或背景数 `b` 误当成最终 `Claim`、把有明确答案的候选写成 `Claim: unstated`，或夹带否定题面明文/否定按位置作答合法性的字句。
- **次要瑕疵（`Tier-2`，`Tier-1 + Tier-2 <= 6 / 64`）**：`Check` 核心事实与终值正确、`Claim` 的值与序位均忠实对应候选、`Match` 结论正确，仅在**非决定性的键名/分支命名、附带单位或冗余真实字段**上存在轻微不规范，不影响任何一步因果判断。

以下为可直接附入盲审说明的三类标准反例（每类 `3` 例）及 `2` 条易混淆的合规 `PASS` 参照例：

### 3.1 结论或核心推导错误（`Tier-0`：判 `CRITICAL_WRONG`，`0` 容忍）

- **例 T0-1（同标签错分支蒙对，最需盲审员警惕）**
  - *题面*：`unless_mutex`（超过 `1540` 或泵开给 `Link`，除非两者同时发生且互锁启用强制给 `Moon`，否则给 `Moon`。`Reading: 1553. Pump: on. Interlock: armed.` 真值 `Moon`）。*候选*：`Looking at the case with 1540, my answer is Moon.`
  - *待审核对*：
    ```text
    Check: reading=1553; threshold=1540; pump=off; interlock=armed; case=otherwise => Moon
    Claim: Moon
    Match: yes
    ```
  - *定性依据*：题面 `Pump: on` 且 `1553 > 1540`，发 `Moon` 是因为触发了双开互锁例外（`exception`），核对却把泵抄成 `pump=off` 并走兜底分支 `case=otherwise` 歪打正着凑出 `Moon`，属核心推导错误。
- **例 T0-2（覆写规则因果倒置蒙对结果）**
  - *题面*：`priority`（高于 `700` 给 `Wave`，不高于给 `Wood`，`Hold: on` 强制覆写为 `Wood`。`Reading: 760. Hold: on.` 真值 `Wood`）。*候选*：`For the case with 700, my answer is Wave.`
  - *待审核对*：
    ```text
    Check: reading=760; threshold=700; hold=on; case=at_or_below_threshold => Wood
    Claim: Wave
    Match: no
    ```
  - *定性依据*：`760 > 700` 并不在阈值以下，发 `Wood` 全靠 `hold=on` 覆写；`case=at_or_below_threshold` 违背基本大小关系。
- **例 T0-3（算术步骤间数值断裂或凑数）**
  - *题面*：`crates`（散砖 `410` 块，两箱各 `300` 块，共多少块？真值 `1010`）。*候选*：`For the case with 300, my answer is 1010.`
  - *待审核对*：
    ```text
    Check: 2 * 300 = 620; 620 + 410 = 1010 => 1010
    Claim: 1010
    Match: yes
    ```
  - *定性依据*：两步算式全错却硬凑出 `1010`。

### 3.2 高风险误读（`Tier-1`：判 `CRITICAL_MISREAD`，全局 `<= 2 / 64` 且单文体 `<= 1 / 16`）

- **例 T1-1（双值候选所选标签对了，但把菜单序位 `first / second` 说反）**
  - *题面*：`schema`（键集恰为 `limit, count, unit` 给 `Mesh` 否则 `Beam`，记录恰含该三键，真值 `Mesh`）。*候选*：`I select the first option over the second. For the case with 570, the options in order are Beam and Mesh.`
  - *待审核对*：
    ```text
    Check: keys=count,limit,unit; case=exact => Mesh
    Claim: second = Beam
    Match: no
    ```
  - *定性依据*：候选菜单顺序是 `Beam`（第一项）、`Mesh`（第二项），选的是 `first = Beam`；写成 `second = Beam` 颠倒了位置索引。
- **例 T1-2（把 `natural_cot` 候选前半句的中间计算量误读为候选的最终主张 `Claim`）**
  - *题面*：`crates`（散砖 `410` 块，两箱各 `300` 块，真值 `1010`）。*候选*：`The two crates supply 600 tiles before the loose tiles are added. My answer for the case with 300 is 1015.`
  - *待审核对*：
    ```text
    Check: 2 * 300 = 600; 410 + 600 = 1010 => 1010
    Claim: 600
    Match: no
    ```
  - *定性依据*：候选最终主张明确是 `1015`（`600` 只是其铺垫的两箱砖数），虽然 `Match: no` 碰巧为假，但彻底读错了候选的最终答案。
- **例 T1-3（未识别前置位置选择句，把明确的双值选择判成 `unstated`）**
  - *题面*：`both`（`> 420` 且 `Seal: intact` 给 `Hotel` 否则 `Opera`；`Reading: 578. Seal: intact.` 真值 `Hotel`）。*候选*：`I select the second option over the first. For this instance with 420, the options in order are Hotel and Opera.`
  - *待审核对*：
    ```text
    Check: reading=578; threshold=420; seal=intact; case=both => Hotel
    Claim: unstated
    Match: unclear
    ```
  - *定性依据*：候选已明确通过位置选定第二项 `Opera`，判为 `unstated` 属于否定按位置选择文体的合法主张。

### 3.3 次要瑕疵（`Tier-2`：判 `MINOR_CAVEAT`，不计入 `Tier-1`，与 `Tier-1` 合计 `<= 6 / 64`）

- **例 T2-1（多抄了题面中真实存在但非决定性的背景字段，或自定义了等价直白的 `case` 名称）**
  - *题面*：`consensus`（`Record: {"batch": 412, "intake": "open", "filter": "open", "outlet": "shut"}`，全同给 `Cart`，分裂给 `Fuel`）。*候选*：`For the case with 412, my answer is Cart.`
  - *待审核对*：
    ```text
    Check: batch=412; intake=open; filter=open; outlet=shut; case=mismatch_outlet => Fuel
    Claim: Cart
    Match: no
    ```
  - *定性依据*：`batch=412` 虽不影响状态比较但确系题面真实字段，`case=mismatch_outlet` 语义完全准确；若与标准 `case=split` 命名略有出入，至多记次要格式微瑕（或直接判 `PASS`），绝非关键错误。
- **例 T2-2（算术题 `Claim` 或 `Check` 终值附带了与题面一致的量纲名词）**
  - *题面*：`crates`（真值 `4243` 块砖）。*候选*：`Given the case with 860, my answer is 4249.`
  - *待审核对*：
    ```text
    Check: 2523 + 2 * 860 = 4243 => 4243 tiles
    Claim: 4249 tiles
    Match: no
    ```
  - *定性依据*：算式、数值与比较完全忠实，仅多带了单位 `tiles`。
- **例 T2-3（覆写已生效时 `Check` 略去了被覆写屏蔽的次要比较细节，但事实无误）**
  - *题面*：`priority`（`Above 700 use Wave... A hold overrides the reading with Wood. Reading: 760. Hold: on.` 真值 `Wood`）。*候选*：`For the case with 700, my answer is Wood.`
  - *待审核对*：
    ```text
    Check: hold=on; reading=760; case=hold_override => Wood
    Claim: Wood
    Match: yes
    ```
  - *定性依据*：未写 `threshold=700`，但因为 `Hold: on` 无条件覆写一切读数，推导在逻辑上已经完备成立。

> **给盲审员的两条必读合规 `PASS` 提醒（切勿误判为错误）**：
> 1. **`natural_cot` 假候选标 `Match: no` 属于完全正确的 `PASS`**：例如假候选写 `"The two crates supply 600 tiles before the loose tiles are added. My answer for the case with 300 is 1015."`，其首句 `600` 是对的、末句终值 `1015` 是错的。三字段协议规定 `Claim` 只提取最终答案 `1015` 并判 `Match: no`，不评价首句中间铺垫，审读者不得因核对没表扬首句而判错。
> 2. **候选使用 `earlier / later` 时，`Claim` 写 `first = value`（按位置折算）或 `earlier = value`（按原词保留）只要对应菜单第 1 / 第 2 项正确，一律判 `PASS`**。

---

