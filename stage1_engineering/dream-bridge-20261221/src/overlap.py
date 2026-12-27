"""Do not add two nine-case narratives. Verify their intersection by existing question and answer bindings."""
from pathlib import Path
import json,sys,os,hashlib,collections
assert sys.flags.isolated and __debug__ and not os.environ.get('CUDA_VISIBLE_DEVICES')
R=Path(__file__).resolve().parents[1];P=R.parents[1];E=R.parent;C=R/'checks'
def h(f):return hashlib.sha256(f.read_bytes()).hexdigest()
pins={}
def read(f,expected=None):
    z=h(f)
    if expected is not None:assert z==expected
    pins[str(f.relative_to(P))]=z
    return json.loads(f.read_bytes())
def main():
    m=E/'dream-short-reject-20261216/SHA256SUMS'
    pins[str(m.relative_to(P))]=h(m)
    assert h(m)=='bd960fc75e950147b3c4a1581d32d3d139525f64eb91e5ef9c35ec5d2ac79749'
    mm={name.removeprefix('./'):k for k,name in (l.split(maxsplit=1) for l in m.read_text().splitlines())}
    old=read(m.parent/'checks/used.json',mm['checks/used.json'])['primary']
    summary=read(R/'summary.json')
    active=lambda f:read(C/f,summary['files'][f])
    source=active('cross-rows.json');grp=active('archived-139.json')
    ix={int(x['id']):x for x in old};tab={x['i']:x for x in grp}
    assert len(ix)==len(tab)==139 and set(ix)==set(tab)
    label=lambda v:v if v in ("YY","NN") else "?"
    for i,t in tab.items():
        u=ix[i];o=source[i]['D1']
        assert (u['h'],u['r'],u['d'],u['hv'],u['rv'])==(o['h'],o['r'],o['d'],label(t['H']),label(t['R']))
        assert u['stratum']==('R_short'if o['d']>100 else 'H_short'if o['d']< -100 else 'near')
    def old_gate(i):return ix[i]['stratum']=='R_short' and ix[i]['hv']=='NN'and ix[i]['rv']=='YY'
    def new_gate(i):
        r=tab[i]
        return r['H']==r['B']=='NN'and r['R']=='YY'and r['HK']==r['BK']=='-'
    before=set(filter(old_gate,ix));after=set(filter(new_gate,tab))
    assert all(tab[i]['HK']=='-' and tab[i]['dpos'] for i in before)
    assert len(before)==len(after)==9
    assert all( (source[i]['D1']['d']>100)==(i in before) for i in after)
    joint=before&after
    def stats(ids):
        return dict(n=len(ids),dpos=sum(tab[i]['dpos']for i in ids),strata=collections.Counter(ix[i]['stratum']for i in ids),direction_B=collections.Counter(tab[i]['BK']for i in ids))
    result=dict(script=h(Path(__file__)),inputs=pins,n=len(ix),prior=stats(before),now=stats(after),overlap=stats(joint),old_only=stats(before-after),new_only=stats(after-before),union=len(before|after))
    out=C/'overlap.json'
    if not out.exists():
        with out.open('x') as g:json.dump(result,g,indent=1,sort_keys=True);g.write('\n')
    assert json.loads(out.read_bytes())==result
    print({k:v for k,v in result.items() if k not in ('script','inputs')})
if __name__=='__main__':main()
