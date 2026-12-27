"""Cross-check session deliveries against files, without grading any content."""
from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[1]
pins=dict(a0="6f5ea8e1a13fb4bf5ca6c0365302ba3fc81972bfa7c81c1576af607baa1061cb",a1="653ad3c9e27f905ab03de6fc92776312f02c0f1564978fa804edef98794072d8",a2="f3486e255ce0b96ec3b801eaebf3f86de9d2df42c76bcd0005285e4999bf911e",b0="8122a51646043b5625676287fb612ecb9c1682b57b663ee24ea9ae9bddf0f2d6",b1="23cd20f9badeb82d51d912008944e7c03f02fe4188c0cf488da3e35bbc75abe2",b2="4dd72b040fdc1f46c6897b96acab2e150fd47aa4e61df25512c6d669a0234adf")
def get(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
for k,v in pins.items():
 p=root/'review'/k
 assert sha(p/'votes.json')==sha(p/'progress.json')==v==get(p/'receipt.json')['votes']
 assert get(p/'receipt.json')['packet']==sha(p/'packet.json')==get(p/'binding.json')['sha256']
 assert get(p/'receipt.json')['n']==len(get(p/'votes.json'))==186
x=root/'checks/transcription';a=get(x/'action.json')
assert sha(x/'draft.186.private')==a['old']
old=get(x/'draft.186.private');new=get(p/'votes.json')
chg=[i for i,y in enumerate(get(p/'packet.json')) if old[y['id']]!=new[y['id']]]
assert set(chg)<=set(a['released_indices'])
assert a['utc']<get(p/'receipt.json')['utc']
z=dict(receipts=pins,n=1116,match=True,unsealed_correction_indices=chg,unaffected_on_b2=186-len(chg),before_seal=True)
out=root/'checks/receipt-verification.json'
if out.exists():assert get(out)==z
else:out.write_text(json.dumps(z,sort_keys=True,indent=1)+'\n')
print(chg,186-len(chg))

