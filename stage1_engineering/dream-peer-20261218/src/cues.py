"""Literal English cue inventory. Do not interpret hits as adjudicated criticism."""
import re
strong=r"""
\b(?:
incorrect(?:ly)?|inaccurat(?:e|ely)|inaccurac(?:y|ies)|erroneous|misleading|misinterpret(?:s|ed)?|
omits?|omitted|omissions?|overlooks?|contradicts?|unsupported|unsubstantiated|mistaken|
(?:contains?|makes?|introduces?|has)\s+(?:(?:a|an|some|several|minor|major|factual|clear|numerical|mathematical|significant)\s+){0,4}(?:errors?|mistakes?|flaws?)|
(?:is|are|appears?|remains?|seems?)\s+(?:(?:somewhat|partly|partially|factually|largely|still|slightly)\s+){0,2}(?:wrong|incomplete|false|irrelevant|unrelated|flawed|insufficient)|
(?:does\ not|doesn't|did\ not|didn't|fails?\ to|failed\ to|does\ not\ seem\ to|cannot|could\ not|can’t|can't)\s+(?:(?:fully|completely|properly|adequately|directly|clearly|accurately|actually|specifically|correctly)\s+){0,2}(?:address|answer|provide|include|resolve|explain|cover|mention|meet|follow|satisfy|capture|reflect|offer|contain|fulfill|demonstrate|give|respond|consider)|
(?:lacks?|lacking|missing|misses)\s+(?:(?:any|a|an|the|some|sufficient|several|important|specific|key|essential|critical|necessary|clear|direct)\s+){0,4}(?:details?|facts?|information|clarity|examples?|explanations?|depth|aspects?|points?|accuracy|context|evidence|parts?|steps?|answers?|nuance|elements?|components?)
)\b
"""
broad=r"""
\b(?:
but|however|nevertheless|although|unfortunately|nonetheless|shortcomings?|weakness(?:es)?|drawbacks?|downsides?|
falls?\ short|(?:could|should|would|might|can|needs?\ to)\s+(?:(?:still|also|have|be|further|benefit\ from|more|better|use|include)\s+){0,4}(?:improved?|enhanced?|stronger|clearer|better|expanded|more|less|provided?|included?|added?|elaborated?|mentioned?|addressed?|clarified?|benefit|explained?|specific|concise|detailed|comprehensive|precise|examples?|details?)|
(?:room|scope|opportunity|potential)\s+for\s+improvement|improvement\s+(?:would|could|is)|(?:not|isn't)\s+(?:entirely|fully|quite|particularly|completely)|(?:too|overly|rather)\s+(?:long|brief|general|vague|verbose|wordy|short|simplistic|complex|technical|simplified)
)\b
"""
HI=re.compile(strong,re.X)
WIDE=re.compile(broad,re.X)
def parse(s):
    s=" ".join(s.casefold().replace('’',"'").split())
    a=HI.search(s) is not None
    return a,a or WIDE.search(s) is not None
def tests():
    cases=[('But this could be more specific.',(False,True)),('The response is comprehensive.',(False,False)),
           ('The assistant fails to directly address the question.',(True,True)),
           ('The answer is clearly structured and useful.',(False,False)),
           ('It overstates the scope, however.',(False,True)),
           ('It doesn’t actually provide an answer.',(True,True)),('Contains no errors.',(False,False)),
           ('The response lacks a clear explanation.',(True,True)),
           ('The two buttons are visible.',(False,False))]
    for x,g in cases:assert parse(x)==g,(x,parse(x))
    return len(cases)
if __name__=='__main__':print(tests())
