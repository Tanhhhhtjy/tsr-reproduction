import hashlib
import json
import sys
from pathlib import Path

W=Path(__file__).resolve().parents[1]
E=W.parent
F=E/'formal'
ROOT=E.parents[1]
PROTO=ROOT/'analysis/judge-b1-20261123/position-diagnosis-protocol.json'
PROTO_SHA='5bcaccb5672eb10582d4b414f5e8418ce9e45e020cb9c36e15023b73d3e7dd8e'
FORMAL_INDEX_SHA='8450eeb3c100c35ef93313542a52ed8cb1f5217cef479111a17d55c9653f682b'
sys.path[:0]=[str(E/'src'),str(F/'src')]
from common import MODEL,SEED,BASE,sha,read_rows,key,SYSTEM_JUDGE,turns,messages
from runtime import digest

def read(p):
    return json.loads(p.read_bytes())

def save(name,obj):
    p=W/name
    with p.open('x') as f:
        json.dump(obj,f,ensure_ascii=False,sort_keys=True,allow_nan=False,indent=2)
        f.write('\n')

def historical(row):
    return F/'public'/'B1'/f'{row}.json'

def rank(row):
    return key(f'{SEED}:{row}')

def render(tok,item,letters,swap):
    order=(2,1) if swap else (1,2)
    payload={'conversation':turns(item['prompt'])}
    for letter,slot in zip(letters,order):
        payload[letter]=item[f'response_{slot}']
    body=json.dumps(payload,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e')
    ending='Respond with A or B.'
    assert SYSTEM_JUDGE.endswith(ending)
    system=SYSTEM_JUDGE[:-len(ending)]+f'Respond with {letters[0]} or {letters[1]}.'
    prompt=tok.apply_chat_template([{'role':'system','content':system},{'role':'user','content':body}],tokenize=False,add_generation_prompt=True)
    ids=tok.encode(prompt,add_special_tokens=True)
    assert len(ids)+2<=4096
    for ch in letters:
        assert tok.encode(prompt+ch,add_special_tokens=True)==ids+tok.encode(ch,add_special_tokens=False)
    if letters=='AB':assert ids==messages(tok,item,'judge',swap)[1]
    return ids,key(prompt)

def view_id(row,letters,swap):
    return f'{row}-{letters}-'+('21' if swap else '12')
