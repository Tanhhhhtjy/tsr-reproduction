"""Extract static resources only. Never installs packages or downloads weights."""
import gzip
import hashlib
import io
import json
import shutil
import sys
import urllib.request
import zipfile
from assets import HERE, OLD, sha

if sys.argv[1:] == ['dev-tokenizer']:
    src=OLD/'model_metadata/M0'
    dst=HERE/'dev/tokenizer'
    dst.mkdir(exist_ok=True)
    for name in ('tokenizer_config.json','special_tokens_map.json'):
        shutil.copyfile(src/name,dst/name)
    with gzip.open(src/'tokenizer.json.gz','rb') as r, (dst/'tokenizer.json').open('wb') as w:
        shutil.copyfileobj(r,w)
    for p in sorted(dst.iterdir()):
        print(p.name,sha(p))
elif sys.argv[1:] == ['blind-template']:
    with urllib.request.urlopen('https://pypi.org/pypi/alpaca-eval/0.6.6/json',timeout=15) as r:
        url=next(f['url'] for f in json.load(r)['urls'] if f['filename'].endswith('.whl'))
    with urllib.request.urlopen(url,timeout=20) as r:
        wheel=r.read()
    digest=hashlib.sha256(wheel).hexdigest()
    assert digest=='8f4f218b8a1d7ef379491222e90f38446ca327930b51416d55306663cf85f28c'
    member='alpaca_eval/evaluators_configs/alpaca_eval_clf_gpt4_turbo/alpaca_eval_clf.txt'
    out=HERE/'resources/alpaca_eval_clf.txt'
    out.write_bytes(zipfile.ZipFile(io.BytesIO(wheel)).read(member))
    print('wheel',digest,'template',sha(out))
else:
    sys.exit('choose dev-tokenizer or blind-template')
