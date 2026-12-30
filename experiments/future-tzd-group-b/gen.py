"""One pinned card per process. Generate only from a prompt file, no solutions."""
import argparse,os,time,sys
from common import *
def main():
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('manifest')
    p.add_argument('arm')
    p.add_argument('model',choices=['M1','Mf1'])
    p.add_argument('part',type=int)
    p.add_argument('parts',type=int)
    p.add_argument('--cap',type=int,default=512)
    p.add_argument('--greedy',action='store_true')
    p.add_argument('--adapter',type=Path)
    p.add_argument('--batch',type=int,default=512)
    p.add_argument('--context',type=int,default=2048)
    args=p.parse_args()
    from one_gpu import prepare
    t=time.monotonic()
    torch=prepare()
    import vllm
    from transformers import AutoTokenizer
    assert 0<=args.part<args.parts
    jobsfile=args.directory/(args.manifest+'.jsonl')
    jobs=lines(jobsfile)[args.part::args.parts]
    folder=args.directory/args.arm
    folder.mkdir(parents=True,exist_ok=True)
    f=folder/f'part-{args.part:02d}.jsonl'
    assert not f.exists() and jobs
    model=Path(os.environ['TSR_HOME'])/'models'/args.model
    tok=AutoTokenizer.from_pretrained(str(model),local_files_only=True)
    chats=[tok.apply_chat_template([dict(role='system',content=j['system']),dict(role='user',content=j['user'])],tokenize=False,add_generation_prompt=True) for j in jobs]
    # Match the repository's chat string path; vLLM adds any tokenizer BOS consistently.
    limits=[len(tok.encode(c)) for c in chats]
    print('Jobs',len(jobs),'max input',max(limits),flush=True)
    assert max(limits)+args.cap<=args.context
    settings=dict(ENGINE,max_model_len=args.context, max_num_seqs=320,
                  gpu_memory_utilization=.72,num_gpu_blocks_override=30720)
    engine=vllm.LLM(model=str(model),**settings)
    extra={}
    if args.adapter:
        from lowrank import merge
        lm=engine.llm_engine.model_executor.driver_worker.model_runner.model
        extra=merge(lm,args.adapter,args.model)
    ready=time.monotonic()
    print('READY',args.arm,len(jobs),round(ready-t,2))
    tmp=f.with_suffix('.partial')
    with tmp.open('w',encoding='utf8') as out:
        for start in range(0,len(jobs),args.batch):
            chunk=jobs[start:start+args.batch]
            params=[vllm.SamplingParams(temperature=0.0 if args.greedy else 1.0,top_p=1.0,max_tokens=args.cap,seed=j['seed'],stop=tok.eos_token) for j in chunk]
            y=engine.generate(chats[start:start+args.batch],params,use_tqdm=False)
            assert len(y)==len(chunk)
            for i,(j,r) in enumerate(zip(chunk,y),start):
                assert r.prompt==chats[i] and r.finished and len(r.outputs)==1
                a=r.outputs[0]
                rec={key:j[key] for key in ['uid','j','kind','seed']}
                rec.update(chars=len(a.text),text=a.text,tokens=len(a.token_ids),finish=a.finish_reason,
                           prompt_sha=digest(r.prompt),input_tokens=len(r.prompt_token_ids))
                out.write(json.dumps(rec,ensure_ascii=False)+'\n')
            out.flush()
            print('progress',start+len(y),len(jobs),round(time.monotonic()-ready,2),flush=True)
    tmp.replace(f)
    save(f.with_suffix('.json'),dict(arm=args.arm,manifest=args.manifest,part=args.part,parts=args.parts,
           physical=int(os.environ['TSR_PHYSICAL_INDEX']),count=len(jobs),jobsha=fh(jobsfile),sha=fh(f),model=args.model,
           temp=0 if args.greedy else 1,cap=args.cap,context=args.context,
           engine=settings,vllm=vllm.__version__,script=fh(__file__),adapter=extra,
           load_s=ready-t,generation_s=time.monotonic()-ready))
    if torch.distributed.is_initialized():torch.distributed.destroy_process_group()
if __name__=='__main__':main()
