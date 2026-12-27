"""Post-stop attribution on 32 unrelated fixtures. Does not access any development text or judgments."""
from pathlib import Path
from collections import Counter,defaultdict
import json,sys,os,hashlib
import numpy as np
from tokenizers import Tokenizer
assert sys.flags.isolated and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1]
def read(p):return json.loads((R/p).read_bytes())
def sha(p):return hashlib.sha256((R/p).read_bytes()).hexdigest()
def main():
    assert read('checks/independent.json')['route']=='STOP_INSTRUMENT'
    assert not (R/'raw/development.json').exists() and not (R/'checks/pairs.json').exists()
    c=read('private/control-key.json')
    text=read('inputs/instrument.json')
    raw=read('raw/instrument.json')['rows']
    tok=Tokenizer.from_file(str(R.parents[1]/read('protocol.json')['model']/'tokenizer.json'))
    assert tok.decode([9642])=='Yes' and tok.decode([2822])=='No'
    rows=[];changes=Counter()
    for r,y in zip(raw,text,strict=True):
        assert r['id']==y['id'];k=c[y['id']]
        assert r['raw_sha']==sha('raw/'+r['raw'])
        z=np.load(R/'raw'/r['raw'],allow_pickle=False)
        logit=(z.astype(np.uint32)*65536).view(np.float32)
        v=logit[0];second_id=int(np.argmax(np.where(v==np.max(v),-np.inf,v)))
        winner=int(v.argmax());gap=float(v[9642]-v[2822])
        assert v[winner]>v[second_id] and winner==9642 and second_id==2822 and v[second_id]>(np.delete(v,[winner,second_id])).max()
        yes=int(np.argmax(logit[1]));assert yes==791 and tok.decode([yes])=='The'
        item=r['citation'];a,b=item['chars']
        stripped=y['a'].rstrip('.')
        assert stripped+'.'==y['a'] and item['source']=='answer'
        naive=bool(k['expected']=='Y' and k['source']=='answer' and k['point'] in range(len(stripped)))
        citation=tok.decode([u['picked'] for u in r['steps'][:-1]])
        assert citation==stripped and a==0 and b==len(stripped)
        diff=[(j,u) for j,u in enumerate(r['steps']) if u['changed']]
        stop=0;inside=0
        for j,u in diff:
            orig=u['greedy']
            if j+1==len(r['steps']) and u['picked']==1 and tok.decode([orig])=='."':stop+=1
            elif j+1<len(r['steps']) and tok.decode([orig])==' answer':inside+=1
            else:raise AssertionError('unexpected path')
        changes.update(dict(period_quote=stop,word_replacement=inside))
        lib=np.load(R/'inputs/spans/instrument'/('%03d.npz'%r['index']),allow_pickle=False)['data']
        matching=lib[lib[:,6]==yes];reach=None;can=None;required=None
        if k['expected']=='Y':
            reach=(lib[:,0]==int(k['source']=='request'))&(lib[:,1]<=k['point'])&(lib[:,2]>k['point'])
            assert reach.any()
            can=bool(reach[lib[:,6]==yes].any())
            required=bool(reach[lib[:,6]==yes].all())
        rows.append(dict(id=r['id'],kind=k['group'],sample=k['k'],defective=k['expected']=='Y',
              gap=gap,Z=r['Z'],q=r['q_yes'],winner=winner,runner_up=second_id,first_quote=yes,
              trivial_copy_predicts_hit=naive,copy_equals_all_words=(citation==stripped),
              no_content_change_before_end=not inside,punctuation_change=bool(stop),n_allowed=int(len(lib)),
              n_allowed_after_first=int(len(matching)),n_requests_after_first=int(sum(matching[:,0]==1)),
              can_still_hit_after_first=can,hit_inevitable_given_first=required))
    grp={}
    for kind in ['all','sum','fact','omission','extra']:
        ss=[v for v in rows if kind=='all' or v['kind']==kind]
        pos=[v for v in ss if v['defective']];neg=[v for v in ss if not v['defective']]
        grp[kind]=dict(n=len(ss),all_words=sum(a['copy_equals_all_words'] for a in ss),
            trivial_hit=sum(a['trivial_copy_predicts_hit'] for a in pos),n_bad=len(pos),
            perfect_content_path=sum(a['no_content_change_before_end'] for a in ss),
            first_allows_request=sum(a['n_requests_after_first']>0 for a in ss),
            any_hit_possible_after_first=sum(a['can_still_hit_after_first'] for a in pos),
            required_hit_after_first=sum(a['hit_inevitable_given_first'] for a in pos),
            gap_range=[min(a['gap'] for a in ss),max(a['gap'] for a in ss)],
            yes_q_bounds=[min(a['q'] for a in ss),max(a['q'] for a in ss)],
            gap_medians=[float(np.median([v['gap'] for v in group])) for group in [pos,neg]])
    assert grp['all']['trivial_hit']==read('summary.json')['control']['totals']['positive_hit']
    assert sum(changes.values())==read('summary.json')['control_detail']['constrained_moves']
    out=dict(source=sha('raw/instrument.json'),code=sha(Path(__file__)),counterexample='Always object, copy all words of the answer until its final stop. No semantic judgement.',
       score_computed_before_constraint=True,changed_relative_to_conditional_argmax=changes,summary=grp,rows=rows)
    dest=R/'checks/control-path.json'
    if not dest.exists():
        with dest.open('x') as f:json.dump(out,f,sort_keys=True,indent=1);f.write('\n')
    assert read(dest)==out
    print('conditional path',changes)
    for k,v in grp.items():print(k,v)
if __name__=='__main__':main()
