from paths import *
from importlib.metadata import version
def main():
    p=spec()
    for k,h in p['input_pins'].items():assert filehash(ROOT/k)==h,k
    files=read(ENG/'judge-oracle-reference-20261204/checks/assets.json')['base_files']
    assert objhash(files)==p['model']['base_manifest_sha256']
    for k,v in files.items():assert (ROOT/k).stat().st_size==v['bytes'] and filehash(ROOT/k)==v['sha256'],k
    save(RUN/'checks/asset-admission.json',dict(protocol=PIN,input_pins=len(p['input_pins']),model_manifest=objhash(files),files=files,env={k:version(k) for k in ('torch','transformers','peft','safetensors','tokenizers')},at=utc()))
if __name__=='__main__':main()
