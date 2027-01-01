"""Cluster-only optional source check. No prompts or answers in the exported data."""
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(path):return json.loads(path.read_bytes())
def project(run,prior):
    pins=read(ROOT/'evidence-index.json')['files']
    def rows(name):
        data=(run/name).read_bytes()
        assert hashlib.sha256(data).hexdigest()==pins[name]
        return [json.loads(z) for z in data.splitlines()]
    assert hashlib.sha256(prior.read_bytes()).hexdigest()=='0b6b01d48a5248b15403570c3cf672c78e0282cfd232244609e7e5e9e46a669a'
    old=read(prior)
    out={'constraint_counts':old['constraint_counts'],'models':{},'contrasts':[],'margins':{}}
    for model in ['M1','A2s42','A2s43']:
        x=old['models'][model]
        out['models'][model]=dict(chars=x['open_chars'],legal=[int(b==1 and 0<a<=2500) for a,b in zip(x['open_chars'],x['open_eos'])],passed=x['passed'],math=x['math'])
    checks=read(ROOT/'verification/benchmark-stats.json')['per_model']
    for m in ['C5s42','C5s43']:
        iv=rows('results/ifeval/'+m+'.jsonl')
        gm=rows('results/gsm8k/'+m+'.jsonl')
        assert [r['n'] for r in iv]==out['constraint_counts']
        assert all(r['ok']==(r['n']==r['passed']) for r in iv)
        assert sum(r['ok'] for r in iv)==checks[m]['IFEval']['prompts']
        assert sum(r['exact'] for r in gm)==checks[m]['GSM8K']['correct']
        out['models'][m]=dict(passed=[r['passed'] for r in iv],math=[int(r['exact']) if r['parsed'] else -1 for r in gm])
    pairs=read(ROOT/'protocol.json')['blind']['pairs']+[['A2s42','M1'],['A2s43','M1']]
    out['contrasts']=pairs
    for j in ('J-Raw','J-PairCal'):
        obs=rows('results/judges/'+j+'.jsonl')+rows('reference/'+j+'.jsonl')
        rr={(z['left'],z['right'],z['q']):z for z in obs}
        assert len(rr)==len(obs)==2754
        out['margins'][j]=[]
        for left,right in pairs:
            z=[rr.pop((left,right,'open-%04d'%i)) for i in range(459)]
            l,r=out['models'][left],out['models'][right]
            chars=[v['chars']+sz for v,sz in zip(z,r['chars'])]
            legal=[int(v['valid_a']) for v in z]
            assert l.setdefault('chars',chars)==chars and l.setdefault('legal',legal)==legal
            assert [int(v['valid_b']) for v in z]==r['legal']
            assert all(v['score_valid'] and v['identical']==(v['d_ab'] is None and v['d_ba_oriented'] is None) for v in z)
            out['margins'][j].append([[v['d_ab'],v['d_ba_oriented']] for v in z])
        assert not rr
    return out
if __name__=='__main__':
    assert __debug__ and len(sys.argv)==3
    packed=project(*map(Path,sys.argv[1:]))
    path=ROOT/'verification/paired-numeric.json'
    assert read(path)==packed
    print('Numeric projection matches the sealed inputs.')
