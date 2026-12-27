"""Execute the pinned original selection functions in memory. Preserve unchanged witness positions."""
from base import *
import ast,copy,gzip,re
def main_function(path,namespace):
    tree=ast.parse(path.read_text())
    fn=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main'];assert len(fn)==1
    ns=dict(namespace);exec(compile(ast.Module(body=fn,type_ignores=[]),str(path),'exec'),ns);return ns['main']
def select(drop,original):
    excluded=set(drop);blocks=get(D/'private/blocks.json');pairs=get(V/'data/train-pairs.json');bank={}
    def read(path):
        if path==D/'private/blocks.json':
            bs=copy.deepcopy(blocks)
            for b in bs:
                for h in b['human']:
                    if 'human/'+str(h['row']) in excluded:h['safety_mask']=False
            return bs
        if path==V/'data/train-pairs.json':return [p for p in pairs if 'program/'+p['id'] not in excluded]
        return get(path)
    def capture(name,val):bank[name]=val
    env=dict(hashlib=hashlib,sha=sha,read=read,save=capture,VERIFY=V,DIRECT=D,HOME=V,OLD=D,gzip=gzip,re=re,json=json)
    main_function(BASE/'src/witnesses.py',env)()
    main_function(V/'src/open_anchors.py',env)()
    return bank['checks/witnesses.json'],bank['checks/open-kl-anchors.json']
def fill(old,ranked,idf,keys,ban,name,events):
    assert len(old)==len(ranked)
    allowed=[row for row in old if not set(keys(row))&ban];eligible={idf(row) for row in ranked}
    assert all(idf(row) in eligible for row in allowed)
    kept={idf(row) for row in allowed};rest=[x for x in ranked if idf(x) not in kept];it=iter(rest);new=[]
    for i,r in enumerate(old):
        if set(keys(r))&ban:
            a=next(it);events.append(dict(stratum=name,rank_within_stratum=i,position=i+(1 if name.startswith('replay/') and name.endswith('/hash') else 0),old=keys(r),new=keys(a),old_id=idf(r),new_id=idf(a)));new.append(a)
        else:new.append(r)
    assert next(it,None) is None and len({idf(r) for r in new})==len(new) and all(not set(keys(r))&ban for r in new)
    return new
def main():
    ex=get(V2/'exclusions.json');ban=set(ex['excluded_direction_ids'])
    ow,ok=select(set(),True);wo=BASE/'checks/witnesses.json';ko=V/'checks/open-kl-anchors.json'
    assert ow==get(wo) and ok==get(ko)
    nw,nk=select(ex['excluded_units'],False);events=[];out=copy.deepcopy(ow);kl=copy.deepcopy(ok)
    for dom in ['human','program']:
        a=ow['matched_pairs'][dom];b=nw['matched_pairs'][dom]
        for name,s in [('longest',slice(0,1)),('hash',slice(1,None))]:
            out['matched_pairs'][dom][s]=fill(a[s],b[s],lambda x:x['pair'],lambda x:x['keys'],ban,'replay/'+dom+'/'+name,events)
    for dom in ['human','program']:
        a=ow['drift'][dom];b=nw['drift'][dom];out['drift'][dom]=[]
        styles=['human'] if dom=='human' else ['dual_back','dual_front','natural_cot','short']
        for st in styles:
            part=lambda x:[r for r in x if r.get('style','human')==st]
            out['drift'][dom].extend(fill(part(a),part(b),lambda x:x['id'],lambda x:x['keys'],ban,'drift/'+st,events))
    kl['rows']=fill(ok['rows'],nk['rows'],lambda x:x['row'],lambda x:x['directions'],ban,'openKL/creative-train-question',events)
    assert len({r['question_sha256'] for r in kl['rows']})==48
    out['sha_batch_list']=sha(V2/'batch-witness.json');batch=get(V2/'batch-witness.json')
    groups={'batch':[r['key'] for rs in batch.values() for r in rs],
        'replay':[k for rs in out['matched_pairs'].values() for r in rs for k in r['keys']],
        'drift':[k for rs in out['drift'].values() for r in rs for k in r['keys']],
        'openKL':[k for r in kl['rows'] for k in r['directions']]}
    assert {g:len(set(ks)) for g,ks in groups.items()}=={'batch':256,'drift':64,'replay':64,'openKL':96}
    assert all(not set(ks)&ban for ks in groups.values())
    write('witnesses.json',out);write('open-kl-anchors.json',kl);write('witness-keys.json',groups)
    write('checks/witness-replacements.json',dict(events=events,forbidden_intersections={g:sorted(set(ks)&ban) for g,ks in groups.items()},
        assigned_count={g:len(ks) for g,ks in groups.items()},hashes=pins([wo,ko,BASE/'src/witnesses.py',V/'src/open_anchors.py',V2/'batch-witness.json',V2/'exclusions.json']),
        originals_reproduced=True,survivor_positions_preserved=True,open_distinct_prompts=48))
if __name__=='__main__':main()
