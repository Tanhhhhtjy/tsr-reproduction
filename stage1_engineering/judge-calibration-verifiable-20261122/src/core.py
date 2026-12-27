"""Stage-0 only. All identifiers and file contents remain data."""
import hashlib,json,os,re,subprocess,time,unicodedata
from pathlib import Path
from collections import Counter,defaultdict
from fractions import Fraction
from math import isqrt

W=Path(__file__).resolve().parents[1]; ROOT=W.parents[1]
S1=ROOT/'engineering/judge-stage1-20261119'
H=S1/'formal/holdout.json'
H2=ROOT/'analysis/judge-lc-posthoc-20261120/full-rows.json'
PR=ROOT/'analysis/judge-calibration-verifiable-20261122/protocol.json'
M=S1/'rebuild/run/models/M1'
ENV=S1/'rebuild/env/bin/python'
PINS={PR:'2f78a47981615a33503b016bbe8f136ca04792d822031cd0c94cec7a7b072b0e',H:'0a1b674a57840314469cccdeaf2afd4bb6b371fde1790b333e4fd15bd0033f81',H2:'061285f33eb5c877996a906987fa399f5b74f7265f44c339f6d3681dfb28474b'}
def read(p):return json.loads(Path(p).read_bytes())
def sha(x):return hashlib.sha256(x.encode()).hexdigest()
def filehash(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for chunk in iter(lambda:f.read(4<<20),b''):h.update(chunk)
    return h.hexdigest()
def save(path,obj):
    p=W/path
    assert p.resolve().is_relative_to(W)
    raw=json.dumps(obj,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n'
    if p.exists():
        if p.read_text()!=raw:raise ValueError('immutable output differs: '+str(p))
    else:
        tmp=p.with_suffix('.partial');tmp.write_text(raw);tmp.replace(p)
def cache_env():
    for k,s in dict(HF_HOME='hf',TORCH_HOME='torch',TMPDIR='tmp',XDG_CACHE_HOME='xdg',XDG_CONFIG_HOME='config',XDG_DATA_HOME='share',CUDA_CACHE_PATH='cuda',TRITON_CACHE_DIR='triton',TORCHINDUCTOR_CACHE_DIR='inductor',VLLM_CACHE_ROOT='vllm',VLLM_CONFIG_ROOT='vcfg',TORCH_EXTENSIONS_DIR='extensions',RAY_TMPDIR='ray').items():
        p=W/'cache'/s;p.mkdir(exist_ok=True);os.environ[k]=str(p)
    os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1',VLLM_NO_USAGE_STATS='1',DO_NOT_TRACK='1',HF_HUB_DISABLE_TELEMETRY='1',TOKENIZERS_PARALLELISM='false',PYTHONDONTWRITEBYTECODE='1',CUBLAS_WORKSPACE_CONFIG=':4096:8',OMP_NUM_THREADS='4',MKL_NUM_THREADS='4',PYTHONNOUSERSITE='1')
def device():
    q=subprocess.check_output(['nvidia-smi','--query-gpu=index,uuid,name,memory.used,memory.total,utilization.gpu','--format=csv,noheader,nounits'],text=True)
    busy=subprocess.check_output(['nvidia-smi','--query-compute-apps=gpu_uuid,pid','--format=csv,noheader,nounits'],text=True)
    allowed=os.environ.get('CUDA_VISIBLE_DEVICES')
    entries=[x.split(', ') for x in q.splitlines()]
    idle=[x[1] for x in entries if 'A800' in x[2] and 39000<=int(x[4])<=42000 and int(x[3])<100 and int(x[5])==0 and x[1] not in busy and (allowed is None or x[0] in allowed.split(',') or x[1] in allowed.split(','))]
    save('logs/device-%s.json'%time.time_ns(),dict(host=os.uname().nodename,all=q,apps=busy,idle=idle,visible=allowed))
    return idle[0] if idle else None

def norm(s):return re.sub(r'\s+','',unicodedata.normalize('NFKC',s).casefold())
def words(s):return re.findall(r"\w+",unicodedata.normalize('NFKC',s).casefold())
def shingles(s,n=3):
    t=words(s);return set(tuple(t[i:i+n]) for i in range(len(t)-n+1)) or {tuple(t)}
class Near:
    """Exact whitespace-normalized hash or token 3-shingle Jaccard >= 0.80; duplicate clusters stay protected."""
    def __init__(self):self.e={};self.index=defaultdict(list);self.docs={}
    def hit(self,s):
        k=norm(s)
        if k in self.e:return self.e[k]
        n=shingles(s);ct=Counter(t for x in n for t in self.index.get(x,()))
        for key,over in ct.items():
            if 5*over>=4*(len(n)+self.docs[key]-over):return key
        return None
    def put(self,k,s):
        self.e[norm(s)]=k;t=shingles(s);self.docs[k]=len(t)
        for x in t:self.index[x].append(k)
def boxed(text):
    out=[]
    for m in re.finditer(r'\\boxed\s*\{',text):
        depth=1
        for i in range(m.end(),len(text)):
            if text[i]=='{':depth+=1
            if text[i]=='}':depth-=1
            if depth==0:out.append(text[m.end():i]);break
    return out
def normalize_math(x):
    return (x.strip().strip('$').replace('−','-').replace('–','-').replace(r'\left','').replace(r'\right','').replace(r'\,','').replace(r'\!','').replace(r'\tfrac',r'\frac').replace(r'\dfrac',r'\frac'))
def rational(s):
    s=normalize_math(s).replace(' ','')
    s=re.sub(r'\\frac\{(-?\d+)\}\{(\d+)\}',r'\1/\2',s)
    if not re.fullmatch(r'[+-]?(?:\d{1,14}(?:\.\d{1,12})?|\d{1,14}/[1-9]\d{0,12})',s):raise ValueError('not an exact rational')
    return Fraction(s)
def atom(s):
    s=normalize_math(s).replace(' ','')
    try:return str(rational(s))
    except ValueError:pass
    s=s.replace('√',r'\sqrt')
    m=re.fullmatch(r'(?:(-?\d+)([+-]))?([+-]?\d*)\\sqrt(?:\{(\d{1,4})\}|(\d{1,4}))',s)
    if not m:raise ValueError('unsupported exact element')
    a=int(m[1] or 0);b=int((m[3] if m[3] not in ('','-','+') else (m[3]+'1')) or '1')
    if m[2]=='-':b=-b
    n=int(m[4] or m[5])
    if n==0:return str(a)
    for k in range(isqrt(n),0,-1):
        if n%(k*k)==0:b*=k;n//=k*k;break
    return str(a+b) if n==1 else f'{a}:{b}:sqrt{n}'
def elements(x):
    s=normalize_math(x).strip().rstrip('.').strip().strip('$')
    if s.startswith(r'\{') and s.endswith(r'\}'):s=s[2:-2]
    elif s.startswith('{') and s.endswith('}'):s=s[1:-1]
    s=re.sub(r'\\text\s*\{\s*(and|or)\s*\}',r' \1 ',s)
    s=re.sub(r',\s*(?:and|or)\s+|\s+(?:and|or)\s+',',',s.strip())
    parts=[]
    for v in s.split(','):
        v=v.strip()
        if not v:raise ValueError('empty element')
        if r'\pm' in v or '±' in v:
            v=v.replace('±',r'\pm');parts.extend(atom(v.replace(r'\pm',sign)) for sign in ('+','-'))
        else:parts.append(atom(v))
    if len(set(parts))!=len(parts):raise ValueError('repeated elements/multiplicity')
    return sorted(parts)
def final_value(text,fam):
    lines=[x.strip() for x in text.splitlines() if x.strip()]
    if not lines:return None
    def parse(s):
        s=s.strip().strip('*').strip().rstrip('.').strip().strip('$').strip()
        if fam=='A':
            s=re.sub(r'(?<=\d),(?=\d{3}(?:\D|$))','',s)
            return [str(rational(s))]
        return elements(s)
    ends=[];label=False
    try:
        for j,l in enumerate(lines):
            m=re.fullmatch(r'(?:\*{0,2}Final answer\*{0,2}\s*:\s*\*{0,2}|####\s*)(.*)',l,re.I)
            if m:
                bs=boxed(m[1]);v=parse(bs[0] if len(bs)==1 and re.fullmatch(r'\$?\\boxed\{.*\}\$?\.?',m[1].strip()) else m[1])
                if j!=len(lines)-1:return None
                ends.append(v);label=True
        bs=boxed(text)
        for b in bs:ends.append(parse(b))
        if not label and not (bs and re.search(r'\\boxed\{.*\}\s*\$?\s*[.!]?\s*$',lines[-1])):return None
        return ends[0] if ends and all(v==ends[0] for v in ends) else None
    except (ValueError,ZeroDivisionError):return None
