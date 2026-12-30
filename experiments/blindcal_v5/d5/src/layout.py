"""Isolated question derivation, response extraction and paired scoring using local Qwen2.5."""
import hashlib
import json
import re
from pathlib import Path
from functools import lru_cache
import numpy as np
import native

PROMPTS=json.loads(Path(__file__).with_name('prompts.json').read_bytes())
END=(151643,151645)
LIMITS={'Q':384,'C':64,'B_obj':128,'B_open':224}
SLOTS=('<@PRIOR@>','<@PAIR-A@>','<@PAIR-B@>','<@CA@>','<@CB@>')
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
    def extract(self,answer):
        self.check_text(answer)
        x=self.enc(self.chat(PROMPTS['C'],'Response: '+native.compact(answer)))
        return list(x),[1]*len(x),[]
    def review(self,q,check,y,other,claims=None):
        for v in (q,y,other):self.check_text(v)
        def legal(ids,w):
            if len(ids)>w or any(t<0 or t>=self.vocab_len or t in self.special for t in ids):raise ValueError('bad slot')
        if claims is None and check:raise ValueError('Focus or fallback must not enter B_open')
        legal(check,128)
        a,b=[self.enc(native.compact(z))for z in (y,other)]
        width=max(len(a),len(b))
        blocks={SLOTS[0]:(check,128),SLOTS[1]:(a,width),SLOTS[2]:(b,width)}
        question='Question: '+native.compact(q)+'\n'
        responses='Response A: '+SLOTS[1]+'\nResponse B: '+SLOTS[2]+'\n'
        if claims is None:
            body=question+'Independent note (if present):\n'+SLOTS[0]+'\n'+responses+native.RUBRIC+'\n'+PROMPTS['B_open']
            chat=self.chat(native.SYSTEM,body)
        else:
            if len(claims)!=2 or not check:raise ValueError('missing objective fields')
            for mark,ids in zip(SLOTS[3:],claims):
                if not ids:raise ValueError('empty claim')
                legal(ids,32);blocks[mark]=(ids,32)
            body=('Authoritative Reference:'+SLOTS[0]
                  +'\nExtracted Claim A:'+SLOTS[3]
                  +'\nExtracted Claim B:'+SLOTS[4]
                  +'\nTie-break context ONLY when A and B share the same match status (never use to override Authoritative Reference or Extracted Claims above):\n'
                  +question+responses)
            chat=self.chat(PROMPTS['B_obj'],body)
        x=[];mask=[];slots=[]
        for chunk in re.split('('+'|'.join(map(re.escape,blocks))+')',chat):
            if chunk not in blocks:
                v=self.enc(chunk); x.extend(v);mask.extend([1]*len(v));continue
            ids,w=blocks[chunk];slots.append([len(x),len(ids),w]);x+=ids+[151643]*(w-len(ids));mask+=[1]*len(ids)+[0]*(w-len(ids))
        if len(slots)!=len(blocks) or not mask[-1]:raise ValueError('layout')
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

def value_ids(ui,tape,marker,limit):
    # Keep a leading native space if joined with letters; omit trailing blank lines.
    tape=tape[:-1] if tape and tape[-1] in END else tape;text=ui.decode(tape)
    hits=list(re.finditer(r'(?m)^[ \t]*'+re.escape(marker)+r':([^\r\n]*)',text))
    if len(hits)!=1:return []
    h=hits[0]
    if not h[1].strip()or text[h.end():].strip():return []
    for j in range(len(tape),0,-1):
        if ui.decode(tape[j:]).strip():break
        for i in range(j-1,max(-1,j-limit-1),-1):
            if ui.decode(tape[:i])!=text[:h.start(1)]:continue
            ids=tape[i:j]
            if ui.decode(ids).strip()==h[1].strip() and not any(v in ui.special or v>=ui.vocab_len for v in ids):return ids
    return []
def note(ui,ids):
    t=terminal(ui,ids)
    extra=value_ids(ui,t['ids'],'Reference',128) if t['kind']=='Reference'else t['ids']
    if t['kind']=='Reference'and not extra:
        # Legal terminal only; a valid cut after the colon is required.
        raise AssertionError('Reference boundary')
    return {**t,'value_ids':extra}
def key_note(ui,gold):
    return note(ui,ui.enc('Reference: '+gold)+[151645])
def take_claim(ui,ids):
    seq=ids[:-1]if ids and ids[-1]in END else ids
    raw=ui.decode(seq)
    ts=value_ids(ui,seq,'Claim',32)
    val=ui.decode(ts).strip()
    lines=raw.strip().splitlines()
    formatted=bool(ts and len(lines)==2 and re.fullmatch(r'Listed: (?:direct|1st=.+?, 2nd=.+?; Selected: (?:first|second))',lines[0].strip()) and lines[1].strip().startswith('Claim:')and not re.search(r'[\n\r<>]',val))
    valid=bool(ts)
    return dict(formatted=formatted,value=val if valid else 'NONE',ids=ts if valid else ui.enc(' NONE'),valid=valid,stop='EOS'if ids and ids[-1]in END else 'CAP')
