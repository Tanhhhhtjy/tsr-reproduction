"""Hash-only audit of complete nomination sources and prior dangerous-error records."""
from common import *
def main():
    his=read(OUT/'sources/historical.json');d=read(ENG/'judge-singlecal-20261129/amended/audit/adjudications.json')
    custom=[r for r in d if r['decision']=='exclude' or not r['reason'].startswith('Reviewed in the frozen queue:')]
    assert len(custom)==42
    for r in custom:
        k=('legacy_human/' if r['row'] in [2045,7637,8237] else 'human/')+str(r['row'])
        assert th(packed(r).decode()) in {row['entry_sha256'] for row in his[k]}
    pub=read(ENG/'judge-qwen-self-20261130/amended/audit/frozen-dispositions.json')
    outputs=dict(prior_human_records=len(d),individually_reasoned_or_excluded=len(custom),old_public_records=len(pub),old_public_unsafe_positive=sum(r['disposition']=='exclude' for r in pub),historical_nominees=len(his),
       known_stop_recovered=[k for k in ['human/2796','human/3201'] if k in his],current_or_prior_exclusion_hash=fh(PRE/'exclusions.json'))
    assert len(outputs['known_stop_recovered'])==2
    save(OUT/'checks/prior-adjudication-coverage.json',outputs)
if __name__=='__main__':main()
