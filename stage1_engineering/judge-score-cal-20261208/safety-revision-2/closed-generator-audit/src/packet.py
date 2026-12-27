"""Create a source-only review packet. Never import the generator or open a data file."""
from pathlib import Path
from hashlib import sha256
import ast
import json

OUT = Path(__file__).resolve().parents[1]
ENG = OUT.parents[2]
ROOT = ENG.parent
PANEL = ENG / 'judge-direct-verifiable-20261204/src/panel.py'
FENCE = ENG / 'judge-verify-cal-20261207/src/fence_v2.py'
def checksum(data):
    return sha256(data).hexdigest()

def json_bytes(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()

def make():
    # Exact original lines; omit unreachable training-only blocks, never rewrite a template.
    text = PANEL.read_bytes()
    lines = text.splitlines(keepends=True)
    spans = [(2,3),(5,13),(15,27),(38,51),(62,79),(90,104),(106,124)]
    segments = [f'# panel.py lines {first}–{last}\n'.encode() + b''.join(lines[first-1:last]) for first,last in spans]
    wrapper = FENCE.read_text()
    nodes = {n.name:n for n in ast.parse(wrapper).body if isinstance(n,ast.FunctionDef)}
    for name in ('held_generator','held_candidates'):
        segments.append(f'# fence_v2.py {name}\n'.encode() + ast.get_source_segment(wrapper,nodes[name]).encode()+b'\n')
    held = ast.parse(lines[14].decode().strip()).body[0]
    choices = held.body[0].value
    assert isinstance(choices,ast.IfExp)
    pairs = [list(ast.literal_eval(x)) for x in (choices.body,choices.orelse)]
    assert pairs == [['Mint','Lime'],['Teal','Jade']]
    return {'generator-source.txt':b'\n'.join(segments), 'held-labels.json':json_bytes(pairs)}

if __name__=='__main__':
    for name,data in make().items():
        p=OUT/'review-packet'/name
        if p.exists():
            assert p.read_bytes()==data
        else:
            p.write_bytes(data)
        print(checksum(data),name)
