"""Independent coordinate oracle, reconstructing native chat and every slot from primitive parts."""
from base import *
import re, numpy as np
from layout import native,PROMPTS
BANNER='<|im_start|>assistant\n'
def plain_chat(system,user):
    return '<|im_start|>system\n'+system+'<|im_end|>\n<|im_start|>user\n'+user+'<|im_end|>\n'+BANNER
def quote(s):return json.dumps(s,ensure_ascii=False,separators=(',',':'))
def check_vectors(item,ids,mask):
    ensure(ids==item['ids'] and mask==item['mask']and len(ids)==len(mask))
    x=np.asarray(ids,dtype='<i4');rope=np.array(list(range(len(ids))),dtype='<i4')
    ensure(sha(x.tobytes()+bytes(mask)+rope.tobytes())==item['sha'])
    ensure(all(ids[j]==151643 for j,m in enumerate(mask)if m==0))
    ensure(mask[-1]==1)
    return len(ids)
def check_blind(ui,item,q,j,k):
    body=plain_chat(PROMPTS['Q'],q)
    ids=ui.enc(body)
    ensure(not item['slots']and item['ref_digest']is None and item['seed']==(None if not j else make_seed(k,j)))
    ensure(ui.decode(item['ids'])==body)
    return check_vectors(item,ids,[1]*len(ids))
def independently_extract(ui,tape):
    clean=eosfree(tape)
    text=ui.decode(clean)
    lines=text.split('\n')
    m=[i for i,x in enumerate(lines)if x.strip(' \t').startswith(('Reference:','Focus:'))]
    if len(m)!=1 or any(x.strip() for x in lines[m[0]+1:]) or not lines[m[0]].split(':',1)[1].strip():return []
    chunk='\n'.join(lines[m[0]:])
    if '\r' in lines[m[0]].strip():return []
    for n in range(min(128,len(clean)),0,-1):
        if ui.decode(clean[-n:])==chunk and ui.decode(clean[:-n])==text[:-len(chunk)]:
            return [] if any(d>=ui.vocab_len or d in ui.special for d in clean[-n:])else clean[-n:]
    return []
def check_rope(batch,cap):
    w=max(len(t['ids'])for _,t in batch)
    ensure((w+cap)*len(batch)<=13568 and w+cap<=4096)
    for k,t in batch:
        pad=w-len(t['ids'])
        attn=[0]*pad+t['mask']+[1]*cap
        abspos=[max(0,p-pad) for p in range(w+cap)]
        ensure(abspos[pad:]==list(range(len(t['ids'])+cap)))
        ensure(all(not attn[i]for i in range(pad)))
        for st,a,l in t['slots']:
            ensure(abspos[pad+st]==st and sum(attn[pad+st:pad+st+l])==a)
            ensure(attn[pad+st:pad+st+l]==[1]*a+[0]*(l-a))
    return (w+cap)*len(batch)
def check_extract(ui,t,answer):
    chat=plain_chat(PROMPTS['C'],'Response: '+quote(answer))
    assert not t['slots'] and t['ref_digest'] is None and ui.decode(t['ids'])==chat
    return check_vectors(t,ui.enc(chat),[1]*len(t['ids']))
def check_B(ui,t,q,ref,a,b,c=None):
    system=native.SYSTEM if c is None else PROMPTS['B_obj']
    head='<|im_start|>system\n'+system+'<|im_end|>\n<|im_start|>user\nQuestion: '+quote(q)+'\n'
    tail='<|im_end|>\n'+BANNER;aa,bb=ui.enc(quote(a)),ui.enc(quote(b));w=max(len(aa),len(bb))
    if c is None:
        assert ref==[]
        sections=[(head+'Independent note (if present):\n',ref,128),('\nResponse A: ',aa,w),('\nResponse B: ',bb,w)]
        tail='\n'+native.RUBRIC+'\n'+PROMPTS['B_open']+tail
    else:
        assert ref and len(c)==2
        envelope='<|im_start|>system\n'+system+'<|im_end|>\n<|im_start|>user\n'
        context=('\nTie-break context ONLY when A and B share the same match status '
                 '(never use to override Authoritative Reference or Extracted Claims above):\n'
                 'Question: '+quote(q)+'\nResponse A: ')
        sections=[(envelope+'Authoritative Reference:',ref,128),('\nExtracted Claim A:',c[0],32),
                  ('\nExtracted Claim B:',c[1],32),(context,aa,w),('\nResponse B: ',bb,w)]
        tail='\n'+tail
    x=[];m=[];slots=[]
    for start,unit,width in sections:
        ids=ui.enc(start);x+=ids;m+=[1]*len(ids)
        n=len(unit);ensure(n<=width)
        slots.append([len(x),n,width]);x+=unit+[151643]*(width-n);m+=[1]*n+[0]*(width-n)
    suffix=ui.enc(tail);x+=suffix;m+=[1]*len(suffix)
    ensure(t['slots']==slots and t['ref_digest']==idh(ref)and t['seed']is None)
    ensure(t['kind']==('B_open' if c is None else 'B_obj'))
    return check_vectors(t,x,m)
