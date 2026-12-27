from common import *
def main():
    index={}
    for f in OUT.rglob('*'):
        if not f.is_file():continue
        path=f.relative_to(OUT)
        if '__pycache__' in path.parts or 'lock' in f.name or f.name=='artifact-index.json':continue
        if path.parts[0] in ('model','private') and f.suffix=='.log':continue
        index[str(path)]=dict(sha256=fh(f),bytes=f.stat().st_size)
    save(OUT/'artifact-index.json',dict(utc=utc(),artifacts=index))
if __name__=='__main__':main()
