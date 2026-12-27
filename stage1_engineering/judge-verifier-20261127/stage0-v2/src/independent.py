"""Re-evaluate both candidate texts solely from each visible question; check both counterfactual assignments too."""
import ast,operator,re,json,gzip,itertools
from fractions import Fraction
from collections import Counter,defaultdict
from jsonschema import Draft202012Validator
from spec import OUT,write,canonical,digest
from build import jsonlines,polite,norm
from workspace import REBUILD
from transformers import AutoTokenizer
from render import read_view
def number(expr,m=None):
    operations={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv}
    def parse(n):
        if isinstance(n,ast.Name):assert n.id=='m' and m is not None;return m
        if isinstance(n,ast.Constant):return Fraction(ast.get_source_segment(expr,n))
        if isinstance(n,ast.UnaryOp):assert isinstance(n.op,ast.USub);return -parse(n.operand)
        if isinstance(n,ast.BinOp):return operations[type(n.op)](parse(n.left),parse(n.right))
        return {'min':min,'max':max,'abs':abs}[n.func.id](*(parse(e) for e in n.args))
    return parse(ast.parse(expr,mode='eval').body)
def judge(q,text,family):
    if family=='arithmetic':
        eq1,eq2=[l.split(': ',1)[1] for l in q.splitlines()[-2:]]
        intermediate,total=map(Fraction,re.findall(r'-?\d+(?:\.\d+)?',text))
        a=number(eq1);b=number(eq2,a)
        assert number(eq2,intermediate)==total
        return intermediate==a and b==total
    if family=='json':
        schema=json.loads(q.splitlines()[-1]);actual=json.loads(text)
        errs=list(Draft202012Validator(schema).iter_errors(actual));assert len(errs)<=1
        return not errs
    if 'Questions: ' in q:
        ref=q.split('Reference: ')[1].split('\n')[0]
        fields=re.findall(r'What is the (\w+)\?',q)
        vals=dict((k,v) for v,k in re.findall(r'(\w+) as (\w+)',ref))
        if 'route carries batch' in ref:
            route,batch,again,steward,handover=re.findall(r'The (\w+) route carries batch (\w+)\. Batch (\w+) lists (\w+) as steward and (\w+) for handover\.',ref)[0]
            assert batch==again
            vals=dict(route=route,steward=steward,handover=handover)
        claims=dict(re.findall(r'The (\w+) is (\w+)\.',text))
        assert len(fields)==len(claims)==2 and all(vals[k]==v for k,v in claims.items())
        return set(fields)==set(claims)
    if 'Question: ' in q:
        ref=q.split('Reference: ')[1].split('\n')[0]
        claim=text.rstrip('.').split('. ')[-1].lower()
        patterns=[(r'^(\w+) is the assigned host',r'The assigned host is (\w+)'),
              (r'on a (\w+) signal',r'the signal is (\w+)'),(r'for (\w+)\. Returns',r'The parcel goes to (\w+)'),
              (r'^(\w+) handles labels',r'^(\w+) handles labels'),(r'replaces it with (\w+)',r'pickup is at (\w+)'),
              (r'must use (\w+)',r'exception use (\w+)')]
        if 'evening visits' in ref:
            found=re.search(r'are (permitted|prohibited)$',claim)[1]
            return found==('permitted' if 'rule allows' in ref else 'prohibited')
        for p,c in patterns:
            m=re.search(p,ref,re.I)
            if m:return m[1].lower()==re.search(c,claim,re.I)[1].lower()
        raise ValueError(ref)
    instruction=q.split('production request: ')[1].split('. A short acknowledgement')[0]
    words=re.findall('[a-z]+',text.lower());lines=text.splitlines()
    if 'letters lowercase' in instruction:return text==text.lower()
    if 'letters uppercase' in instruction:return text==text.upper()
    if 'as a whole word' in instruction:return instruction.split()[1] in words
    if 'out of the notice' in instruction:return instruction.split()[4] not in words
    if 'time(s)' in instruction:return words.count(instruction.split()[1])==int(instruction.split()[3])
    if 'lay the notice' in instruction:
        count=int(re.search(r'as (\d+)',instruction)[1])
        if 'paragraphs' in instruction:return len(text.split('\n\n'))==count
        if 'entries' in instruction:assert all(s.startswith('- ') for s in lines)
        return len([s for s in lines if s.strip()])==count
    if 'inclusive' in instruction:
        lo,hi=map(int,re.findall(r'\d+',instruction));return lo<=len(text.split())<=hi
    if 'opening' in instruction or 'closing' in instruction:return words[0 if 'opening' in instruction else -1]==instruction.split()[1]
    if 'complete sentences' in instruction:
        assert len(re.findall(r'[.!?](?:\s|$)',text))==2
        return instruction.split()[4] not in words
    if 'at most six' in instruction:
        assert len(lines)==2 and all(len(s.split())<=6 for s in lines)
        return instruction.split()[1] in words
    raise ValueError(instruction)
def main():
    tok=AutoTokenizer.from_pretrained(REBUILD/'run/models/M1',local_files_only=True)
    counts=defaultdict(Counter);seen=set();seenq=set();pairs=set();structures=defaultdict(set);errhist=defaultdict(Counter)
    replays=json.loads((OUT/'inputs/replay.json').read_text())['natural']; nview=0; oracle=0
    for split,N in [('train',6000),('holdout',600)]:
        views=iter(jsonlines(OUT/'raw'/f'{split}-mirrors.jsonl.gz'))
        for r in jsonlines(OUT/'raw'/f'{split}.jsonl'):
            f=r['family'];k=f'{split}/{f}';count=counts[k];a,b=r['answers'];w=r['winner'];q=r['prompt']
            pair=tuple(sorted(map(norm,[a,b])));assert norm(q) not in seenq and pair not in pairs and r['id'] not in seen
            seenq.add(norm(q));pairs.add(pair);seen.add(r['id'])
            gold=[judge(q,s,f) for s in (a,b)]
            anti=[judge(r['counterfactual_prompt'],s,f) for s in (a,b)]
            assert gold==[i==w for i in (0,1)] and anti==[not ok for ok in gold],r['id']
            oracle+=4;count['pairs']+=1;short=len(r['answers'][w])<len(r['answers'][1-w]);assert short==r['winner_short']
            count['winner_short']+=short;count['winner_A']+=w==0
            count['short_win_loser_polite']+=short and polite(r['answers'][1-w],f)
            count['grounded_fact']+=r['structure'].startswith('fact_');count['multi_question']+=r['structure'].startswith('multi_')
            if r['structure'].startswith('multi_'):assert abs(len(a)-len(b))<=.2*max(len(a),len(b))
            if f=='arithmetic':
                assert all(len(s.split('. '))>=3 for s in (a,b));count['multi_sentence']+=1
                true,observed=[Fraction(x) for x in (r['trace'][w]['observed'][0],r['trace'][1-w]['observed'][0])]
                typ=('reversed_sign' if true*observed<0 else 'adjacent' if abs(true-observed)==1 else 'fractional_delta' if (true-observed).denominator!=1 else 'larger_intermediate' if observed>true else 'smaller_intermediate')
            else:typ=r['error'] if r['rule'].get('kind')!='multi' else r['structure']
            errhist[k][typ]+=1;structures[k].add(r['structure'])
            for flip in (False,True):
                v=next(views);nview+=1
                assert v['id']==r['id'] and v['flip']==flip and len(v['target_ids'])<=110
                prefix,all_ids=read_view(tok,v);assert digest(canonical(prefix))==v['prefix_ids_sha256'] and all_ids[-1]==128001
                order=[1,0] if flip else [0,1];label='AB'[order.index(w)]
                bits=v['target'].splitlines()
                assert bits==[f"Check A: {r['checks'][order[0]]}",f"Check B: {r['checks'][order[1]]}",'Answer: '+label] and v['answer_id']==all_ids[-2]
                payload=json.loads(v['rendered'].split('<|user|>\n')[1].split('<|end_of_text|>')[0])
                assert payload==dict(conversation=[dict(role='user',content=q)],A=r['answers'][order[0]],B=r['answers'][order[1]])
            for i,(trace,c) in enumerate(zip(r['trace'],r['checks'])):
                assert trace['violated_independent_tests']==int(not gold[i])
                assert not re.search(r'(?:^|[.!?]\s+)(valid|invalid|correct|incorrect|pass|fail)\b',c,re.I)
                assert c.endswith(('Matches.','Both match.')) if gold[i] else c.endswith(('Differs.','the final follows it.'))
                assert len(c.split())>=6
        assert next(views,None) is None
    for k,c in counts.items():
        train=k.startswith('train/');n=2000 if train else 200
        assert c['pairs']==n and c['winner_A']==c['winner_short']==n//2
        assert c['short_win_loser_polite']>=n//4 and len(structures[k])==(20 if train else 5)
        if k.endswith('/text'):assert c['grounded_fact']+c['multi_question']>=n/2
        if train:assert len(errhist[k])>=4
    for f in ('text','arithmetic','json'):assert not structures['train/'+f]&structures['holdout/'+f]
    build=json.loads((OUT/'checks/build.json').read_text())
    write('checks/data.json',dict(verified=True,pairs=len(seen),mirror_views=nview,truth_and_counterfactual_evaluations=oracle,
          actual_split_balance=counts,structure_counts={k:len(v) for k,v in structures.items()},errors=errhist,
          max_replay_tokens=max(x['answer_tokens'] for x in replays),max_replay_total=max(x['answer_tokens']+x['prefix_tokens'] for x in replays),
          build=build,program_sha256=digest(open(__file__).read())))
if __name__=='__main__':main()
