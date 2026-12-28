"""Independent blind derivation and paired comparison using local Qwen2.5."""
import hashlib
import json
import re
from pathlib import Path
from functools import lru_cache
import numpy as np
import native

PROMPTS=json.loads(Path(__file__).with_name('prompts.json').read_bytes())
END=(151643,151645)
LIMITS={'Q':256,'B':224}
SLOTS=('<@PRIOR@>','<@PAIR-A@>','<@PAIR-B@>')
def sha(x):return hashlib.sha256(x).hexdigest()
def htext(x):return sha(x.encode())
def signature(x,m):
    if not x or len(m)!=len(x) or m[-1]!=1 or not set(m)<={0,1}:raise ValueError('bad layout')
    return sha(np.array(x,dtype='<i4').tobytes()+bytes(m)+np.arange(len(x),dtype='<i4').tobytes())

def load_tokenizer(path):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)

class Interface:
    def __init__(self,tk):
        self.tk=tk
        native.bind_tokenizer(tk)
        self.special=set(tk.all_special_ids);self.vocab_len=len(tk)
        if tk.pad_token_id!=151643 or [self.enc(str(x)) for x in range(6)]!=[[x] for x in native.DIGITS]:
            raise ValueError('unexpected tokenizer')
    @lru_cache(maxsize=10000)
    def enc(self,t):
        return self.tk.encode(t,add_special_tokens=False)
    def decode(self,ids):
        return self.tk.decode(list(ids),skip_special_tokens=False,clean_up_tokenization_spaces=False)
    def chat(self,system,user):
        return self.tk.apply_chat_template([{'role':'system','content':system},{'role':'user','content':user}],tokenize=False,add_generation_prompt=True)
    def check_text(self,t):
        if not isinstance(t,str) or not t.strip() or any(k in t for k in SLOTS) or self.special.intersection(self.enc(t)):
            raise ValueError('empty, invalid, or control-injected text')
    def question(self,question):
        """The only variable input on pass one is a single unmodified user message."""
        self.check_text(question)
        x=self.enc(self.chat(PROMPTS['Q'],question))
        return list(x),[1]*len(x),[]
    def review(self,q,check,y,other):
        """Only the terminal note's exact native IDs are visible, at most 128 positions."""
        self.check_text(q);self.check_text(y);self.check_text(other)
        if len(check)>128 or any(t<0 or t>=self.vocab_len or t in self.special for t in check):
            raise ValueError('bad note tokens')
        body='Question: '+native.compact(q)+'\nIndependent prior note (if present):\n'+SLOTS[0]+'\nResponse A: '+SLOTS[1]+'\nResponse B: '+SLOTS[2]+'\n'
        a,b=(self.enc(native.compact(v)) for v in (y,other))
        w=max(len(a),len(b))
        blocks={SLOTS[0]:(check,128),SLOTS[1]:(a,w),SLOTS[2]:(b,max(w,1056))}
        arm='B'
        chat=self.chat(native.SYSTEM,body+native.RUBRIC+'\n'+PROMPTS[arm])
        x=[];mask=[];slots=[]
        for chunk in re.split('('+'|'.join(map(re.escape,blocks))+')',chat):
            if chunk in blocks:
                ids,width=blocks[chunk]
                slots.append([len(x),len(ids),width])
                x.extend(ids);x.extend([151643]*(width-len(ids)))
                mask.extend([1]*len(ids)+[0]*(width-len(ids)))
            else:
                v=self.enc(chunk); x.extend(v);mask.extend([1]*len(v))
        if len(slots)!=len(blocks) or not mask[-1]:raise ValueError('layout corruption')
        return x,mask,slots
    def coordinates(self,arm,ids):
        tape=ids[:-1] if ids[-1] in END else ids
        if arm=='Q':return ()
        if arm=='B':return native.read_marks(ids)
        raise ValueError('unknown interface')

def entry(token_id,row):
    a,z=native.read_row(row,token_id,3)
    b,_=native.read_row(row,token_id,1)
    return dict(u3=a,u1=b,Z=z,digit=token_id-15)

def pair(ab,ba):
    if ab is None or ba is None:
        return {'gap':None,'order':'invalid','forward':None,'backward':None,'bias':None}
    d,b=native.gap(ab,ba)
    f=ab[0]-ab[1];r=ba[0]-ba[1]
    return dict(gap=d,order=native.order_class(f,r),forward=f,backward=-r,bias=b/2)


def terminal(ui,ids):
    """Only a final, nonempty marker line can pass. Never re-encode generated text."""
    eos=bool(ids and ids[-1] in END)
    tape=ids[:-1] if eos else ids
    text=ui.decode(tape)
    ms=list(re.finditer(r'(?m)^[ \t]*(Reference|Focus):[ \t]*([^\r\n]*)',text))
    out=dict(kind='none',value=None,reason='missing',start=None,end=len(tape),ids=[],eos=eos)
    def bad(r):return {**out,'reason':r}
    if not ms:return out
    if len(ms)>1:return bad('multiple')
    m=ms[0]
    if text[m.end():].strip() or not m[2].strip():return bad('not_terminal')
    j=m.start();first=None
    for i in range(max(0,len(tape)-128),len(tape)):
        # Some tokens fuse a line break to adjacent whitespace.
        if tape[i] in ui.special:continue
        if ui.decode(tape[i:])==text[j:] and ui.decode(tape[:i])==text[:j]:
            first=i;break
    if first is None:
        return bad('overlong' if len(ui.enc(text[j:]))>128 else 'token_boundary')
    if any(t in ui.special or t>=ui.vocab_len for t in tape[first:]):return bad('special')
    return dict(kind=m[1],value=m[2].strip(),reason='ok',start=first,end=len(tape),ids=tape[first:],eos=eos)
