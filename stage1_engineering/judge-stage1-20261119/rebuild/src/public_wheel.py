"""Download a pinned ABI wheel direct from the server and verify the PyPI SHA-256."""
import sys,hashlib,datetime
from pathlib import Path
import requests
assert sys.flags.isolated
b=Path(__file__).resolve().parents[1]
with requests.Session() as session:
    session.trust_env=False
    request=session.get('https://pypi.org/pypi/vllm/0.6.4.post1/json',timeout=15);request.raise_for_status()
    wheel=next(w for w in request.json()['urls'] if w['filename']=='vllm-0.6.4.post1-cp38-abi3-manylinux1_x86_64.whl')
    out=b/'staging'/wheel['filename'];part=out.with_suffix('.partial')
    link='https://mirrors.huaweicloud.com/repository/pypi'+wheel['url'].split('pythonhosted.org',1)[1]
    with session.get(link,stream=True,timeout=(8,30)) as response:
        response.raise_for_status()
        with part.open('wb') as f:
            for data in response.iter_content(1<<20):f.write(data)
    sha=hashlib.sha256(part.read_bytes()).hexdigest()
    if sha!=wheel['digests']['sha256'] or part.stat().st_size!=wheel['size']:raise ValueError('wheel did not match PyPI')
    part.replace(out)
    print(datetime.datetime.now().astimezone().isoformat(),wheel['filename'],link,sha,wheel['size'])
