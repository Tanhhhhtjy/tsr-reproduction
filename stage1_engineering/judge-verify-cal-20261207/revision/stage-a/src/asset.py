from common import *
def main():
    assets=read(ENG/'judge-oracle-reference-20261204/checks/assets.json')['base_files']
    model=read(HIST/'protocol-draft.json')['model']
    assert digest(assets)==model['manifest']
    for f,v in assets.items():assert (ROOT/f).stat().st_size==v['bytes'] and sha(ROOT/f)==v['sha256']
    seal(P/'assets.json',dict(manifest=model['manifest'],files=assets))
if __name__=='__main__':main()
