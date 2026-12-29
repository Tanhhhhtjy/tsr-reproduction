"""Validate native training C tapes by rendered physical digest. No locks or writes in a prior run."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import audit_sampling, audit_io, jobs, templates, coordinates
EXTRACT='972b9cf182edc62eb01477edf1482fc6420068367e85ff354ef3a42a8373dade'
NEAR='07f4f41c7a328362d9d7334ee5b89dfc9b9f7c19b16222e80edda80374b69ffa'
def bank():
    hidden_cpu();prev=V3PREV/'run'
    b=check_frozen(prev/'seals/extract.json',EXTRACT)
    assert read(V3PREV/'src/prompts.json')['C']==layout.PROMPTS['C']
    assert hashfile(HERE/'native.py')==hashfile(D.parent/'d2/src/native.py')
    ui=jobs.interface()
    m=check_frozen(prev/'inputs/extract/manifest.json',b['manifest'])
    refs={};tc=0
    for gid,a in m['batches'].items():
        packet=check_frozen(prev/'inputs/extract'/(gid+'.json'),a['sha'])
        base=prev/'raw/extract'/gid
        receipt=check_frozen(base/'receipt.json',b['batches'][gid])
        assert receipt['input']==a['sha']and receipt['adapter']is False and receipt['adapter_digest']is None
        for key,item in packet['items']:
            r=receipt['rows'][key];n=len(r['ids'])
            assert b['rows'][key]==dict(group=gid,row=r)
            assert item['sha']==r['layout']==layout.signature(item['ids'],item['mask'])
            x=audit_sampling.logits(base/(key+'.safetensors'),r['logits_sha256'],n)
            for j in range(0,n,8):
                assert audit_sampling.restore(x[j:j+8]).argmax(1).tolist()==r['ids'][j:j+8]
            k=item['sha']
            assert k not in refs and r['temperature']==0 and r['stop']=='EOS'
            assert audit_io.incremental(ui,C,key,item,r,x)['valid']
            refs[k]=dict(id=key,batch=gid,item=item,row=r)
            tc+=n
    assert len(refs)==106 and tc==1552
    write(COLD/'reused-extractions.json',refs)
    near=check_frozen(V3PREV/'private/near-kept.json',NEAR)
    assert len(near)==26
    put(COLD/'near-kept.json',(V3PREV/'private/near-kept.json').read_bytes(),True)
    put(COLD/'program.json',(F/'private/program.json').read_bytes(),True)
    assert hashfile(COLD/'program.json')==read(F/'protocol-draft.json')['train_pins']['program.json']
    write(COLD/'near-teachers.json',{k:templates.program_template(ui,k,y,True)for k,y in near.items()})
    summary=dict(eos=len(refs),tokens=tc,source_seal=EXTRACT,near_pairs=len(near),near_file=NEAR,
         candidate_prompt_sha=th(layout.PROMPTS['C']),bank_sha=hashfile(COLD/'reused-extractions.json'),
         rereads_generated=0,blind_or_test_rows_loaded=0,raw_bytes_each_token=304128)
    write(CHECK/'reuse.json',summary)
    print(summary)
if __name__=='__main__':bank()
