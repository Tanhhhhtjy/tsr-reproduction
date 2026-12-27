"""Check immutable archive references and publish a small, reproducible CPU digest."""
from pathlib import Path
from html.parser import HTMLParser
from collections import Counter
import hashlib, json, math, os, re, sys
assert sys.flags.isolated and __debug__ and not os.environ.get("CUDA_VISIBLE_DEVICES")
R = Path(__file__).resolve().parents[1]
E, P = R.parent, R.parents[1]
A, C = P / "analysis" / R.name, R / "checks"
def digest(p):
    d = hashlib.sha256()
    with p.open('rb') as stream:
        for b in iter(lambda: stream.read(1 << 20), b''):
            d.update(b)
    return d.hexdigest()
def read(name):
    return json.loads((C / (name + ".json")).read_bytes())
def write(path, value):
    b = (json.dumps(value,indent=2,sort_keys=True,ensure_ascii=False,allow_nan=False) + '\n').encode()
    if not path.exists():
        with path.open("xb") as f:
            f.write(b)
    assert path.read_bytes() == b, path
pins = {}
def add(p, expected):
    p = p.absolute()
    assert re.fullmatch("[a-f0-9]{64}", expected), p
    assert pins.setdefault(p, expected) == expected, p
for f in sorted(C.glob("*.json")):
    d = json.loads(f.read_bytes())
    if not isinstance(d,dict):
        continue
    for name in ("inputs", "pins", "input_pins"):
        if isinstance(d.get(name), dict):
            for k, v in d[name].items():
                add(P/k, v)
    for name in ("source","script","scripts","code"):
        if isinstance(d.get(name), dict):
            for k,v in d[name].items():
                add(R/"src"/k,v)
src_map = {"comparisons":("verify_contrasts","script"),"explicit":("verify_explicit","code"),
           "length-bound":("verify_lengths","script"),"links":("verify_links","code"),
           "order":("replay_order","source"),"prior":("verify_prior","script"),"tail":("verify_tail","script")}
proofs = {}
for label, (script, key) in src_map.items():
    f = "independent-" + label
    d = read(f)
    assert d["passed"] is True
    add(R/"src"/(script+".py"),d[key])
    proofs[label] = digest(C/(f+".json"))
for name,v in read("independent-length-bound")["sources"].items():
    add(P/name,v['sha'])
tb = read("independent-order")["tensorboard"]
add(P/tb['path'],tb['sha256'])
add(C/"sealed.json","2afad0d8a43336f3f5edf962602c2085a1017414f096283114926b83ac090bad")
add(A/"DECISION.md", read("sealed")["decision"])
for path,item,field in [
    ("schedule","sealed","expected_order_digest"),("prior-order","prior-order-evidence","rows"),
    ("prestep-139","prestep","links"),("prestep-rows","prestep","step_details"),
    ("earlier-rows","earlier","raw_rows"),("contrast-rows","contrast","rows"),("tail-rows","tail","rows")]:
    add(C/(path+".json"),read(item)[field])
legacy = E/"dream-direction-20261221"
m = legacy / "SHA256SUMS"
add(m,"1200bc0554d5dcc205ccb868525679fa5e7cb2fefc6db50bec371838f2acc6c6")
assert digest(m) == pins[m]
idx = {k.removeprefix('./'):v for v,k in (s.split(maxsplit=1) for s in m.read_text().splitlines())}
for name in ["checks/results.json","checks/summary-check.json"]:
    add(legacy/name,idx[name])
fg = (R/"logs/figure.log").read_text().split()
assert fg[0] == "document"
add(R/"index.html",fg[1])
assert len(pins) >= 896
assert all(t.is_file() and t.stat().st_size for t in (R/"logs").glob('*'))
class Local(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs=[];self.ids=set()
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        assert tag not in ("script","iframe","object")
        if "id" in a:
            assert a["id"] not in self.ids
            self.ids.add(a["id"])
        for k in ("href","src"):
            if k in a: self.refs.append(a[k])
def link(f,uri):
    assert not re.match(r'^[a-zA-Z]+:|^/',uri), (f,uri)
    t=(f.parent / uri.split('#')[0]).resolve()
    assert t.is_relative_to(P) and (t.is_file() or t in (R/"summary.json",R/"SHA256SUMS")), (f,t)
n_md = 0
for f in sorted([*R.glob('*.md'),*A.glob('*.md')]):
    for ref in re.findall(r'\]\(([^)]*)\)',f.read_text()):
        link(f,ref)
        n_md+=1
ht=Local()
ht.feed((R/"index.html").read_text())
ht.close()
for u in ht.refs:
    if u.startswith("#"): assert u[1:] in ht.ids
    else: link(R/"index.html",u)
print("Checking",len(pins),"file digests and",n_md+len(ht.refs),"local links")
size=0
for p,v in pins.items():
    assert p.is_file() and digest(p)==v, p
    size+=p.stat().st_size
old=json.loads((legacy/"checks/results.json").read_bytes())
audit=json.loads((legacy/"checks/summary-check.json").read_bytes())
assert old['route']=="NO_SUPPORTED_ALERT" and old["main"]['flag']==[8,5,11] and audit["critical"]["flag"]==[2,0,0]
order,pre,li=read('sealed'),read('prestep'),read('links')
loc=li['sign_summary'];rev=loc['oppose']
assert (order['counts']['block'],pre['summary']['local'],pre['summary']['k'],tb['scalars'])==(3936,492,404,1353)
assert (len(read('prestep-139')),min(x['step']for x in read('prestep-139')))==(139,2)
assert sum(int(k)*v for k,v in pre["summary"]["k_hist"].items())==404
assert (rev['n'],rev['confirmed_pre_shift'],rev['final_plus'],rev['pre_and_final'])==(7,5,6,5)
assert (loc["support"]["n"],loc["support"]["confirmed_pre_shift"])==(9,6)
assert read("independent-links")["cases"]==[1527,2618]
assert (read("independent-prior")["checked_steps"],read("independent-prior")["orders_earlier"])==(398,8850)
comp=read('comparison')
sel=comp["primary"]
q=sel["live"]
ct=read('contrast')['groups']['N_Y']['live']
d,m=ct['positive_D'],ct['all']['mean']
assert (comp['all']['n'],comp['all']['comparisons'],sel['n'],sel['comparisons'])==(134,686,28,68)
assert (q['advantaged'],q['disadvantaged'],q['newly_ahead'],q['fell_behind'])==(15,13,0,0)
assert abs(q['p']-2*sum(math.comb(28,k) for k in range(14))/(2**28))<1e-14
assert abs(m['S']-q['mean'])<1e-13 and abs(m['D']-m['S']-m['T'])<1e-13
assert (d['n'],d['t_positive'],d['t_greater'],d['t_and_raw_greater'])==(27,27,26,25)
ex=read('explicit')
double=sum(r['ballot']['AB']==r['ballot']['AR']=='+' for r in ex['rows'])
assert (len(ex['rows']),double,ex['all']['wins']['AR'],read('independent-explicit')['judge_votes'])==(12,10,11,96)
assert [r['i'] for r in ex['rows'] if r['ballot']['AR']=='-']==[1527]
assert sum(s['slots'] for s in read('independent-tail')['rounds'].values())==114618
tails={}
for k,z in read('tail')['rounds'].items():
    x=z['primary']['tail']; a=x['measures']['total']; b=x['measures']['over']
    tails[k]=dict(n=x['prompts'],generated_per_model=x['slots'],longer=a['increase'],shorter=a['decrease'],equal=a['same'],
                  mean_character_change=a['net']/x['slots'],over2500=[b['before'],b['after']])
assert (tails['0']['shorter'],tails['1']['longer'])==(21,24)
floor={k:v['at_least']for k,v in read('length-bound')['arms']['Mf1']['tests'].items()}
assert (floor['either'],floor['buffer'],floor['buffer_same'])==(78,59,2)
net=read('shared')['paired']['paired']['net']
assert net==[-3,36]
evidence = {p.name:digest(p) for p in sorted(C.glob('*.json'))}
summary=dict(date="2026-12-21",route="ARCHIVE_DIAGNOSIS_ONLY",prior_stops_unchanged=True,
   run="tsr-stage1-a800-rebuild-20261119T095410Z", scope="Development evidence, archived AI reviews and CPU reconstruction. No causal or population estimate.",
   resources_added=dict(model_outputs=0,model_forwards=0,training_steps=0,gpu_seconds=0,api_calls=0,new_votes=0),
   alert=dict(route=old['route'],n=old['main']['n'],held_reverse_supported_unknown=old['main']['flag'],
              missed_reverse_supported_unknown=old['main']['keep'],strict_caught=audit['critical']['held'],strict_n=audit['critical']['n']),
   exposure=dict(reconstructed_not_row_logged=True,rank0_only=True,iteration=1,
       training=order["counts"],local_before_update={k:pre['summary'][k]for k in ['steps','local','k','k_hist','both_below']},
       bounds={k:pre['local_bounds'][k] for k in ('reviewed','reversal','support','strict','strict_all')},
       reversals=rev,clean_examples=read("independent-links")["cases"],earlier_shared_52_net_range=net),
   unchosen=dict(n=comp["all"]["n"],count=comp["all"]["comparisons"],primary_prompts=sel['n'],primary_answers=sel['comparisons'],
       metric="H NN vs mean of U YY. Mean log probability through first EOS. Unit of analysis is prompt.",
       primary=q,positive_CI95=loc['direction_primary']['interval'],term_means=m,
       positive_D={k:d[k]for k in ['n','t_positive','t_greater','t_and_raw_greater']},
       interpretation="D=H-R, S=H-U, T=D-S. All signs refer to changes, not raw rankings. Different grades are not direct votes."),
   historical_fixed_alternative=dict(joint_prompts=len(ex['rows']), archived_votes=96,wins=ex["all"]["wins"],over_both_B_and_R=double),
   incomplete_batches=tails,minimum_length_conflicts=floor,
   verification=dict(sha256_checked=len(pins),bytes_of_pinned_files=size,local_markdown_links=n_md,html_links=len(ht.refs),
       independent_checks=proofs,figure=fg[1],evidence=evidence,seal_code=digest(Path(__file__))))
write(R/'summary.json',summary)
print("PASS",summary['route'],"bytes",size,"summary",digest(R/'summary.json'))
