"""CPU entry points for safe materialization, canonical scoring and both prospective readings."""
from design import *
from safe_gate import authorized_texts

def lines(p):return [json.loads(l) for l in p.read_text().splitlines()]

def order_readout(ids,rows,tau):
    coords=prior.read_marks(ids)
    if coords is None:return None
    return tuple(prior.read_row(rows[t],ids[t],tau)[0] for t in coords)

def paired(ab,ba):
    if ab is None or ba is None:return None,'invalid'
    return prior.gap(ab,ba)[0],prior.order_class(ab[0]-ab[1],ba[0]-ba[1])

def safe_layout(q,a,b):
    if any('<|' in s for s in (q,a,b)):raise ValueError('unrepresentable special token')
    ids,mask,pos,spans=prior.layout(q,a,b)
    if len(ids)+224>4096:raise ValueError('actual pair exceeds frozen context')
    return ids,mask,pos,spans

def release(generated,scalar,votes):
    """The two returned reviewer lists are deliverable only after review and freeze."""
    q={r['id']:r for r in lines(OUT/'inputs/questions.jsonl')}
    jobs=lines(OUT/'inputs/generation.jsonl')
    keep,screens=authorized_texts(q,jobs,generated,scalar,votes)
    edge={r['pair_id']:r for r in lines(OUT/'inputs/pairs.jsonl')}
    layouts=[];packets={};maps={}
    eligible={}
    for p,e in edge.items():
        g=e['group'];i,j=e['slots'];a,b=jobid(g,i),jobid(g,j)
        if a not in keep or b not in keep:continue
        eligible[p]=(keep[a],keep[b])
        for tag,(x,y) in [('AB',(a,b)),('BA',(b,a))]:
            ids,mask,pos,spans=safe_layout(q[g]['question'],keep[x],keep[y])
            layouts.append(dict(pair_id=p,request_id=obj([p,tag]),order=tag,a=x,b=y,spans=spans,n=len(ids),
                binding=[prior.tid_hash(z) for z in (ids,mask,pos)],texts=[sha(keep[k].encode()) for k in (x,y)]))
    for side in 'ab':
        maps[side]=[r for r in read(OUT/f'private/map-{side}.json') if r['pair_id'] in eligible];rs=[]
        for r in maps[side]:
            p=r['pair_id'];a,b=eligible[p]
            if r['visible_A_is_canonical_B']:a,b=b,a
            rs.append(dict(blind_id=r['blind_id'],question=q[edge[p]['group']]['question'],response_a=a,response_b=b))
        packets[side]=rs
    return layouts,packets,maps,screens,keep

def analyze(keep,edges,readouts,votes,baselines):
    """readouts: (pair_id,order) -> score pair or None. votes are privately deblinded."""
    allrows=[];expected=set();traced=set();lengths=defaultdict(list);by_group=defaultdict(dict)
    for e in edges:
        g=e['group'];i,j=e['slots'];a,b=jobid(g,i),jobid(g,j)
        for k,s in ((a,i),(b,j)):
            if k in keep and k not in traced:
                traced.add(k);lengths[SOURCES[s]].append(len(keep[k]))
                by_group[g][s]=len(keep[k])
        if a not in keep or b not in keep:continue
        p=e['pair_id'];expected.update(((p,'AB'),(p,'BA')))
        delta,cl=paired(readouts[(p,'AB')],readouts[(p,'BA')])
        allrows.append(dict(pair_id=p,group=g,brief=j==5,same_source=SOURCES[i]==SOURCES[j],
                            blind=e['blind'],votes=votes[p] if e['blind'] else None,delta=delta,
                            order_class=cl,slots=[i,j],lengths=[len(keep[a]),len(keep[b])],sim=similarities(keep[a],keep[b])))
    if expected!=readouts.keys() or {r['pair_id'] for r in allrows if r['blind']}!=votes.keys():
        raise ValueError('comparison/reviewer coverage mismatch')
    reports=panels(allrows,baselines)
    # Use the same 15 questions to separate the contribution of the nine additional prompts.
    prior_ids={r['id'] for r in lines(OUT/'inputs/questions.jsonl') if r['parent_unit'].startswith('pool/')}
    matched=panels([r for r in allrows if r['group'] in prior_ids],baselines)
    diffs={k:[reports['default_only'][k],reports['all'][k],reports['brief_related'][k]] for k in
           ('n','blind_n','sim_medians','wide','wide_flip','flip','same','opposite','tie_votes','judge_consensus_match','consensus_longer','wide_longer_rate','diversity','distinguishability','resolution','route')}
    return dict(edges=allrows,panels=reports,default_all_brief_comparison=diffs,
                routes_differ=reports['default_only']['route']!=reports['all']['route'],
                component_changes={k:[reports['default_only']['subtests'][k],reports['all']['subtests'][k]] for k in reports['all']['subtests'] if reports['default_only']['subtests'][k]!=reports['all']['subtests'][k]},
                conditional_on_brief=any(reports['default_only'][k]!=reports['all'][k] for k in ('diversity','distinguishability','resolution')),
                prior_topics_only=matched,
                brief_vs_default_T07=measure([x for x in allrows if x['slots']==[0,5]],baselines),
                length_chars_by_source={k:dist(lengths[k]) for k in sorted(set(SOURCES))},
                group_slot_lengths=by_group)

def score_receipts(layouts,receipts,load_rows,tau=3):
    """Bind both orders to actual safe layout then recompute both natural score rows from raw logits."""
    if {l['request_id'] for l in layouts}!=receipts.keys() or len(layouts)!=len(receipts):raise ValueError('missing order or duplicate')
    out={};z=[];lengths=[];caps=0;invalid=0
    for l in layouts:
        r=receipts[l['request_id']]
        if r['layout_sha256']!=obj(l) or r['order']!=l['order'] or r['pair_id']!=l['pair_id']:
            raise ValueError('order/layout binding')
        ids=r['output_ids']
        ended=bool(ids) and ids[-1] in (151643,151645)
        if not 1<=len(ids)<=224 or any(t in (151643,151645) for t in ids[:-1]) or (not ended and len(ids)!=224):
            raise ValueError('incomplete comparison')
        if r['stop']!=('eos' if ended else 'cap'):raise ValueError('stop reason mismatch')
        raw=load_rows(r)  # caller verifies sealed full-logit file hash; include all generated coordinates
        if len(raw)!=len(ids):raise ValueError('logit receipt length')
        coords=prior.read_marks(ids)
        vals=None
        if coords is not None:
            uz=[prior.read_row(raw[t],ids[t],tau) for t in coords]
            vals=tuple(u for u,_ in uz);z.extend(x for _,x in uz)
        else:invalid+=1
        out[l['pair_id'],l['order']]=vals;lengths.append(len(ids));caps+=int(not ended)
    return out,dict(n=len(out),invalid=invalid,caps=caps,emitted=dist(lengths),untempered_Z=dist(z))

def candidate_stats(jobs,generated,keep):
    output={}
    for source in sorted(set(SOURCES)):
        keys=[r['key'] for r in jobs if r['source']==source];safe=[k for k in keys if k in keep]
        output[source]=dict(planned=len(keys),eligible=len(safe),removed=len(keys)-len(safe),
            caps=sum(generated[k]['stop']=='cap' for k in safe),unicode_chars=dist([len(keep[k]) for k in safe]),
            emitted_tokens_including_eos=dist([len(generated[k]['output_ids']) for k in safe]))
    return output
