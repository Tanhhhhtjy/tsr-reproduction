"""Launch a PR1 entry with Python isolated mode and explicit trusted import roots."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import sys
if not sys.flags.isolated:raise RuntimeError('isolated runtime required')
base=Path(__file__).resolve().parents[1]
snap=base/'src/frozen'
mode=sys.argv[1]
sys.path[:0]=[str(snap/'src'),str(snap/'third_party/TSR/alignment-handbook/src')]
if mode in ('run_sft','run_dpo'):
    # Linux abstract sockets leave no NFS directory entry for the worker manager to unlink.
    import multiprocess.connection as ipc
    original_address=ipc.arbitrary_address
    def worker_address(family):
        if family=='AF_UNIX':return b'\0tsr-stage1-'+os.urandom(16).hex().encode()
        return original_address(family)
    ipc.arbitrary_address=worker_address
    rank_cache=Path(os.environ['TSR_RANK_CACHE_ROOT'])/('rank-'+str(int(os.environ['LOCAL_RANK'])))
    rank_cache.mkdir(parents=True,exist_ok=True)
    os.environ['HF_DATASETS_CACHE']=str(rank_cache)
    import datasets
    from datasets import load_dataset as load
    def static_dataset(path_or_id,*args,**kwargs):
        if str(path_or_id)=='openai_humaneval':
            path=base/'aux-data/openai_humaneval/test.jsonl'
            if hashlib.sha256(path.read_bytes()).hexdigest()!='1d49078ba3e2b196b9344535bef34a43021f038fad9561d6ee7c53450609a6a2':
                raise ValueError('HumanEval auxiliary data changed')
            return load('json',data_files={'test':str(path)},split=kwargs['split'])
        candidate=Path(path_or_id)
        if candidate.is_absolute() and candidate.is_relative_to(base) and candidate.is_dir():
            # Only static data files are supplied to the JSON loader. Native split order and contents are retained.
            if args and args[0] is not None:raise ValueError('unexpected data config')
            if candidate.name=='sft_data':
                files={k:[str(candidate/n) for n in names] for k,names in {
                    'train':['eft_train.jsonl','ift_train.jsonl'],'test':['ultrachat_test.json']}.items()}
            else:
                files={'train':str(candidate/'train.json')}
            return load('json',data_files=files,**kwargs)
        raise ValueError('unbound dataset source '+str(path_or_id))
    datasets.load_dataset=static_dataset
    native=snap/'third_party/TSR/alignment-handbook/scripts'/(mode+'.py')
    entry=snap/'src/rank_training.py'
    sys.argv=[str(entry),str(native),*sys.argv[2:]]
elif mode in ('tsr_shard','build_pairs'):
    if mode=='tsr_shard':
        import pynvml
        from vllm.platforms import cuda as vllm_cuda
        identifier=os.environ['CUDA_VISIBLE_DEVICES']
        if not identifier.startswith('GPU-') or ',' in identifier:raise ValueError('one full GPU UUID required per inference shard')
        pynvml.nvmlInit()
        try:
            handle=pynvml.nvmlDeviceGetHandleByUUID(identifier)
            physical=pynvml.nvmlDeviceGetIndex(handle)
            if pynvml.nvmlDeviceGetUUID(handle)!=identifier:raise RuntimeError('NVML UUID mismatch')
        finally:pynvml.nvmlShutdown()
        def nvml_ordinal(logical=0):
            if logical!=0:raise ValueError('unexpected logical GPU for single-device worker')
            return physical
        # vLLM 0.6.4's metadata queries assume int(CUDA_VISIBLE_DEVICES). CUDA stays pinned to the UUID.
        vllm_cuda.device_id_to_physical_device_id=nvml_ordinal
        print('CUDA UUID',identifier,'NVML physical index',physical,flush=True)
    if mode=='tsr_shard' and os.environ.get('TSR_VLLM_CPU_OFFLOAD_GIB'):
        import functools
        import vllm
        offload=float(os.environ['TSR_VLLM_CPU_OFFLOAD_GIB'])
        if not 0<offload<=16:raise ValueError('invalid hardware offload amount')
        vllm.LLM=functools.partial(vllm.LLM,cpu_offload_gb=offload)
        print('vLLM hardware adaptation cpu_offload_gb',offload,flush=True)
    entry=snap/'src'/(mode+'.py')
    sys.argv=[str(entry),*sys.argv[2:]]
else:raise ValueError('unsupported entry')
runpy.run_path(str(entry),run_name='__main__')
