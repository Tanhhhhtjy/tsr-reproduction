"""Explicit English text predicates with operational definitions in every instruction."""
import re
from spec import site,words
def make(i,r):
    loc=site(r);a,b,c,d,e,f=words(r);topic=f'For {loc}, draft an example notice. '
    first=f'{a.title()} labels mark the {b} shelf.';second=f'The {c} team will inspect the {d} display after lunch.'
    notes=[first,second,f'Keep the {e} entrance clear.',f'Place {f} cards near the desk.',f'Return the {b} labels before noon.']
    n=r.randint(1,3)
    if i==0:
        rules=['Use uppercase for every ASCII letter.','Use lowercase for every ASCII letter.'];answers=[first.upper(),second.lower()];err='letter_case'
    elif i in (1,2):
        verb='Include' if i==1 else 'Exclude'
        rules=[f'{verb} the whole word "{z}" (case-insensitive ASCII words).' for z in (a,c)]
        answers=[first,second] if i==1 else [second,first];err='missing_entity' if i==1 else 'forbidden_entity'
    elif i in (3,4,5):
        if i==3:
            sep='\n';notes=['- '+s for s in notes];phr='bullet items, each on its own line starting with "- ".'
        elif i==4:sep='\n\n';phr='nonempty paragraphs, separated by a blank line.'
        else:sep='\n';phr='nonempty lines, separated by a single newline.'
        rules=[f'Write exactly {m} {phr}' for m in (n,n+1)]
        answers=[sep.join(notes[:n]),sep.join(notes[:n+1])];err=('bullet_count','paragraph_count','line_count')[i-3]
    elif i==6:
        answers=[first,second];counts=[len(s.split()) for s in answers]
        rules=[f'Write from {m} through {m+1} words inclusive; count whitespace-separated tokens.' for m in counts];err='word_count_range'
    elif i==7:
        answers=[first,first+f' Reserve one extra {a} label.']
        rules=[f'Use the whole word "{a}" exactly {m} times (case-insensitive ASCII words).' for m in (1,2)];err='entity_frequency'
    elif i==8:
        rules=[f'Begin with the whole word "{x}" and end with the whole word "{y}" (case-insensitive ASCII words).' for x,y in ((a,c),(c,a))]
        answers=[f'{a.title()} labels are stored beside {c}.',f'{c.title()} will send new markers for {a}.'];err='wrong_boundary_entity'
    else:
        answers=[f'{a} marks {b}\n{c} marks {d}',f'{a} labels go beside {b}\n{c} labels go beside {d}']
        rules=[f'Use two nonempty lines with {v} to {v} whitespace-separated words on each line.' for v in (3,5)];err='per_line_words'
    return [topic+s for s in rules],answers,err
def check(prompt,text):
    rule=prompt.split('draft an example notice. ',1)[1]
    tokens=re.findall('[A-Za-z]+',text.lower());nums=list(map(int,re.findall(r'\d+',rule)));ent=re.findall(r'"([a-z]+)"',rule)
    if rule.startswith('Use uppercase') or rule.startswith('Use lowercase'):
        mode='uppercase' if 'uppercase' in rule else 'lowercase'
        up=len(re.findall('[A-Z]',text));lo=len(re.findall('[a-z]',text))
        ok=up>0 and lo==0 if mode=='uppercase' else lo>0 and up==0
        fact=f'The rule requests {mode}; counting ASCII letters gives {up} uppercase and {lo} lowercase.'
    elif rule.startswith(('Include','Exclude','Use the whole')):
        word=ent[0];count=tokens.count(word)
        if rule.startswith('Include'):bound='at least 1';ok=count>=1
        elif rule.startswith('Exclude'):bound='0';ok=count==0
        else:bound=str(nums[0]);ok=count==nums[0]
        fact=f'The rule requires {bound} occurrences of "{word}"; whole-word counting gives {count}.'
    elif rule.startswith('Write exactly'):
        n=nums[0]
        if 'bullet items' in rule:
            lines=text.split('\n');count=sum(s.startswith('- ') and bool(s[2:].strip()) for s in lines);ok=count==n==len(lines);unit='bullet items'
        elif 'paragraphs' in rule:
            count=len([s for s in re.split(r'\n\s*\n',text) if s.strip()]);ok=count==n;unit='nonempty paragraphs'
        else:
            count=sum(bool(s.strip()) for s in text.split('\n'));ok=count==n==len(text.split('\n'));unit='nonempty lines'
        fact=f'The requested number of {unit} is {n}; splitting the response and counting gives {count}.'
    elif rule.startswith('Write from'):
        count=len(text.split());l,h=nums;ok=l<=count<=h
        fact=f'The inclusive range is {l} to {h} words; splitting on whitespace gives {count}.'
    elif rule.startswith('Begin with'):
        a,b=ent;ok=(a,b)==(tokens[0],tokens[-1]);fact=f'The required endpoints are "{a}" and "{b}"; the first and last words are "{tokens[0]}" and "{tokens[-1]}".'
    else:
        assert rule.startswith('Use two nonempty');counts=[len(s.split()) for s in text.split('\n')];l,h=nums
        ok=len(counts)==2 and all(l<=n<=h for n in counts);fact=f'Two lines with {l} to {h} words each are required; the measured word counts are {counts}.'
    return ok,fact,dict(rule=rule,observation=fact)
