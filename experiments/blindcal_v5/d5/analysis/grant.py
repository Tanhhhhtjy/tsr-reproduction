"""Bind each individual signed handoff. No discovery, daemon or unapproved fallback."""
from pathlib import Path
import sys,argparse,datetime,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from guard import *
def create(opts):
    clear_devices();verify_pin()
    assert opts.source.resolve().parent==SPEC.parent
    assert 1<=opts.segment<=6 and (opts.segment==1)==(opts.mode=='d5')
    assert hashfile(opts.source)==opts.digest and opts.address in opts.source.read_text()
    assert re.search(r'(?<![0-9])'+str(opts.peer)+r'(?![0-9])',opts.source.read_text())
    def stamp(s):
        dt=datetime.datetime.fromisoformat(s)
        assert dt.tzinfo is not None
        return dt.timestamp()
    owners={}
    for pid in opts.owner:
        assert pid>1 and plasticity(pid)
        owners[str(pid)]=pidstart(pid)
    path=D/'grants'/f'{opts.segment:02d}-{opts.mode}-{opts.peer}.json'
    assert not path.exists()
    obj=dict(kind='socket',address=opts.address,peer=opts.peer,birth=pidstart(opts.peer),source=str(opts.source.resolve()),approval=opts.digest,
        owners=owners,mode=opts.mode,segment=opts.segment,d5=pin(),v5=hashfile(FIT/'v5/protocol.json'),start=stamp(opts.start),end=stamp(opts.end),reconnect=True)
    assert obj['end']>obj['start'] and time.time()<obj['end']
    write(path,obj)
    if obj['start']<=time.time():authority(path,opts.mode,opts.segment)
    print(path)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for name,typ in [('source',Path),('digest',str),('peer',int),('address',str),('start',str),('end',str),('mode',str),('segment',int)]:ap.add_argument('--'+name,type=typ,required=True)
    ap.add_argument('--owner',type=int,action='append',default=[])
    create(ap.parse_args())
