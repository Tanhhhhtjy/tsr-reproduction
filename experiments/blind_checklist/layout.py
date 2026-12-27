"""Candidate-blind checklist and check-against-list renders using local Qwen2.5."""
import hashlib
import json
import re
from pathlib import Path
from functools import lru_cache
import numpy as np
import native

PROMPTS=json.loads(Path(__file__).with_name('prompts.json').read_bytes())
END=(151643,151645)
LIMITS={'Q':192,'A':192,'B':224}
SLOTS=('<@PRIOR@>','<@PAIR-A@>','<@PAIR-B@>','<@PEER@>')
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
    def review(self,q,check,y,other=None,anchor=False):
        """Insert the *same generated IDs*, less terminal EOS, in a 192-position prior."""
        self.check_text(q);self.check_text(y)
        if len(check)>192 or any(t<0 or t>=self.vocab_len or t in self.special for t in check):
            raise ValueError('bad checklist tokens')
        intro='Question: '+native.compact(q)+'\nPre-written Checklist:\n'+SLOTS[0]+'\n'
        blocks={SLOTS[0]:(check,192)}
        if other is None:
            body=intro+'Target: '+native.compact(y)+'\nOther response (context only):\n'+SLOTS[3]+'\n'
            blocks[SLOTS[3]]=([],32 if anchor else 1056)
            arm='A'
        else:
            self.check_text(other)
            body=intro+'Response A: '+SLOTS[1]+'\nResponse B: '+SLOTS[2]+'\n'
            a,b=(self.enc(native.compact(v)) for v in (y,other))
            w=max(len(a),len(b))
            blocks[SLOTS[1]]=(a,w);blocks[SLOTS[2]]=(b,max(w,32 if anchor else 1056))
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
        if arm=='A':return tuple(native.marks(tape,self.decode)[:1]) or None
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

def gate(correct_q,valid_a,valid_b,mechanical_a,mechanical_b):
    return dict(checklist=correct_q>=22, single=100*valid_a>=95*48, pair=100*valid_b>=95*48,
                anchors_single=mechanical_a==4,anchors_pair=mechanical_b==4)
