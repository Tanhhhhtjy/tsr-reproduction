"""Descriptive checks using frozen CPU receipts only. No selection, training or generation."""
from recompute import *
from concurrent.futures import ThreadPoolExecutor
import statistics
def scoreparts(values):
    d=np.asarray(values,dtype=np.float64)
    p=np.exp((d-d.max())/3);p/=p.sum()
    u=float(p@np.arange(6))
    return u,float(p[-1]),float(p[-1]*(5-u)/3)
def median(xs):return float(statistics.median(xs))
def main():
    cand=load(OUT/'pool-candidates.json');cg=load(OUT/'pool-groups.json')
    controls_check=load(S/'checks/control-bindings.json')
    tasks={q['keys'][0]:q['id'] for q in load(R/'checks/pool-terminal-tasks.json')['groups']}
    cfgs=load(R/'checks/pool-directions-integrity.json')['token_counts']['pool-terminal']
    indexes={q['keys'][0]:z[2] for q,z in zip(load(R/'checks/pool-terminal-tasks.json')['groups'],cfgs,strict=True)}
    pm={}
    for model in ('scorecal','raw_verify','raw_D'):
        items={}
        for r in cand:
            k=r['key']
            if model=='scorecal': d=rowsafe(R/'raw/pool-terminal'/tasks[k]/k/'full.safetensors','rows',indexes[k])[15:21]
            else:
                j=controls_check[model+'/'+k]['position']
                d=rowsafe(P/'raw'/k/'logits.safetensors','logits',j)[15:21] if model=='raw_verify' else rowsafe(D/'raw/Qwen/unique'/r['group']/f"D{r['slot']}"/'logits.safetensors','score_'+str(j))[15:21]
            u,p,g=scoreparts(d);assert abs(u-r['readout'][model][1])<1e-12
            items[k]={'p5':p,'u':u,'du_dlogit5':g,'digit':int(d.argmax())}
        gr=cg[model]['3'];pair_counts=Counter();wide_without_bottom=[]
        for gid in gr:
            kk=[r['key'] for r in cand if r['group']==gid]
            us=sorted(items[k]['u'] for k in kk)
            wide_without_bottom.append(us[-1]-us[1])
            for l,m in combinations(kk,2):
                v=[items[l],items[m]]
                pair_counts['pairs']+=1
                pair_counts['both_5']+=int(all(h['digit']==5 for h in v))
                pair_counts['both_u_ge_499']+=int(all(h['u']>=4.99 for h in v))
        pm[model]=dict(pair_counts=dict(pair_counts),numeric_digit_hist=dict(Counter(x['digit'] for x in items.values())),p5=quant(x['p5'] for x in items.values()),local_dudlogit5=quant(x['du_dlogit5'] for x in items.values()),groups_wide_without_lowest=sum(u>=.30 for u in wide_without_bottom))
    plan=load(R/'fit-inputs/original.json')
    bank=load(R/'checks/cache-rows.json')
    pairs=defaultdict(list)
    for b in plan['blocks']:
        for h in b['human']:
            if h['active']:pairs['human'].append([f"{h['position']:04d}-{i}" for i in (0,1)])
        pairs['program'].extend(plan['pairs'][sid]['keys'] for sid in b['program'])
    native={}
    for stream,pp in pairs.items():
        allkeys=[k for p in pp for k in p];assert len(set(allkeys))==len(allkeys)
        def row(k):
            f=Path(plan['rows'][k]['rowfile'])
            assert sha(f)==bank[k]['score_sha256']
            with safe_open(str(f),framework='pt',device='cpu') as sf: d=sf.get_slice('row')[15:21].float().numpy()
            assert int(d.argmax())==plan['rows'][k]['coords']['score']
            return scoreparts(d)
        with ThreadPoolExecutor(max_workers=8) as exe:
            vals=dict(zip(allkeys,exe.map(row,allkeys)))
        high=sum(all(vals[k][0]>=4.99 for k in kk) for kk in pp)
        native[stream]=dict(n=len(pp),n_u_ge_499=sum(u>=4.99 for u,p,g in vals.values()),both_u_ge_499=high,native_directed_pairs=[len(allkeys),len(pp)],median_abs_gap=median([abs(vals[a][0]-vals[b][0]) for a,b in pp]))
    closed=load(OUT/'closed-sources.json');seed_examples=[]
    sources={s['source']:s for s in load(V/'data/new-held-sources.json')}
    for change in ('gain','loss'):
        s=min((s for s in closed if s['change']==change),key=lambda x:x['source'])
        v=next(v for v in s['views'] if right(v['scorecal']['margin'])!=right(v['raw_verify']['margin']))
        ex={key:s[key] for key in ['source','family','style','change']};ex.update(v)
        oracle=sources[s['source']]['rows'][v['variant']]
        ex['truth']=oracle['value'];ex['foil']=sources[s['source']]['rows'][1-v['variant']]['value']
        for arm in ('closed-base','closed-terminal'):
            tg={q['keys'][0]:q['id'] for q in load(R/'checks'/(arm+'-tasks.json'))['groups']}
            bodies=[]
            for k in v['true_false_keys']:
                rec=json.loads((R/'raw'/arm/tg[k]/k/'receipt.json').read_bytes())
                bodies.append(tokenizer.decode(rec['ids'],skip_special_tokens=True))
            ex[arm]=bodies
        seed_examples.append(ex)
    put('score-support.json',{'pool':pm,'raw_training_active':native,'selected_examples':seed_examples,'selection':'lexicographically first source per source transition; first flipped variant; body order true then false'})
if __name__=='__main__':main()
