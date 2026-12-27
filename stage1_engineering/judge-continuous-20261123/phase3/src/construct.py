"""Single authorized adapter. All construction and dense matrix checks use CPU."""
import sys,os,shutil,time,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from paths import *
def verify_inputs():
    pin(DEC,'3997972086c8f03679d3dffcf31a4ce441d6e7889ae88b20f37049fcbc13ff72')
    past=W/'phase2';s=load(past/'summary.json');v=load(past/'final-verification.json')
    pin(past/'summary.json',v['summary_sha256']);assert v['verified'] and v['budget']['gpu_hours_used']==s['gpu_hours']
    assert s['fits']==['O','L','L2','P'] and s['api_calls']==0 and s['tsr_candidate'] is None and s['gpu_hours']<40
    checks=load(past/'checks/shared.json')
    for k,h in checks['first_group'].items():pin(FIRST/k,h)
    for k,h in checks['original_evidence'].items():pin(OLD/k,h)
    lock=load(FIRST/'checks/measurement-lock.json')
    for n,k in [('public-asset-history','history'),('public-prompt-screen','screen')]:
        p=past/'checks'/(n+'.json');pin(p,lock[k]);shutil.copyfile(p,OUT/'checks'/p.name)
    model=load(B/'model-integrity.json')
    for n,h in model['verified'].items():pin(Path(model['path'])/n,h)
    pin(Path(model['path'])/'.done.json',model['marker_sha256'])
    schedule=sha(B/'schedule.json');modelpin=sha(B/'model-integrity.json')
    baseline=load(OLD/'public-verification.json')
    for label,hashes in baseline['readout_sha256'].items():
        for i,h in hashes.items():pin(OLD/'public'/label/(str(i)+'.json'),h)
    parents={}
    for label,d in PARENTS.items():
        verification=(past if label=='P' else FIRST)/'final-verification.json'
        a=load(d/'fit-verification.json');pin(d/'fit-verification.json',load(verification)['checks'][label]['fit_sha256'])
        m=load(d/'committed.json');fit=load(d/'fit.json');base=load(d/'lineage.json')
        assert a['verified'] and fit['checkpoint']==a['checkpoint']==m and m['step']==fit['steps']==1277 and m['path']=='checkpoint-1277'
        assert m['lineage']==base and base['arm']==label and base['schedule']==schedule and base['model_manifest']==modelpin
        assert fit['base_frozen'] and fit['epoch']==1
        for n,h in m['hashes'].items():pin(d/m['path']/n,h)
        parents[label]=dict(directory=str(d/m['path']),files=m['hashes'],initial=fit['initial_sha256'],model_manifest=modelpin,source_verification=sha(d/'fit-verification.json'),lineage=sha(d/'lineage.json'))
    assert parents['L']['initial']==parents['P']['initial']
    shared=dict(parents=parents,model_manifest=modelpin,base_files=model['verified'],past_summary=sha(past/'summary.json'),imported_gpu_hours=s['gpu_hours'],imported_fits=s['fits'],imported_tsr=0,protocol=sha(DEC),baseline_directions=1160)
    put(OUT/'checks/shared.json',shared)
    return parents
def main():
    isolate('construction')
    import torch
    from safetensors.torch import load_file,save_file
    torch.set_num_threads(4)
    parents=verify_inputs();cfg={};weights={}
    for label,entry in parents.items():
        p=Path(entry['directory']);cfg[label]=load(p/'adapter_config.json');weights[label]=load_file(str(p/'adapter_model.safetensors'),device='cpu')
    c=cfg['P'];cl=cfg['L']
    assert dict(c,target_modules=sorted(c['target_modules']))==dict(cl,target_modules=sorted(cl['target_modules']))
    assert c['r']==16 and c['lora_alpha']==32 and c['bias']=='none' and c['lora_dropout']==0 and c['inference_mode']
    assert set(c['target_modules'])=={'q_proj','v_proj'} and not any(c.get(k) for k in ('use_dora','use_rslora','fan_in_fan_out','modules_to_save','rank_pattern','alpha_pattern'))
    assert Path(c['base_model_name_or_path'])==Path(load(B/'model-integrity.json')['path'])
    expected={f'base_model.model.model.layers.{i}.self_attn.{kind}_proj' for i in range(32) for kind in ('q','v')}
    keys={f'{name}.lora_{ab}.weight' for name in expected for ab in 'AB'}
    assert set(weights['P'])==set(weights['L'])==keys
    merged={};layers={}
    for name in sorted(expected):
        ka,kb=[f'{name}.lora_{ab}.weight' for ab in 'AB']
        ap,al=[weights[k][ka] for k in ('P','L')];bp,bl=[weights[k][kb] for k in ('P','L')]
        assert ap.shape==al.shape==(16,4096) and bp.shape==bl.shape==((4096 if name.endswith('q_proj') else 1024),16)
        assert all(v.dtype==torch.float32 and torch.isfinite(v).all() for v in (ap,al,bp,bl))
        merged[ka]=torch.cat((ap,al),dim=0);merged[kb]=torch.cat((bp,bl),dim=1)
    dest=soup_path();tmp=dest.with_name('pending-'+uuid.uuid4().hex)
    tmp.mkdir(parents=True)
    put(tmp/'adapter_config.json',dict(c,r=32,lora_alpha=32))
    save_file(merged,str(tmp/'adapter_model.safetensors'),metadata={'format':'pt'})
    reloaded=load_file(str(tmp/'adapter_model.safetensors'));gen=torch.Generator().manual_seed(20261124)
    for name in sorted(expected):
        ka,kb=[f'{name}.lora_{ab}.weight' for ab in 'AB']
        a,b=reloaded[ka],reloaded[kb]
        for offset,label in [(0,'P'),(16,'L')]:
            assert torch.equal(a[offset:offset+16],weights[label][ka]) and torch.equal(b[:,offset:offset+16],weights[label][kb])
        x=torch.randn(5,4096,dtype=torch.float64,generator=gen)
        av,bv=a.double(),b.double();random_error=0.;matrix_error=0.;matrix_peak=0.;ref_norm=0.;diff_norm=0.
        ap,al=[weights[k][ka].double() for k in ('P','L')];bp,bl=[weights[k][kb].double() for k in ('P','L')]
        # Full output rows, chunked to bound RAM. Parent scalings come from their own configs.
        sp=c['lora_alpha']/c['r'];sl=cl['lora_alpha']/cl['r']
        for i in range(0,b.shape[0],256):
            ref=.5*(sp*(bp[i:i+256]@ap)+sl*(bl[i:i+256]@al))
            actual=bv[i:i+256]@av
            diff=(actual-ref).abs()
            matrix_error=max(matrix_error,float(diff.max()));matrix_peak=max(matrix_peak,float(ref.abs().max()))
            ref_norm+=ref.square().sum().item();diff_norm+=diff.square().sum().item()
            torch.testing.assert_close(actual,ref,rtol=1e-12,atol=1e-14)
        ref=.5*(sp*((x@ap.T)@bp.T)+sl*((x@al.T)@bl.T));actual=(x@av.T)@bv.T
        torch.testing.assert_close(actual,ref,rtol=1e-12,atol=1e-13)
        layers[name]=dict(merged_rank=32,factor_slices_bitwise_equal=True,shape=[b.shape[0],a.shape[1]],dense_elements=b.shape[0]*a.shape[1],max_abs_error_fp64=matrix_error,max_abs_reference=matrix_peak,relative_frobenius_error=(diff_norm/ref_norm)**.5,random_max_abs_error=(actual-ref).abs().max().item())
    if dest.exists():
        for k in keys:assert torch.equal(reloaded[k],load_file(str(dest/'adapter_model.safetensors'))[k])
        assert load(tmp/'adapter_config.json')==load(dest/'adapter_config.json')
        shutil.rmtree(tmp)
    else:tmp.rename(dest)
    files={n:sha(dest/n) for n in ('adapter_config.json','adapter_model.safetensors')}
    put(OUT/'checks/construction.json',dict(passed=True,ratios={'P':'1/2','L':'1/2'},parent_scales=[sp,sl],merged_scale=1,orientation='B concatenated on rank columns, A on rank rows',layers=layers,parents=parents,adapter_files=files,random_seed=20261124,outputs_checked=sum(r['dense_elements'] for r in layers.values()),new_optimizer_steps=0,read_public_labels=False,source_sha256=sha(Path(__file__))))
if __name__=='__main__':main()

