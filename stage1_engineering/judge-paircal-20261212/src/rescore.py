"""Verify original raw token tapes on CPU. Future teacher-forced scoring is a post-evaluation diagnostic."""
from runtime import *
from panels import score
from concurrent.futures import ThreadPoolExecutor

def verify_tapes():
    pp.tokenizer()  # Serialize the Transformers lazy import before opening any reader threads.
    manifest=read(D/'inputs/eval-layouts.json')
    records={}
    for path,idx,out,cat in [(Q/'formal','formal-raw-index','formal-readouts','formal'),(U,'comparison-index','readouts','comparison')]:
        index=read(path/(idx+'.json')); rr=read(path/(out+'.json'))
        hard(index.keys()==rr.keys())
        def check(key):
            a=rr[key];p=a['pair_id'];o=a['order']
            f=path/'raw'/cat/key/'receipt.json';h=index[key]
            digest=h[0] if isinstance(h,list) else h
            hard(file(f)==digest)
            v=read(f);ids=v['output_ids'];stop=v['stop'].upper()
            hard(v['key']==key and len(ids)==a['tokens'])
            if cat=='formal':hard(v['raw_sha256']==h[1] and key==p+'-'+o)
            else:hard((v['pair_id'],v['order'])==(p,o))
            hard(stop in ('CAP','EOS') and 0<len(ids)<=224)
            hard((stop=='EOS' and ids[-1] in (151643,151645)) or (stop=='CAP' and len(ids)==224 and ids[-1] not in (151643,151645)))
            co=pp.read_marks(ids);ms=a['marks']
            hard(bool(ms)==bool(co))
            if co:
                hard(list(co)==[m.get('index',m.get('position')) for m in ms])
                hard([ids[i]-15 for i in co]==[m['digit'] for m in ms])
            return p+'/'+o,dict(receipt_sha=digest,request=key,coords=co,stop=stop,ids_sha=pp.tid_hash(ids),physical=manifest[p]['layout'][o],panel=manifest[p]['panel'])
        with ThreadPoolExecutor(4) as t:
            for k,v in t.map(check,index):
                hard(k not in records);records[k]=v
    hard(set(records)=={p+'/'+o for p in manifest for o in ORDERS} and len(records)==2552)
    write('inputs/diagnostic-index.json',records)
    write('checks/tapes.json',dict(total=len(records),positions=sum(bool(v['coords']) for v in records.values()),sha=file(D/'inputs/diagnostic-index.json'),native_rows_reread=False,ids_and_markers_checked=True))

def fixed_input(record,ids,layout):
    hard(record['ids_sha']==pp.tid_hash(ids))
    coord=parse(ids,record['stop'])
    hard(coord and coord['at']==record['coords'])
    return teacher_input(layout,dict(coords=coord,ids=ids,stop=record['stop'],binding=dict(physical_sha=record['physical'],capacity=4096)))

def remeasure(rows):
    # Cached digits are teacher inputs, potentially different from the endpoint argmax.
    hard(rows.shape==(2,152064) and bool(torch.isfinite(rows).all()))
    return [dict(u3=x,u1=y,Z=z,top=int(t)) for x,y,z,t in zip(
        utility(rows).tolist(),(rows.double()[:,15:21].softmax(-1)@torch.arange(6,dtype=torch.float64,device=rows.device)).tolist(),
        rows.double().softmax(-1)[:,15:21].sum(-1).tolist(),rows.argmax(dim=-1).tolist())]

def diagnostic(endpoint_live,fixed,live_seal,completed_panels):
    hard(completed_panels=={'closed','public','old_pool','diverse','anchor'} and hashobj(endpoint_live)==live_seal)
    manifest=read(D/'inputs/eval-layouts.json')
    hard(set(fixed)=={p+'/'+o for p in manifest for o in ORDERS})
    pk=read(D/'inputs/diagnostic-index.json')
    for k,x in fixed.items():
        hard(x['binding']==hashobj(pk[k]) and bool(x['marks'])==bool(pk[k]['coords']))
    out={}
    for temp in ['u3','u1']:
        def build(values):
            return {k:pair(*[[m[temp] for m in values[k+'/'+o]] if values[k+'/'+o] else None for o in ORDERS]) for k in manifest}
        raw={r['pair_id']+'/'+r['order']:r['marks'] for path in (Q/'formal/formal-readouts.json',U/'readouts.json') for r in read(path).values()}
        seq=[build(raw),build({k:x['marks'] for k,x in fixed.items()}),build(endpoint_live)]
        def changes(a,b):
            v={k:b[k]['delta']-a[k]['delta'] if a[k]['delta'] is not None and b[k]['delta'] is not None else None for k in manifest}
            return v
        out[temp]=dict(raw_to_fixed=changes(*seq[:2]),fixed_to_live=changes(*seq[1:]),totals=[score(x) for x in seq])
    return dict(diagnostic_only=True,by_temperature=out)

if __name__=='__main__':verify_tapes()


