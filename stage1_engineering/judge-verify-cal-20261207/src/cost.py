"""Estimate-only envelopes from previous GPU ledgers, in A800-40GB equivalents."""
from rules import read,save,PUBLIC,OLD

def main():
    pub=read(PUBLIC/"summary.json");cl=read(PUBLIC.parent/"summary.json")
    rate_public=sum(v["tokens_total"] for v in pub["health"].values())/read(PUBLIC/"resource-ledger.json")["total_seconds"]
    closed_tokens=sum(len(read(f)["output_ids"]) for f in (PUBLIC.parent/"raw").glob("*/receipt.json"))
    rate_closed=closed_tokens/read(PUBLIC.parent/"resource-ledger.json")["total_seconds"]
    fit=sum(l["charged_seconds"] for l in read(OLD/"resume/run/resource-ledger.json")["leases"] if l["stage"]=="fit")/3600
    ht=pub["health"]["public"]["tokens"]["mean"]
    pt=cl["health"]["closed"]["length"]["mean"]
    n_greedy=10210+2304
    pilot=9*4*2*4*8
    draws=2304*8
    greedy=10210*ht+2304*pt
    def hours(lo,hi):
        return [lo/max(rate_public,rate_closed)/3600,hi/min(rate_public,rate_closed)/3600]
    g=hours(greedy,greedy*1.25)
    pilot_hours=hours(pilot*75,pilot*110*1.15)
    remaining=hours((draws-pilot)*75,(draws-pilot)*110*1.15)
    def scenario(speed,cards):
        cache=[h*(256+(n_greedy-256)/v)/n_greedy for h,v in zip(g,speed)]
        stages={"pilot_K8":pilot_hours,"full_K8_excluding_pilot":[h/v for h,v in zip(remaining,speed)],
                "human_program_greedy":cache,"batch_2_4_8_vs_serial_extra":[.7,1.85],
                "KL_gradient_restore":[2.,3.75],"one_fit":[fit*1.50,fit*2.35],
                "closed_four_arms":[3.5,5.],"public_287_plus_4":[1.15,1.75],"pool_112":[.23,.40]}
        ret={}
        for k,v in stages.items():
            parallel=1 if k in ("one_fit","KL_gradient_restore","batch_2_4_8_vs_serial_extra") else cards
            eff=.85 if parallel>1 else 1.
            ret[k]=dict(card_hours=[x/eff for x in v],wall_hours=[x/(eff*parallel) for x in v])
        return dict(stages=ret,full_path_card_hours=[sum(v["card_hours"][i] for v in ret.values()) for i in (0,1)],
                    full_path_wall_hours=[sum(v["wall_hours"][i] for v in ret.values()) for i in (0,1)])
    row=152064*2
    save("checks/cost.json",dict(status="ESTIMATES_ONLY_NO_GPU",hard_cap=None,API_USD=0,
         evidence=dict(public_rate=rate_public,closed_rate=rate_closed,old_charged_fit_hours=fit),
         counts=dict(greedy=n_greedy,draws=draws,pilot_sources=72,pilot_directions=288,pilot_draws=pilot,
                     rest_draws=draws-pilot,greedy_tokens=greedy,sampling_token_range=[draws*75,draws*110]),
         assumptions=["Sequential stage walls, excludes CPU and review latency; measure all postfit panels even after scientific failure.",
            "Pilot single-sequence reference per draw; 75-110 tokens assumed + up to 15% longer latency. Pilot included exactly once. Stage timing includes no future research extension.",
            "4-card sharding efficiency .85; conservative qualified B2-or-better hypothetical speedup 1.6-2.2. No measured speedup claimed for B2/B4/B8. Before use require largest passing 254/256 batch & RNG invariance for K8. Roll back independently to single. Serial fit and gradient witnesses.",
            "Worst qualifying batch supplies the planning range; sample I/O savings not counted as measured gains; every cost & ETA updated after pilot and batch witness."],
         one_card_single=scenario([1,1],1),four_card_single=scenario([1,1],4),
         one_card_qualified=scenario([2.2,1.6],1),four_card_qualified=scenario([2.2,1.6],4),
         storage_GB_decimal=dict(greedy_full_score_rows=n_greedy*row/1e9,K8_full_score_rows=draws*row/1e9,
           all_generated_ids_cap=(n_greedy+draws)*192*4/1e9,KL_96_open_plus_24_dialogue_typical=(96*72+24*180)*row/1e9,
           KL_teacher_cap=(96*192+24*384)*row/1e9,eval_all_rows_typical=((1536+582+112)*75+1536*8)*row/1e9,
           eval_all_rows_cap=((1536+582+112)*192+1536*10)*row/1e9,optimizer_receipts_extra_GB=[8,20],
           routine_free_recommended_GB=110,high_CAP_recommended_GB=190,
           policy="Cache native IDs incl EOS, first-digit whole-vocab row only + hashed receipts/bindings. Full teacher rows only on actual KL directions. All evaluation logits. BF16 bytes; account logits hashes, restart points, scratch and dtype. Do not store every fit/cache vocabulary row.")))
if __name__=="__main__":
    main()
