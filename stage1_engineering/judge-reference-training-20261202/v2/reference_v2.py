"""Inference interface; no training data, solver, route gold or candidates in the first pass."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
REFERENCE_SRC = HERE.parents[1] / 'judge-reference-interface-20261202/src'
sys.path.insert(0, str(REFERENCE_SRC))
import renderer as legacy
assert Path(legacy.__file__).resolve() == REFERENCE_SRC/'renderer.py'

CAP = 224                  # Includes the terminating native token.
EOS = (151645, 151643)
CONTEXT = 4096
VALUE_SLOT = 128           # Capacity of the existing *second* pass.
OPEN = 'Reference: OPEN'
old_sentence = 'You may use up to three short lines of working.'
new_sentence = ('You may use up to ten nonempty lines of working. '
                'Blank lines between working lines or before the final line are allowed.')
assert legacy.REFERENCE.count(old_sentence) == 1
INSTRUCTION = legacy.REFERENCE.replace(old_sentence, new_sentence)

def reference_layout(tok, question):
    msg = 'Question: ' + legacy.interface.compact(question) + '\n' + INSTRUCTION
    messages = [{'role':'system','content':legacy.interface.SYSTEM}, {'role':'user','content':msg}]
    ids = tok.apply_chat_template(messages,tokenize=True,add_generation_prompt=True)
    if len(ids) + CAP > CONTEXT:
        raise ValueError('first-pass context overflow')
    return ids, [1]*len(ids), list(range(len(ids)))

@dataclass(frozen=True)
class Reference:
    status: str
    reason: str
    value: str | None = None
    work: tuple = ()

def _parse_text(tok, text):
    if text == OPEN:
        return Reference('open', 'canonical', 'OPEN')
    if any(not (ch in '\n\t' or ch.isprintable()) for ch in text):
        return Reference('format', 'control_character')
    # Ignore blank lines for the objective envelope only. Do not trim the field or mutate the receipt.
    lines = [s for s in text.split('\n') if s.strip(' \t')]
    if len(re.findall(r'reference:',text,flags=re.I|re.ASCII)) != 1:
        return Reference('format','field_count')
    if not lines or not lines[-1].startswith('Reference: '):
        return Reference('format','final_field')
    value = lines[-1][len('Reference: '):]
    if not value or value.strip()!=value or any(c in '<>' or not c.isprintable() for c in value):
        return Reference('format','invalid_value')
    if re.match(r'OPEN(?:\b|$)',value,flags=re.I|re.ASCII):
        return Reference('format','noncanonical_OPEN')
    if len(lines)-1 > 10:
        return Reference('format','too_many_work_lines')
    if len(tok.encode(legacy.interface.compact(value),add_special_tokens=False))>VALUE_SLOT:
        return Reference('capacity','grading_slot_overflow')
    return Reference('value','committed',value,tuple(lines[:-1]))

@lru_cache(maxsize=2)
def _vocabulary(tok):
    return len(tok),frozenset(tok.all_special_ids)

def _read(tok, ids, generated_cap):
    if not 1<=len(ids)<=generated_cap or any(type(i) is not int or not 0<=i<152064 for i in ids):
        raise ValueError('invalid or incomplete generation receipt')
    if set(ids[:-1]).intersection(EOS):
        raise ValueError('continued after native EOS')
    if ids[-1] not in EOS:
        if len(ids)!=generated_cap:
            raise ValueError('missing end of trajectory')
        return Reference('cap','no_native_EOS')
    vocab_size,special=_vocabulary(tok)
    if any(i>=vocab_size for i in ids[:-1]):
        return Reference('format','unassigned_token')
    if set(ids[:-1]).intersection(special):
        return Reference('format','embedded_special')
    text=tok.decode(ids[:-1],skip_special_tokens=False,clean_up_tokenization_spaces=False)
    return _parse_text(tok,text)

def read_reference(tok, ids):
    return _read(tok,ids,CAP)

def reparse_old(tok,ids):
    """Descriptive read of original cap-128 bytes. Never a new parent control."""
    return _read(tok,ids,128)

def grade_layout(tok,question,target,domain,parsed):
    if parsed.status not in ('value','open'):
        return None
    return legacy.scoring_layout(tok,question,target,domain,'R',parsed.value)

def open_body_other(tok, ids):
    """Diagnostic after strict parsing, restricted to independently labelled OPEN controls."""
    ref=read_reference(tok,ids)
    if ref.status=='open':
        return False
    if ids[-1] not in EOS or ref.reason in ('embedded_special','unassigned_token'):
        return True
    body=tok.decode(ids[:-1],skip_special_tokens=False,clean_up_tokenization_spaces=False)
    return re.fullmatch(r'Reference:\s*OPEN[.!]?',body.strip(),flags=re.I|re.ASCII) is None

def parent_key(protocol_sha256, model_sha256, stage, is_repeat, question):
    """The receipt must belong to this frozen deployment, also on resumption."""
    import hashlib,json
    if any(re.fullmatch(r'[a-f0-9]{64}',v) is None for v in (protocol_sha256,model_sha256)):
        raise ValueError('invalid pin')
    if stage not in ('D0','REFERENCE','RANKING','REGRESSION','POOL') or type(is_repeat) is not bool:
        raise ValueError('invalid stage/repeat')
    payload=[protocol_sha256,model_sha256,stage,is_repeat,question]
    return hashlib.sha256(json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
