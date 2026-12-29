"""CPU-only isolated synthetic test of the actual frozen worker flush function and full replay."""
import sys,ast,tempfile,contextlib,io
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from scope3 import *
import cache3,layout,audit_sampling,torch
from safetensors.torch import save as tensor_bytes

def task():
    clear_devices()
    cpu=V3/'recovery'
    f=HERE/'measure_worker.py'
    assert hashfile(f)==read(cpu/'initial-failure.json')['worker_sha']
    tree_code=ast.parse(f.read_bytes())
    func,=[a for a in ast.walk(tree_code) if isinstance(a,ast.FunctionDef) and a.name=='flush']
    assert not torch.cuda.is_initialized()
    count={}
    with tempfile.TemporaryDirectory(prefix='synthetic-only-',dir=cpu) as root:
        root=Path(root)
        cache3.RUN=audit_sampling.RUN=root
        (root/'records').mkdir()
        k=0
        for stage,kind in ((T,'Q'),(V,'C'),(U,'B_obj'),(U,'B_open')):
            if stage in count:continue
            (root/'raw'/stage).mkdir(parents=True)
            (root/'inputs'/stage).mkdir(parents=True)
            (root/'seals').mkdir(exist_ok=True)
            items={}
            for j in range(34):
                key=idh(['CPU fixture',j,stage]);ids=[1,2,3,4];mask=[1,1,0,1]
                items[key]=dict(ids=ids,mask=mask,kind=('B_open' if j%2 and stage==U else kind),
                                 sha=layout.signature(ids,mask),seed=None)
            man=cache3.make_batches(stage,items)
            assert cache3.inputs(stage)==items
            assert len(man['batches'])==2
            for rank,gid in enumerate(man['order']):
                ctx={**globals(),'rank':rank,'lease':'CPU-fixture','D':root}
                exec(compile(ast.Module([func],[]),str(f),'exec'),ctx)
                batch=man['batches'][gid]
                dest=root/'raw'/stage/gid
                dest.mkdir(exist_ok=True)
                (dest/'claim').write_text('CPU fixture')
                stubs=[]
                for key in batch['keys']:
                    tensor=torch.zeros((1,152064),dtype=torch.bfloat16,device='cpu')
                    tensor[0,layout.END[0]]=1.
                    stubs.append((key,dict(ids=[layout.END[0]],stop='EOS',temperature=0.,layout=items[key]['sha'],
                         seed=None,cap=batch['cap'],physical=4,attended=3),tensor))
                meta=dict(stage=stage,batch=gid,n=batch['n'],lease='CPU-fixture',uuid=UIDS[rank],rank=rank,
                          seconds=0,input=batch['sha'],adapter=True)
                with contextlib.redirect_stdout(io.StringIO()):
                    assert ctx['flush'](dest,stubs,meta)==batch['n']
                assert not list(dest.glob('*.partial'))
                k+=1
            assert cache3.seal(stage)
            mat,total=audit_sampling.replay(stage,lambda key,item,row,x:len(row['ids']))
            assert total['all_rows'] and total['requests']==34 and total['tokens']==34
            count[stage]=len(mat)
        assert k==6 and not torch.cuda.is_initialized()
    assert not root.exists()
    ret=dict(synthetic=True,frozen_source=hashfile(f),cpu_fixture_sha=hashfile(__file__),fixture_batches=k,temporary_only=True,
        test_rows=count,torch_cuda_initialized=False,real_generation=0,passed=True)
    write(cpu/'io-e2e.json',ret)
    print(compact(ret))
if __name__=='__main__':task()
