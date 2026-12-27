"""Pure CPU metric only. Use on a single response span, never a packed multi-turn row."""
def effective_targets(ids, scored, attention, *, eos=128001, assistant_head=0, generation_limit=None):
    """Inputs are pre-shift, one sequence. Returns a *new* mask in label coordinates.

    The score mask already excludes prompt and pad. The optional header is scored
    as originally recorded but does not consume the generated-token allowance.
    Use [1:] of this mask for a logits[:, :-1] forward. No completion => no data.
    """
    if not (len(ids)==len(scored)==len(attention)):raise ValueError("unaligned inputs")
    if min([assistant_head]+([] if generation_limit is None else [generation_limit]))<0:raise ValueError('negative boundary')
    if any(v not in (0,1)for a in (scored,attention)for v in a):raise ValueError('nonbinary')
    span=[i for i,(m,v)in enumerate(zip(scored,attention)) if m and v]
    keep=[False]*len(ids)
    if not span:return keep
    if span[0]==0 or len(span)!=span[-1]-span[0]+1:raise ValueError('need one contiguous span and initial context')
    if assistant_head>len(span):raise ValueError('short header')
    if any(ids[j]==eos for j in span[:assistant_head]):raise ValueError('EOS in claimed header')
    for offset,i in enumerate(span):
        if generation_limit is not None and offset>=assistant_head+generation_limit:break
        keep[i]=True
        if ids[i]==eos:break
    return keep
