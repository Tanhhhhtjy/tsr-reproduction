from pathlib import Path
import json,hashlib,datetime,concurrent.futures
def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(4194304),b''):h.update(b)
    return h.hexdigest()
manifest=json.load(open('../judge-oracle-reference-20261204/checks/assets.json'))
assert manifest['base_manifest_sha256']=='958bba2505d1a1125aed8ac5306e00a35c3113a2af7152b8eb1e6dced2201c47'
def verify(f):
    assert f.startswith('engineering/judge-visibility-probe-20261129/assets/qwen/')
    s=sha(Path('../..')/f)
    assert s==manifest['base_files'][f]['sha256'],f
    return f,s
with concurrent.futures.ThreadPoolExecutor(4) as executor: files=dict(executor.map(verify,manifest['base_files']))
Path('resumed/weights.json').write_text(json.dumps(dict(sha256=manifest['base_manifest_sha256'],files=files,utc=datetime.datetime.now(datetime.timezone.utc).isoformat()),indent=2)+'\n')
print(len(files))
