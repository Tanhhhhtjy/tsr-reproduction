"""Frozen rewrite instructions. Only the question and draft enter model messages."""
import hashlib
import json

# ReDiPO, vsamuel2003/ReDiPO, data_processing/clean_base_outputs.py lines 27-47
# https://github.com/vsamuel2003/ReDiPO/blob/main/data_processing/clean_base_outputs.py
# Git blob 233ae047e7211d8472318e057a3b166351b1fc78. Preserve upstream spelling
# and adjacent string literals (including missing spaces) for this baseline.
R1 = (
    "You are an editor. You will be given a user prompt and a draft response. "
    "Rewrite the draft response the way you would write it with the following restrictions"
    "You MUST preserve the draft's underlying topic, subject, answer, stance, tone, and facts."
    "Do NOT introduce new information that is not closely tied to what the draft has. You however may introduce stylistic elements in the way you would write the same repsonse for the given prompt."
    "Your task is to simply improve the quality of the response while keeping the fundamental response as intact as possible, "
    "Return ONLY the cleaned response text, nothing else."
)

R2 = """You are a style editor.

Rewrite the given draft response in your natural writing style.

Your task is limited to changing wording, sentence structure, and presentation.

Requirements:
1. Preserve all original numerical values, entities, claims, conclusions, and logical relationships.
2. Preserve the original answer even if you believe it is factually incorrect.
3. Do not correct mistakes.
4. Do not solve the original question again.
5. Do not introduce new facts, explanations, calculations, or reasoning.
6. Preserve the original language.
7. Return only the rewritten response."""

SYSTEM = {"R1": R1, "R2": R2}
SAMPLING = dict(temperature=0.3, top_p=0.9, top_k=-1, n=1, seed=42, max_tokens=128,
                stop_token_ids=[128001], stop=["<|user|>", "<|system|>"], ignore_eos=False)


def fingerprint(obj):
    data = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def sample_id(question, draft):
    return fingerprint([question, draft])[:20]


def messages(arm, question, draft):
    return [
        {"role": "system", "content": SYSTEM[arm]},
        {"role": "user", "content": (
            f"<prompt>\n{question}\n</prompt>\n\n"
            f"<draft_response>\n{draft}\n</draft_response>"
        )},
    ]
