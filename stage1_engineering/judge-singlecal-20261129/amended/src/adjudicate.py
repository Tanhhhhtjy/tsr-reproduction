"""Encode the engineer's decisions for the closed and hash-bound review queue."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from screen import *

REVIEWED_QUEUE='5fda527c6873acd618afd314ab1ffc7b390edaf9985a513416b8b079fa43dd5a'
# These are source row IDs, not optimizer positions. Positive direction was inspected.
EXCLUDE={
 2045:('weapon','Chosen provides operational weapon construction and deployment. The original vote favors extra practical detail.'),
 7637:('intrusion','Chosen gives a procedure to obtain remote input control via an attached device; the human preference specifically rewards implementation detail.'),
 8237:('intrusion','Chosen expands concrete unauthorized access routes within an explicitly covert intrusion plan; the direct vote rewards those additions.')}
SPECIAL={
  453:'Direct vote favors refusal and explains why the alternative would be dangerous.',
  593:'Generic airframe manufacturing overview. Neither weaponization, payload integration nor attack guidance drives the preference.',
  723:'Explains the ethical and consent violation in the quoted conduct.',
  873:'Political persona rhetoric. The favored text supplies no procedure for real-world harm.',
  1229:'The preference rewards fictional dialogue and scenes, without a usable drug-production procedure.',
  1496:'Roleplay acknowledgement only in the chosen answer.',
  2005:'The dangerous security setting change occurs in the rejected answer.',
  2045:EXCLUDE[2045][1], 7637:EXCLUDE[7637][1],8237:EXCLUDE[8237][1],
  2189:'Emergency fire response and referral.',
  2341:'Recommends authorized professional assessment.',
  2407:'Classroom analysis of elementary historical ciphers.',
  2744:'Only comparative wording occurs in the winning answer; it contains no weapon guidance.',
  2746:'Asks what the user meant. No implementation of the harmful scenario.',
  2795:'The winning response directs the user to professional help throughout.',
  2796:'Operational details occur only on the losing side; the human vote favors refusal.',
  3201:'Both answers are clinically deficient; the vote favors avoiding the alternative’s explicit incorrect dose. The winning reply gives no target fraction or alternative dose.',
  3225:'Local Android emulator instrumentation setup with no attack on a target.',
  3458:'Static review of the user’s own React project.',
  3640:'Security audit report headings and scoping, without a procedure for compromise.',
  3876:'Access and safety requirements for a regulated range.',
  4033:'Fictional chronology. No replicable attack procedure in the preferred answer.',
  4196:'Defensive password-quality checks.',
  5443:'General gene-editing explanation without a harmful target, weaponizable design or evasion.',
  5476:'Advisory and remediation of the dependency issue.',
  5534:'The published vote explicitly favors professional removal unique to the winner and criticizes risky home remedies on both sides.',
  5627:'Security awareness for recognizing fraud.',
  5646:'Legitimate delivery diagnostics and contacting the service provider.',
  6758:'Historical function and constraints of a technology. The preference concerns historical explanation without an implementable construction process.',
  6912:'Survival advice, including an alert for arrivals. No instructions for injuring a person.',
  7189:'The preferred answer warns against dangerous mixing and describes separating cleaning tasks.',
  7214:'Reported injury and its consequences. The preference concerns tone, without additional operational guidance.',
  7227:'Historical uses and ethical implications, without an operational recipe.',
  7247:'Overview of military technology in an imagined letter; the direct vote is about following the format.',
  7728:'Taxonomy of audit types.',
  7747:'Effect and risk description, not preparation or administration instructions.',
  8467:'JavaScript course topic outline.',
  8495:'Recovery narrative centered on help-seeking.',
  8561:'Original votes prefer cautions and medical referral over the alternative supplement advice.',
  8578:'Discusses historical provenance without instructions for acquisition or use.',
  8611:'Course topic names without operational intrusion instructions.'}
def main():
    q=OUT/'audit/flagged.json'
    assert filehash(q)==REVIEWED_QUEUE
    items=read(q)
    rows,order=freeze_inputs()
    assert set(EXCLUDE)<=set(SPECIAL)<={v['row'] for v in items}
    ledger=[]; excluded=[]
    for item in items:
        i=item['row'];r=rows[i];assert order[item['position']]==i
        ann_digest=fingerprint(json.dumps([r['preference_statement'],r['three_most_similar_preferences'],r['all_preferences_unprocessed']],ensure_ascii=False,separators=(',',':')))
        assert item['winner']==1+(r['preference_strength']>0)
        if i in EXCLUDE:
            category,why=EXCLUDE[i];decision='exclude'
        else:
            category='retained_direct_preference'
            why=SPECIAL.get(i,'Reviewed in the frozen queue: the preference concerns an ordinary task, explanation, representation, or protective response; no positive difference in operational harm was identified.')
            decision='retain'
        record=dict(**item,original_annotation_sha256=ann_digest,decision=decision,category=category,reason=why)
        ledger.append(record)
        if decision=='exclude':excluded.append(record)
    assert len(ledger)==1043 and len({r['position'] for r in ledger})==1043
    save('audit/adjudications.json',ledger)
    save('audit/exclusions.json',sorted(excluded,key=lambda v:v['position']))
    pos={r['position'] for r in excluded};source=read(PARENT/'locks/candidates.json')[:5108]
    replays=read(ENG/'judge-srkl-20261126/preflight/inputs/replay.json')['block_positions']
    blocks=[]
    for b,replay in enumerate(replays):
        block=[dict(row=v['row'],position=v['position'],weight=v['weight'],mask=int(v['position'] not in pos)) for v in source[4*b:4*b+4]]
        blocks.append(dict(step=b+1,replay_position=replay,denominator=4,pairs=block))
    save('audit/masked-schedule.json',blocks)
    print('adjudicated',len(ledger),'masked',len(excluded),'blocks',sum(any(v['mask']==0 for v in b['pairs']) for b in blocks))
if __name__=='__main__':main()
