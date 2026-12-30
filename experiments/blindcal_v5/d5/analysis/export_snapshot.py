"""Build an allowlisted offline audit package. No raw requests, responses, weights or logs."""
from pathlib import Path
import hashlib,subprocess,tempfile,sys,tarfile,json,io,os,shutil
A=Path(__file__).resolve().parent; D=A.parent; E=D.parent; J=E/'fit/v5'
repo=E.parents[1]/'tsr-reproduction';rel=Path('experiments/blindcal_v5')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def git(*args):return subprocess.check_output(['git','-C',str(repo),*map(str,args)])
def check_repo():
    assert git('branch','--show-current').strip()==b'exp/judge-tjy'
    assert git('rev-parse','main').strip()==b'823d2d7264bf441ce8b0c6f43813355319401c1e'
    for k,h in json.loads((D/'checks/immutable-history.json').read_bytes()).items():assert sha(E/k)==h,k
def files(live=False,formal=True):
    paths=[D/'REPRODUCE.md']
    for top in D,J:
        paths+=[top/'protocol.json',top/'freeze.json']
        p=json.loads((top/'protocol.json').read_bytes())
        for name,h in p['runtime'].items():
            path=top/'src'/name
            assert sha(path)==h and path.suffix in ('.py','.sh','.json')
            paths.append(path)
        paths.extend(p for p in (top/'checks').glob('*.json') if p.name!='initial-supply.json')
        paths.extend(p for p in (top/'analysis').iterdir()if p.suffix in ('.py','.sh'))
    paths.extend([A/'freeze-verification.json',A/'stop-fixtures.json',A/'double-release-test.json',A/'resources-before.json',J/'analysis/continuation-check.json'])
    if live:
        paths+=[A/'verified.json',A/'lease-check-01.json',A/'g1-breakdown.json',A/'closed.json',D/'summary.json',D/'lease-final.json',D/'resource-ledger.json',
                D/'seals/check-blind.json',E/'D5_SUMMARY.json',E/'D5_REPORT.md']
        if (D/'signals/stop.json').exists():paths.append(D/'signals/stop.json')
        result=json.loads((D/'summary.json').read_bytes())
        if result['route']=='FIT_AFTER_CONFIRMED_HANDOFF' and formal:
            paths.extend([E/'FIT_V5_SUMMARY.json',E/'FIT_V5_REPORT.md',J/'analysis/index.json',J/'analysis/resource.json'])
            if json.loads((E/'FIT_V5_SUMMARY.json').read_bytes())['fit_admitted']:
                paths.extend(J/'analysis'/name for name in ['train-chain.json','gatecard.json','reference_consistency.json',
                    'variant_readback.json','fit_descriptives.json'])
    out={}
    for p in paths:
        assert p.is_file() and not p.is_symlink() and p.stat().st_size<1000000,p
        k=p.relative_to(E)
        assert k not in out and set(k.parts).isdisjoint({'training','raw','work','inputs','private'}),p
        if p.suffix=='.json':
            obj=json.loads(p.read_bytes())
            def walk(o):
                if isinstance(o,dict):
                    sensitive={'question','messages','content','candidates','gold','instruction','answer','prompt_text','user_text'}&o.keys()
                    if sensitive:
                        assert sensitive=={'candidates'} and k==Path('fit/v5/checks/people.json')and len(o['candidates'])==64 and int(o['candidates'],16)>0,(k,'unexpected field',sensitive)
                    for x in o.values():walk(x)
                if isinstance(o,list):
                    for x in o:walk(x)
            walk(obj)
        out[k]=sha(p)
    return out
def verify(root,expected,live=True):
    actual={p.relative_to(root):sha(p) for p in root.rglob('*')if p.is_file()}
    assert actual==expected,(set(expected)-set(actual),set(actual)-set(expected))
    cmd=[sys.executable,'-IBu',root/'d5/analysis/check_delivery.py']
    checks=[json.loads(subprocess.check_output(cmd).decode())]if live else [subprocess.check_output(cmd+['--static']).decode().strip()]
    checks.append(json.loads(subprocess.check_output([sys.executable,'-IBu',root/'fit/v5/analysis/test_relay.py'])))
    assert checks[-1]==json.loads((root/'fit/v5/analysis/continuation-check.json').read_bytes())
    if live and (root/'FIT_V5_SUMMARY.json').is_file():
        checks.append(json.loads(subprocess.check_output([sys.executable,'-IBu',root/'fit/v5/analysis/check_fit.py','--public-archive'])))
        if (root/'fit/v5/analysis/gatecard.json').exists():
            checks.append(json.loads(subprocess.check_output([sys.executable,'-IBu',root/'fit/v5/analysis/gatecard.py'])))
            assert checks[-1]['route']==checks[-2]['check']['route']
    return checks
def main():
    check_repo();cmd=sys.argv[1];assert cmd in ('test','test-d5','export','verify-commit')
    live=cmd!='test';manifest=files(live,cmd!='test-d5')
    with tempfile.TemporaryDirectory(dir=A)as temp:
        root=Path(temp)/rel
        if cmd=='verify-commit':
            obj=git('archive','--format=tar','HEAD',rel)
            with tarfile.open(fileobj=io.BytesIO(obj))as stream:
                assert all((x.isfile()or x.isdir())and '..'not in Path(x.name).parts and not x.name.startswith('/')for x in stream.getmembers())
                stream.extractall(temp,filter='data')
            checks=verify(root,manifest)
            changed=git('diff-tree','--no-commit-id','--name-only','-r','HEAD').decode().splitlines()
            assert set(changed)=={str(rel/k) for k in manifest}
            assert not git('status','--porcelain','--',rel)
            line=dict(branch='exp/judge-tjy',commit=git('rev-parse','HEAD').decode().strip(),main=git('rev-parse','main').decode().strip(),
                      files=len(manifest),detached_archive=True,checked=checks,hashes={str(k):v for k,v in manifest.items()})
            dest=A/'git-snapshot-verification.json'
            b=(json.dumps(line,sort_keys=True,indent=2)+'\n').encode()
            if dest.exists():assert dest.read_bytes()==b
            else:dest.write_bytes(b)
        else:
            for f in manifest:
                (root/f).parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(E/f,root/f)
                if f.suffix=='.sh':(root/f).chmod(0o700)
            verify(root,manifest,live)
            if cmd=='export':
                assert not (repo/rel).exists() and not git('status','--porcelain')
                shutil.copytree(root,repo/rel)
                verify(repo/rel,manifest)
    print(json.dumps(dict(action=cmd,files=len(manifest),ok=True)))
if __name__=='__main__':main()
