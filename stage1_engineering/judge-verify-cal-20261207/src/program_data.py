"""Render, solve from text, fence and bind finite training supply before sampling."""
from collections import Counter
from copy import deepcopy
import hashlib
import re
from rules import OLD,HOME,read,save,sha,pilot_ids
from data_audit import data_checks,bind_pairs
from fence_v2 import audit
from study import ident
from second import judge as archived_judge

def translate(text,mapping):
    regex=r'\b(?:'+'|'.join(map(re.escape,sorted(mapping,key=len,reverse=True)))+r')\b'
    return re.sub(regex,lambda m:mapping[m[0]],text)

def relabel(s, labels):
    row=s['rows'][0]
    old=list(dict.fromkeys(re.findall(r'\b(?:Blue|Gray|Gold|Rose)\b',row['question'])))
    if len(old)!=2 or len(set(labels))!=2:raise ValueError("label mapping")
    result=deepcopy(s);mapping=dict(zip(old,labels))
    if s['menu']:result['menu']=[mapping[x] for x in s['menu']]
    result['parent_source']=s['source']
    result['source']=ident('VerifyCal/2/relabel',s['source'],*labels)
    for r in result['rows']:
        r['question']=translate(r['question'],mapping)
        r['slots']=[translate(t,mapping) for t in r['slots']]
        r['value']=mapping[r['value']]
        r['id']=ident('view',result['source'],r['variant'])
    return result

def label_pair_in_question(q):
    grammars=(r'A tag is (\w+) exactly when .+? Otherwise it is (\w+)\.',
              r'Above \d+ use (\w+); at or below it use (\w+)\.',
              r'For the JSON record below use (\w+) exactly when .+? otherwise use (\w+)\.')
    for pattern in grammars:
        match=re.match(pattern,q)
        if match:return match.groups()

def solve(q,t):
    from rule_families import new_question
    from rule_solver import verify_new
    if new_question(q):return verify_new(q,t)
    pair=label_pair_in_question(q)
    if pair:
        from rule_solver import check_pair
        check_pair(*pair)
        m=dict(zip(pair,['Blue','Gray']))
        good,claim,style=archived_judge(translate(q,m),translate(t,m))
        return good,{v:k for k,v in m.items()}.get(claim,claim),style
    return archived_judge(q,t)

def main():
    from rule_families import label_assignment,make_families,family_evidence
    old=read(OLD/'private/train-truth.json')
    sources=[];labels=Counter()
    for s in old:
        if s['family'] in ('both','priority','schema'):
            names=label_assignment(s['family'],s['index'],s['attempt'])
            labels.update(['|'.join(names)])
            sources.append(relabel(s,names))
        else:sources.append(s)
    extra=make_families(sources)
    all_rows=sources+extra
    if len(extra)!=192 or len(all_rows)!=576:raise ValueError("supply")
    verify=data_checks(all_rows,solve)
    proof=family_evidence(all_rows,solve)
    if len({s['source'] for s in all_rows})!=576:raise ValueError("source identity")
    pairs,packet=bind_pairs(all_rows)
    save("data/train-sources.json",all_rows);save("data/train-pairs.json",pairs)
    save("data/train-directions.json",packet);save("data/pilot.json",pilot_ids(all_rows))
    save("checks/training-data.json",dict(**verify,**proof,unchanged_numeric=192,relabeled_original=192,
         distinct_parent_mapping=len({s['parent_source'] for s in sources if 'parent_source' in s}),
         original_discrete_mapping_counts=labels,new_nonmonotonic=192,supervised_texts_generated=0,
         source_input_sha256=sha(OLD/'private/train-truth.json')))
    audit(all_rows)

if __name__=="__main__":main()
