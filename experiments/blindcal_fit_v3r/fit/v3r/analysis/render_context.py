"""Rebuild comparison and cost notes using only released tables and verified aggregate receipts."""
import hashlib
import json
import math
import sys
import datetime as dt
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from gatecard import obj, compute, digest
from verify_aggregates import verify

HISTORY = "5cbbc6abfe2d84e7d5d3931524fecaa0cc6b7e9484c3f56bb1c6df55c2a39514"
MODELS = ["原版直接打分","原版单答自由核对","ScoreCal","原版零训练并排","PairCal","盲清单并排 B"]


def historical():
    # The repository copy has different hyperlinks. Its numerical tables must be byte-identical.
    root = HERE.parents[3]
    paths = [root / k / "STAGE2_REPORT.md" for k in ("judge-blind-checklist-20261227", "blind_checklist")]
    text, = [p.read_text(encoding="utf-8") for p in paths if p.is_file()]
    rows = [t for t in text.splitlines() if t.startswith("|")]
    assert hashlib.sha256(("\n".join(rows)+"\n").encode()).hexdigest()==HISTORY
    tables=[]
    for t in rows:
        cells=[x.strip().replace("**","").split("（")[0] for x in t.strip("|").split("|")]
        if cells[0]=="判官":
            tables.append({})
        if cells[0] in MODELS:
            assert cells[0] not in tables[-1]
            tables[-1][cells[0]]=cells[1:]
    assert len(tables)==6
    main, same, spans, diverse, consensus, public=tables
    result=[]
    for model in MODELS:
        double,single,pvote,dvote,correct,anchor=main[model]
        assert spans[model][0]==pvote
        assert sum(int(v.split("/")[0]) for v in (public[model][0],public[model][2]))==int(correct.split("/")[0])
        if model in diverse:
            assert dvote==consensus[model][0]
            assert same[model][-2]==spans[model][-3].split("/")[0]
            stability=[same[model][1],same[model][-1],diverse[model][0],diverse[model][-1],public[model][-1]]
        else:
            assert dvote=="未测"
            stability=["—","—","未测","未测","—"]
        result.append([model,double,single,correct,pvote,dvote,spans[model][-2],*stability])
    return result


def table(title, rows):
    s=["| "+" | ".join(title)+" |","|---"+"|---:"*(len(title)-1)+"|"]
    for row in rows:
        assert len(row)==len(title)
        s.append("| "+" | ".join(map(str,row))+" |")
    return "\n".join(s)


def comparison(z):
    stats=z["metrics"]
    c,u,d=stats["closed_detail"],stats["pool_detail"],stats["diverse"]["default"]
    def ratio(x,k,n):return f"{x[k]}/{x[n]}"
    view=z["final"]["diagnostics"]["closed_views_correct"]
    assert [c["n"],u["n"],d["n"]]==[384,315,193]
    now=["**BlindCheck-Cal v3**",f'{stats["closed"][0]}/192',f'{view}/384',f'{stats["public_correct"]}/272',
         ratio(u,"matches","consensus"),ratio(d,"matches","consensus"),f'{stats["pool"][0]}/10',
         ratio(u,"flips","n"),ratio(u,"wide_flips","wide"),ratio(d,"strict_same","n"),ratio(d,"wide_flips","wide"),f'{stats["public"][-1]}/272']
    entries=historical()+[now]
    return "\n\n".join(["## 同一批开发面板上的对照",
        table(["判官","闭式双对","闭式单对","公开排对","同温共识","多温共识","同温双差达标组"],[r[:7] for r in entries]),
        table(["判官","同温总反转","同温宽差反转","多温同向","多温宽差反转","公开反转"],[[r[0],*r[7:]]for r in entries if r[7]!="—"]),
        "前三种单个回答打分的方法没有并排换序过程。原版直接打分的读出温度为 1，其余各行为 3。共识只计两票明确选同一回答的原始对，未合并补审票。宽差满足消偏分差绝对值至少 0.30，每种判官的宽差子集可以不同。",
        "历史读数逐表提取自上一轮 [STAGE2_REPORT.md](../judge-blind-checklist-20261227/STAGE2_REPORT.md)，只查看聚合表。新旧配置同时涉及训练、提示和输入可见性的变化，只能描述差异，不能把增益单独归因于其中一项。"])


def leases(s,t):
    res=s["resources"]
    a=res["segments"][-1]
    assert a["segment"]==6 and a["wall_s"]==t["elapsed_s"]
    assert a["devices"]["return.json"]==t["release"] and a["approval_sha"]==t["auth"]
    assert all(abs(dt.datetime.fromisoformat(t[k]).timestamp()-a["handshake"][k])<.00101 for k in ("ready","go"))
    assert t["readings"]==s["evaluation"]["coverage"]["total"]
    assert math.isclose(res["combined"],res["fit_includes_native_supply"]+res["d2_exclusive"])
    assert all(a["unique_counts"][k]==t["details"][k]["directions"]for k in ("postq","postc","postb"))
    def hour(k):return t[k][11:23]
    def upper(x):return f"{math.ceil(x*100000)/100000:.5f}"
    w="未观察到符合条件的接回，不能认定上游已接回。"
    if a["watchdog_lineage_verified"]:
        w=f'断开后第 {a["observe_watchdog_s"]:.3f} 秒首次观察到两卡均至少 24 GiB，进程祖先均含原看门狗。'
    else:
        q=obj("analysis/final_return.json")
        sl=q["supplement"]
        assert sl["primary_observation"]==a["devices"]["post-release.json"] and sl["release_receipt"]==t["release"]
        assert q["watchdog_confirmed_supplement"] and not q["watchdog_confirmed_in_first_30s"]
        assert all({row["uuid"] for row in item["processes"]}==set(a["uid"]) and
            all(row["watchdog_lineage"] and row["MiB"]>=24*1024 and row["ancestors"][1]["pid"]==sl["watchdog_pid"]
                for row in item["processes"]) for item in sl["samples"])
        w=(f'最初 30 秒的监控直到 {q["initial_last_snapshot"][11:23]} 还没有看到接回，所以原账单中的 watchdog_lineage_verified 保留为 false。'
           f'随后[两次只读核查](fit/v3r/analysis/final_return.json)均见原看门狗 {sl["watchdog_pid"]} 的子进程 {sl["samples"][0]["processes"][0]["pid"]} 占用两卡，各 {sl["samples"][0]["processes"][0]["MiB"]:,} MiB。'
           f'按进程启动时钟估计，该子进程在断开后约 {q["estimate"]["estimated_process_start_delay_s"]:.1f} 秒启动。'
           f'首个保存完整祖先链的补充读数在 {q["first_followup_cst"][11:23]}，至迟此时已接回。进程启动时刻不能等同于显存到位时刻。')
    timeline=[]
    for k,name in zip(("postq","postc","postb"),("盲解 Q","单答提取 C","双序评分 B")):
        x=t["details"][k]
        timeline.append([name,x["directions"],x["n_batches"],f'{x["tokens"]:,}',x["start"][11:19],x["sealed"][11:19],
                         f'{x["elapsed_s"]:.2f}',f'{x["barrier_s"]:.2f}',f'{x["max_allocated_gib"]:.2f}',f'{x["max_reserved_gib"]:.2f}'])
    return "\n\n".join(["### 第六段仅做末步推理",
        f'12 月 29 日另行批准一次 3,300 秒窗口。北京时间 {hour("ready")} 发出 READY，{hour("go")} 收到 GO。授权后完成两卡 28 GiB 分配的较晚时刻距 GO 为 {max(t["time_to_protected_s"]):.3f} 秒。每个进程均只加载指定末步，可训练参数为零。三个阶段使用同一对常驻进程。',
        table(["阶段","方向","批数","词元","开始","封存","写完耗时 s","封存耗时 s","分配峰值 GiB","保留峰值 GiB"],timeline),
        f'两张卡的退出指令相隔 {a["return_skew_us"]:.2f} 微秒。{hour("clock_release")} 两进程均正常退出。连续两次确认两卡无计算进程且均低于 100 MiB 后，于 {hour("clock_socket_close")} 关闭连接。主机可用内存 {a["available_gib"]:.2f} GiB。原始观察持续 {a["release_confirmation_s"]:.1f} 秒。日志未发现外来计算进程与本次测量重叠。{w}',
        f'本段从 GO 至关闭连接共 {a["wall_s"]:.3f} 秒，余量 {t["unused_s"]:.3f} 秒，消耗 {a["gpu_hours"]:.5f} A800 卡时。六段含同源供给、缓存、训练和本次测量，合计不超过 {upper(res["fit_includes_native_supply"])} 卡时，其中训练两段 {res["training_only"]:.5f} 卡时。另计 D2 微验证 {res["d2_exclusive"]:.5f} 卡时，D2 与 Fit 合计不超过 {upper(res["combined"])} 卡时。上界来自第 5 段的异常退出保守计时，不含 D0、D1 和其他项目。',
        "原始 [握手与三次设备读数](fit/v3r/run/segments/06/devices/granted.json)、[退卡与断开](fit/v3r/run/segments/06/devices/return.json)、[接回观察](fit/v3r/run/segments/06/devices/post-release.json)、[分段复算](fit/v3r/analysis/socket_timing.json)及[资源账](fit/v3r/run/resources.json)可在工程目录逐项核对。"])


if __name__=="__main__":
    assert __debug__
    if sys.argv[1:]==["history"]:
        print(json.dumps(historical(),ensure_ascii=False))
    else:
        assert sys.argv[1:] in (["comparison"],["leases"])
        s=obj("FIT_SUMMARY.json")
        assert verify()["verified"] and compute()==obj("analysis/gatecard.json")
        print(comparison(s["evaluation"]) if sys.argv[1]=="comparison" else leases(s,obj("analysis/socket_timing.json")))
