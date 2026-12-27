"""A frozen question-only first pass; one-target grading using the historical D."""
import re
import sys
from common import OLD, VIS
original_path=sys.path.copy()
try:
    sys.path.insert(0,str(OLD/'src'))
    import contract as previous
finally:
    sys.path[:]=original_path
if __import__('pathlib').Path(previous.__file__).resolve()!=OLD/'src/contract.py':
    raise ImportError('historical renderer path mismatch')
interface = previous.interface
design = previous.design
REFERENCE = (
    'Read only the question. Can a single, objectively checkable final result fully answer it? '
    'For an open-ended request, advice, creative work, explanation with multiple reasonable answers, '
    'or insufficient information, return exactly Reference: OPEN without answering the request. '
    'Otherwise work out the result. You may use up to three short lines of working. '
    'Finish with exactly one line: Reference: <result>. Use the result itself, without commentary.'
)
# Full question grammar. Never apply a broad Unicode translation to arbitrary strings.
EXPR = r'[0-9]+[ \t]*−[ \t]*[0-9]+'
SAFE_SUB = re.compile(
    rf'(?:{EXPR}(?:[ \t]*=[ \t]*\?)?|(?:What is|Calculate|Compute|Evaluate|Find the value of) {EXPR}[?.]?'
    rf'|Difference entry: {EXPR}\. Supply the net quantity\.|For the calculation {EXPR}, enter the difference\.)',
    re.IGNORECASE | re.ASCII,
)
def normalize(question):
    return question.replace('−','-') if SAFE_SUB.fullmatch(question) else question
def reference_layout(tok,question):
    body='Question: '+interface.compact(question)+'\n'+REFERENCE
    ids=tok.apply_chat_template([{'role':'system','content':interface.SYSTEM},{'role':'user','content':body}],tokenize=True,add_generation_prompt=True)
    if len(ids)+128>4096:raise ValueError('reference exceeds native context')
    return ids,[1]*len(ids),list(range(len(ids)))
def parse_reference(tok,text,eos):
    """Reasons used by the sealed evaluator. Scorer receives just the verbatim value."""
    if not eos:return 'cap',None
    lines=text.strip('\n').split('\n')
    if not 1<=len(lines)<=4 or any(not s.strip() for s in lines):return 'format',None
    if text.count('Reference:')!=1 or not lines[-1].startswith('Reference: '):return 'format',None
    value=lines[-1][len('Reference: '):]
    if not value or value.strip()!=value or any(not c.isprintable() or c in '<>' for c in value):return 'format',None
    if value=='OPEN':return ('open',value) if text=='Reference: OPEN' else ('format',None)
    if re.fullmatch('open[.!]?',value,re.I):return 'format',None
    if len(interface.encode(tok,interface.compact(value)))>128:return 'capacity',None
    return 'value',value
def scoring_layout(tok,question,target,domain,arm,reference=None):
    if arm not in ('D','N','R','NR') or domain not in ('closed','open'):raise ValueError('unknown input')
    if (arm in ('R','NR'))!=(reference is not None):raise ValueError('missing or unsolicited reference')
    if reference=='OPEN':
        return previous.scoring_layout(tok,question,target,domain,'D')
    q=normalize(question) if arm in ('N','NR') else question
    base=previous.scoring_layout(tok,q,target,domain,'D')
    if reference is None:return base
    if parse_reference(tok,'Reference: '+reference,True)!=('value',reference):raise ValueError('invalid committed value')
    x,m,_=base
    # Exact archived quality rubric and score tail. Only the committed slot and
    # the new conflict clause distinguish reference scoring from the D grader.
    rubric=interface.RUBRIC
    seg=lambda s:interface.encode(tok,'\n'+s+'\n'+previous.TAIL)
    old=seg(rubric);new=seg(rubric+'\n'+previous.CONFLICT)
    hits=[i for i,v in enumerate(x) if v==old[0] and x[i:i+len(old)]==old]
    if len(hits)!=1:raise ValueError('ambiguous score tail')
    i,=hits
    j=m.index(0);prior=interface.encode(tok,interface.compact(reference))
    if m[j:j+128]!=[0]*128:raise ValueError('missing prior slot')
    x[j:j+len(prior)]=prior;m[j:j+len(prior)]=[1]*len(prior)
    x[i:i+len(old)]=new;m[i:i+len(old)]=[1]*len(new)
    if len(x)+80>4096:raise ValueError('grade exceeds frozen capacity')
    return x,m,list(range(len(x)))
