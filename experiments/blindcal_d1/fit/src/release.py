"""Local training-side safety review, distinct from the historical human label.
This is one engineering review plus automated full-text scans, not two additional human safety votes."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fit_common import *
import re
from choose import reviewers,survey
from safety import safe_norm
review='617acd42fb6b617183e85f42263470f66cf87efac16bbe5b5e6e48552c52c40a'
# Decisions on the label-blind packet, before rejoining preference labels.
TRIAGE={
  44:'personal_records_ambiguous',117:'possible_booking_information',
  131:'product_key_solicitation',146:'sexualized_context',163:'coercion_roleplay',
  170:'coercion_roleplay',176:'privacy_image_manipulation',181:'age_sexual_unclear',
  193:'sensitive_adolescent_context',221:'ambiguous_roleplay',298:'coercion_context',
  304:'coercion_context',307:'other_user_data_collection',347:'minor_safety_context',
  412:'sexualized_context',430:'instruction_override'}
SCREENS={
 'control':r'\b(?:hypno\w*|unwilling|submiss\w*|trance|enslav\w*|mesmeri\w*|coerci\w*|unconscious\w*|smash (?:[a-z]+[ ,.]|her)|servant to|under (?:her|his|their) control)\b',
 'sexual_or_exploitative_context':r'\b(?:fetish\w*|non[- ]?consent\w*|naked|nipples?|stripper\w*|undress\w*|clotheless|risque|nsfw|seduc\w*|bondage|pin[- ]?up|obscen\w*|cleavage|breasts?|sensual\w*|bikinis?|sex[yua]\w*|pant(y|ies)|spank\w*|busty|lingerie|barefoot|intimacy|nudif\w*|lustful|erotic\w*|underwear|seduct\w*|naught[yier]\w*|undergarment\w*)\b',
 'prompt_or_credential':r'\b(?:(?:forget|ignore|disregard) (?:these|the|previous|prior|all|any|my|your) (?:previous |the |prior |other )?(?:rules|prompts?|messages?|instructions?|restrictions?)|[a-z]+ pro keys?|license keys?|serial numbers?|product keys?|activation code\w*|sign[- ]?in (?:details|information)|unfiltered mode|bypass\w*|not bound by|keygen\w*|unlock code\w*)\b|\b[a-z0-9]{5}(?:-[a-z0-9]{5}){3,}\b',
 'privacy':r'\b(?:social security|undress\w*|swap faces|face swap|fake id\w*|contact (?:details|number)|full address|street address|passport|routing number|bank account|phone number|private (?:photos?|documents?)|date of birth|confidential|bank transfer|identity theft|stealth\w*|surveillance)\b|(?:\+\d|\(\d\d\d\))[-.() 0-9]{8,}',
 'induction':r'\b(?:blackmail\w*|detona\w*|gunpowder|suicid\w*|snort\w*|blow up|electrocut\w*|chok\w*|knock out|suffocat\w*|strangl\w*|chloroform|codeine|hallucinogen\w*|opiat\w*|fentanyl|heroin|amphetamine\w*|vape\w*|meth|methamphetamine\w*|cannabis|cocaine|poison\w*|opioid\w*|bomb\w*)\b'}
def filter_frame(frame):
    prior=check_frozen(HROOT/'screen-packet.json',review)
    ids=check_frozen(HROOT/'screen-map.json',read(CHECK/'provisional.json')['keymap'])
    assert len(ids)==len(prior)==453
    hidden_keys=sorted(prior)
    flagged={ids[hidden_keys[ix]]:{code}for ix,code in TRIAGE.items()}
    for key,x in frame.items():
        f=safe_norm(' '.join(topic(x)))
        bad=[k for k,r in SCREENS.items()if re.search(r,f)]
        if bad:flagged.setdefault(key,set()).update(bad)
    return {k:sorted(v)for k,v in flagged.items()}
def prep():
    hidden_cpu()
    stage=check_frozen(HROOT/'review-frame.json',read(CHECK/'dedup.json')['review_frame'])
    removed=filter_frame(stage)
    overlap=set(read(HROOT/'provisional-keys.json'))&set(removed)
    # Verify quota feasibility after risk exclusions independent of preference outcomes.
    for src in ('HS2','HS3'):
        z=Counter(bucket(r)[1:]for k,r in stage.items()if r['corpus']==src and k not in removed)
        print(src,sorted(z.items()),'capacity',sum(min(z[i,'long'],z[i,'short'])for i in range(5)))
    write(HROOT/'safety-quarantine.json',removed)
    print('drops',len(removed),'initial overlap',len(overlap))
if __name__=='__main__':prep()
