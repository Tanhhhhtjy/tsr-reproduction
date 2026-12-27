from common import *
from scalar import serialize
from transformers import AutoTokenizer
def main():
    c=get_contract()
    assets=read(HOME/'amended-run/checks/asset-admission.json')['files'];verified={}
    for k,a in assets.items():
        path=ROOT/k
        if path.parent.resolve()!=MODEL.resolve():continue
        assert path.stat().st_size==a['bytes'] and fh(path)==a['sha256'];verified[k]=a
    assert any(k.endswith('.safetensors') for k in verified)
    tok=AutoTokenizer.from_pretrained(MODEL,local_files_only=True,trust_remote_code=False); n=0
    for mode in 'QCXR':
        ids=serialize(c,tok,mode,'Neutral example.' if mode in 'QX' else '','Ordinary answer.' if mode!='Q' else '')
        for i in range(2 if mode=='R' else 6):
            assert tok.encode(tok.decode(ids,skip_special_tokens=False)+str(i),add_special_tokens=False)==ids+[15+i];n+=1
    save(OUT/'checks/assets.json',dict(utc=utc(),model_files=verified,token_layout_checks=n,status='PASS',protocol_sha256=fh(OUT/'screen-protocol.json')))
if __name__=='__main__': main()
