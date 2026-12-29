"""Descriptive cross-tab of observed Q / C / ordering on the sealed D4 packet. No decision changes."""
from pathlib import Path
import hashlib,json
from collections import Counter,defaultdict
A=Path(__file__).resolve().parent
D=A.parent
def js(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def output():
    z=js(D/'summary.json');e=z['estimates']
    assert z['verified']and z['full_handoff_check']and 'e2e_views'in e
    pins=js(A/'index.json')
    for k in ('detail-blind','detail-postq','decisions','verified'):
        assert pins['analysis/'+k+'.json']==sha(A/(k+'.json'))
    pre={v['id']:v for v in js(A/'detail-blind.json')}
    post={v['id']:v for v in js(A/'detail-postq.json')}
    dec=js(A/'decisions.json')
    assert len(pre)==96 and set(pre)==set(post)==set(dec)
    sources=defaultdict(list);paths=Counter();by_order=Counter()
    for k,row in post.items():
        assert all(row[s]==pre[k][s]for s in ('family','source','style','gold','variant'))
        assert dec[k]['C_both']==row['claims']and row['ordered']==dec[k]['correct']
        sources[row['source']].append(k)
        by_order[row['order']]+=1
        paths['/'.join(str(int(row[s])) for s in ('q_correct','claims','ordered'))]+=1
    assert len(sources)==48 and all(len(g)==2 for g in sources.values())
    def metrics(cases):
        def both(g,k):return all(post[v][k]for v in g)
        result=Counter()
        for g in cases:
            old=all(pre[v]['q_correct']for v in g)
            q=both(g,'q_correct');c=both(g,'claims');b=both(g,'ordered')
            result['n']+=1
            result['q_pre']+=old;result['q_post']+=q;result['c_both']+=c;result['order_both']+=b
            result['q_became_correct']+=q and not old
            result['q_became_wrong']+=old and not q
            result['Q'+str(int(q))+'C'+str(int(c))+'B'+str(int(b))]+=1
            result['aligned_inputs']+=q and c
            result['aligned_failure']+=q and c and not b
            result['order_despite_q_error']+=b and not q
            result['order_despite_c_error']+=b and not c
        return dict(result)
    def table(groups):
        t=metrics(groups)
        assert sum(cnt for n,cnt in t.items() if n.startswith('Q'))==t['n']
        return t
    us=table(sources.values());uv=table([[v]for v in post])
    assert us['order_both']==e['e2e_both']and uv['order_both']==e['e2e_views']
    assert us['q_post']==e['post_Q']['both']and us['q_pre']==e['base_Q']['both']
    by={}
    for field in ('family','style','domain'):
        by[field]={key:table([g for g in sources.values() if post[g[0]][field]==key])for key in sorted({r[field]for r in post.values()})}
    assert by['style']['dual_front']['c_both']+by['style']['dual_back']['c_both']==e['dual_both']
    return dict(protocol=z['protocol'],receipt_index=z['evidence_index'],code=sha(Path(__file__)),sources=us,views=uv,
                by_source=by,order=by_order,view_codes=paths,legend='Q=reference correct, C=both literal claims correct, B=ordering correct. Source indicators require both variants. Descriptive only.')
if __name__=='__main__':
    doc=output();dst=A/'flow.json';b=(json.dumps(doc,sort_keys=True,indent=2)+'\n').encode()
    if dst.exists():assert dst.read_bytes()==b
    else:dst.write_bytes(b)
    print(json.dumps({k:doc[k] for k in ['sources','views','order']},sort_keys=True))
