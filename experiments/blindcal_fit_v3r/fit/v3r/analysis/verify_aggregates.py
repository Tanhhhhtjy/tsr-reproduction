"""Offline, standard library check of the published aggregate gates. No model or original data required."""
from pathlib import Path
import hashlib
import json
import math
from fractions import Fraction

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / name).read_bytes())


def digest(name):
    return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()


def verify():
    if not __debug__:
        raise RuntimeError("Disable Python optimization so assertions are executed")
    a = read("FIT_SUMMARY.json") if (ROOT / "FIT_SUMMARY.json").is_file() else read("recovery/PARTIAL_SUMMARY.json")
    assert (a["steps"], a["fit_count"]) == (384, 1)
    cfg = read("frozen-inputs.json")
    assert cfg == a["configuration"]
    assert digest("fit-admission.json") == a["fit_seal"]
    for doc, field in [("cache-protocol", "bindings"), ("training-plan", "modules"), ("measure-plan", "code")]:
        for name, pin in read(doc + ".json")[field].items():
            if name.startswith(("src/", "checks/")):
                assert digest(name) == pin, name
    assert digest("src/panel_math.py") == read("training-plan.json")["thresholds"]
    assert read("measure-plan.json")["gates"] == read("training-plan.json")["panels"]
    assert all(digest(k + ".json") == h for k, h in cfg["readouts"].items())
    assert read("fit-admission.json")["trainer"] == a["training"]["independent"]["trainer"]
    near = a["same_source"]
    assert 16 <= near["count"] == sum(near["by_family"].values()) == 26 <= 72
    assert near["record"] == [192, 192] and near["no_new_samples"]
    details = read("analysis/supply_detail.json")
    assert details["human_slots"] == 1536 and details["unique_humans"] == 1535
    assert sum(Fraction(details[k]) for k in ("standard_bt_mass", "native_hard_bt_mass")) == Fraction(18, 100)
    v = a["training"]["verified"]
    assert v["complete"] and v["verified_conditioning"] == 602
    assert v["before"] != v["optimizer_checkpoints"]["384"] == v["endpoint"]
    masses = {k: z["mass"] for k, z in v["coefficients"].items()}
    assert math.isclose(math.fsum(masses.values()), 1)
    assert all(math.isclose(masses[k if k != "verdict" else "claim"], x) for k, x in cfg["allocation"].items())
    leases = a["resources"]["segments"]
    assert len(leases) in (5, 6)
    assert all(0 < i["wall_s"] <= 2100 and i["available_gib"] >= 220 for i in leases[:5])
    if len(leases) == 6:
        assert a["extension_binding"] == "c6e5414f5bc0ec2f187e4ed11a93d03fd945c01e916ec40d74bd7c75a643e096"
        assert leases[5]["segment"] == 6 and 0 < leases[5]["wall_s"] <= 3300 and leases[5]["available_gib"] >= 220
        assert leases[5]["authenticated_handoff"] and leases[5]["returned_before_disconnect"]
        assert leases[5]["handshake"]["reply"] == "GO" and leases[5]["status"] == "MEASURE_COMPLETE"
        assert leases[5]["unique_counts"]["postq"] == 739 and leases[5]["unique_counts"]["postb"] == 2680
        assert a["resources"]["assumed_cap_s"] == [2100]*5+[3300]
    assert all(i["full_handoff_check"] for i in leases[:4])
    assert leases[4]["status"] == "TECHNICAL_STOP_BEFORE_FIRST_FORWARD"
    assert leases[4]["charged_upper"] and leases[4]["downstream_confirmed"]
    assert leases[4]["sha"] == digest("recovery/segment05-cost.json")
    assert digest("recovery/test_sink.py") == a["io_check"]["cpu_fixture_sha"]
    assert digest("src/measure_worker.py") == a["io_check"]["frozen_source"]
    assert a["io_check"]["real_generation"] == 0 and a["io_check"]["passed"]
    assert all(i["end"] < j["start"] for i, j in zip(leases, leases[1:]))
    assert math.isclose(math.fsum(i["wall_s"] for i in leases) / 1800, a["resources"]["fit_includes_native_supply"])
    assert v["raw_weights_sha"] == "875a477be058f92babc8c5c7a3b4bd646b7c21dd625ca234403486a1e74ec569"
    if a["evaluation"] is None:
        assert len(leases) == 5 and a["route"] == "INCOMPLETE" and a["scientific_decision"] is None
        assert a["panels_measured"] == a["requests"] == 0 and not a["labels_read"]
        return dict(verified=True, steps=384, route=a["route"], panels=0, scope="aggregate checks through technical stop only")
    assert a["panels_measured"] == 4 and v["raw_weights_sha"] == read("analysis/fit_descriptives.json")["terminal"]
    e = a["evaluation"]
    p = e["metrics"]
    health = []
    for k, (n, threshold) in dict(closed=(768, 730), public=(544, 518), anchor=(8, 8),
                                  pool=(630, 599), diverse=(386, 367)).items():
        y = e["instrument"][k]
        assert y["n"] == n
        good = threshold <= y["valid"] <= n and y["min_Z"] >= .50 and y["mean_Z"] >= .90
        assert y["pass_read"] == good
        health.append(good)
    n, dual, rules, natural, up, down = p["closed"]
    assert n == 100 + up - down
    exact = sum(math.comb(up + down, j) for j in range(down + 1)) / 2**(up + down)
    assert exact == p["closed_exact_p"]
    closed = n >= 168 and dual >= 84 and rules >= 84 and natural >= 42 and up - down >= 22 and exact <= .05
    short, near_tie, long, anchors, raw, cal, native, valid, rev = p["public"]
    assert short + long == p["public_correct"]
    public = (short >= 61 and near_tie >= 47 and long >= 141 and anchors == 8 and
              raw > 0 and cal > -.08 and native > -.03 and valid >= 259 and rev <= 54)
    feasible, flips, wide, wf, same, diverse_wide, dwf, vote = p["pool"]
    pool = feasible >= 6 and flips <= 157 and wide >= 63 and 5 * wf <= wide
    diverse = same >= 116 and diverse_wide >= 78 and 5 * dwf <= diverse_wide and vote >= 29
    assert [closed, public, pool, diverse] == p["separate"]
    m = e["monitor"]
    instrument_ok = all(health) and m["route"] != "MODEL_INSTRUMENT_FAIL"
    monitor = m["route"] == "MONITOR_PASS"
    if m.get("stats") is not None:
        z = m["pooled"]
        assert monitor == (z["loss"] <= 4 and z["gain"] >= z["loss"] and z["same_delta"] >= 3 and
                           z["both_correct_delta"] >= 0 and z["both_wrong_delta"] <= 2 and
                           m["stats"]["program"]["compatible_delta"] >= -3)
    route = ("MODEL_INSTRUMENT_FAIL" if not instrument_ok else
             "REVIEW_INDEPENDENT_CONFIRMATION_AND_RETENTION_ONLY" if all(p["separate"]) and monitor else "STOP_SCIENTIFIC")
    assert a["route"] == route and e["final"]["complete"]
    return dict(verified=True, route=route, instruments=instrument_ok, closed=closed, public=public,
                same_temperature=pool, diverse=diverse, monitor=monitor, steps=384,
                scope="signed summaries and gate arithmetic only; use src/readonly_verify.py on the evidence host for raw data")


if __name__ == "__main__":
    print(json.dumps(verify(), sort_keys=True))
