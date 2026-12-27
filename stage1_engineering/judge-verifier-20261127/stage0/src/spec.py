"""Frozen generation units. The two instructions in a counterfactual unit share the same candidate slots."""
import hashlib,json,random
from pathlib import Path
OUT=Path(__file__).resolve().parents[1];ROOT=OUT.parents[2];ENG=ROOT/'engineering'
SEED=20261127
ARITH=('ledger_adjacent','bracket_signed','signed_lots','decimal_packs','weighted_totals','stock_conversion','compare_formulas','intermediate_stock','mean_adjustment','absolute_distance')
JSON=('required_key','nested_scalar_type','value_enum','bounded_nested_number','array_size','object_in_array','nested_required_key','enum_in_array','string_length','deep_array_object_type')
TEXT=('case_only','required_entity','excluded_entity','bullet_count','paragraph_count','line_count','word_range','word_frequency','first_last_entities','per_line_word_range')
FAMILIES={'arithmetic':ARITH,'json':JSON,'text':TEXT}
NAMES='cedar amber willow hazel silver otter alder robin ivy maple coral dune harbor ivory clover fox pine birch heron river stone fern lark olive meadow sage cloud shell oak ash lake sun kelp reed brook iris poppy quartz acorn mint elm sprout cherry grove north south west east blue gold copper red teal gray violet moss lime cobalt azure linen pearl onyx ochre lilac sand tide dune peach plum snow'.split()
NAMES=list(dict.fromkeys(NAMES))
NOUNS='hall room depot shelf studio stand post booth lab gallery yard terrace bay field desk corner garden pier court station'.split()
def words(r):return r.sample(NAMES,6)
def site(r):
    a,b,c=r.sample(NAMES,3);return f'{a.title()} {b.title()} {r.choice(NOUNS).title()} in {c.title()}'
def stable(*parts):
    return hashlib.sha256(json.dumps(parts,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def rng(*parts):return random.Random(int(stable(SEED,*parts),16))
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False)
def digest(s):return hashlib.sha256(s.encode()).hexdigest()
def filehash(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for v in iter(lambda:f.read(4<<20),b''):h.update(v)
    return h.hexdigest()
def write(p,x):
    p=OUT/p;p.parent.mkdir(parents=True,exist_ok=True);t=p.with_suffix('.partial');t.write_text(json.dumps(x,indent=2,ensure_ascii=False,allow_nan=False)+'\n');t.replace(p)
