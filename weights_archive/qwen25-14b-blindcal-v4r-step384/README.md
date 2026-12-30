# BlindCheck-Cal v4r · 第 384 步

这是 Qwen/Qwen2.5-14B-Instruct 的共享生成与自评适配器，包含 q_proj 和 v_proj 的 rank 16 增量，alpha 32。基座需另备。下例从本仓库根目录加载，环境变量 QWEN_LOCAL 要指向本机的原版 Instruct 模型。

~~~python
import os, torch
from peft import PeftModel
from transformers import AutoModelForCausalLM
base = AutoModelForCausalLM.from_pretrained(
    os.environ["QWEN_LOCAL"], torch_dtype=torch.bfloat16, device_map={"": "cuda:0"},
    attn_implementation="sdpa", local_files_only=True, trust_remote_code=False,
    use_safetensors=True,
)
model = PeftModel.from_pretrained(
    base, "weights_archive/qwen25-14b-blindcal-v4r-step384",
    is_trainable=False, local_files_only=True,
).eval().requires_grad_(False)
~~~

训练时的路径保留在原始配置中。显式传入基座即可在其他机器使用。原 receipt.json 的 README.md 对应本目录的 TRAINER_README.md，另外两个哈希直接对应同名文件。

## 自评的调用顺序

三个阶段都保持同一适配器，贪心生成。精确提示与位置见 [prompts.json](../../experiments/blindcal_v4r/d4/src/prompts.json)、[layout.py](../../experiments/blindcal_v4r/d4/src/layout.py) 和 [native.py](../../experiments/blindcal_v4r/d4/src/native.py)。

1. Q 只读题面，每题一次，最多 384 词元。仅解析最后的唯一有效 Reference 或 Focus 行。
2. 有 Reference 时，C 独立读取每份候选一次，最多 64 词元。C 看不到原题、参考值或另一答。B_obj 把两条提取结果与参考值置于两答之后，最多 128 词元。Focus 分支跳过 C，B_open 传入原始 Focus 词元，缺失时留空，最多 224 词元。两种布局都用等宽回答槽、隐藏补齐位和原物理位置。
3. 每对都按 AB 和 BA 生成。分别在自然产生的 Score A 和 Score B 数字位置，用预测该数字的原始 logits 取词元 15 到 20。令 p = softmax(logits[15:21] / 3)，u = sum(k * p[k] for k in range(6))。温度 3 仅用于读分。缺标记或错序记为缺失。在每次输入内以首项减次项得到 d，原第一答的优势为 Δ = (d_AB − d_BA) / 2，正值支持原第一答，零记平局。

[开发验收](../../experiments/blindcal_v4r/FIT_V4R_REPORT.md)为 STOP_SCIENTIFIC。两类自产池通过，闭式分项、公开偏好和监测未全过。此归档供复核及选稿验证使用。
