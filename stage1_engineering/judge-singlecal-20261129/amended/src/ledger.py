"""Status reporting without opening future scientific panels."""
import sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_common import *

def record(status,action,detail=None):
    origin=load(PARENT/'resource-ledger.json')
    leases=[load(p) for p in sorted((OUT/'leases').glob('*.json'))]
    now=time.time()
    seconds=sum(r.get('end',now)-r['start'] for r in leases if r.get('gpu_uuid'))
    hours=origin['gpu_hours']+seconds/3600
    put('resource-ledger.json',dict(previous_gpu_hours=origin['gpu_hours'],amended_gpu_hours=seconds/3600,total_group_gpu_hours=hours,cap=12,
          safety_screen_hardware='CPU',api_calls=0,api_usd=0,updated=now,leases=leases,availability_log='logs/availability.jsonl'))
    v=load(OUT/'audit/verification.json')
    sm=OUT/'preflight/masked-smoke.json';init=OUT/'formal/initialization.json';fit=OUT/'formal/fit.json'
    s1=OUT/'formal/stage1.json';s2=OUT/'formal/stage2.json';ret=OUT/'formal/retention.json';tsr=OUT/'formal/tsr.json'
    commits=sorted((OUT/'formal/checkpoints').glob('[0-9][0-9][0-9][0-9]/commit.json'))
    steps=sorted((OUT/'formal/steps').glob('[0-9][0-9][0-9][0-9]/receipt.json'))
    count=int(steps[-1].parent.name) if steps else 0
    sumry=dict(outcome=status,action=action,detail=detail,updated=now,binding=binding(),audit=v,
        formal_fits=int(init.exists()),completed_formal_steps=count,latest_durable_step=int(commits[-1].parent.name) if commits else 0,
        smoke=load(sm) if sm.exists() else None,finished_formal_fit=fit.exists(),stage1=load(s1) if s1.exists() else None,
        stage2=load(s2) if s2.exists() else None,retention=load(ret) if ret.exists() else None,TSR=load(tsr) if tsr.exists() else None,
        resource_ledger='resource-ledger.json',cumulative_gpu_hours=hours,safety_screen_gpu_hours=0,external_api_calls=0,usd=0)
    put('summary.json',sumry)
    guards=(f"公开开发门已完成，失败项 {load(s1)['failed']}。" if s1.exists() and not load(s1)['passed'] else
            '候选科学门当前均未测量。' if not s1.exists() else f"公开开发门已通过，后续状态见机器回执。")
    report=f"""# A-SingleCal 安全修正执行回执

**{action}** 当前状态为 \`{status}\`。{detail or ''}

原 5,108 对均经过筛查，1,043 个命中项已裁定。排除行 2045、7637、8237，保留 5,105 对。两个独立实现从冻结原始数据得到逐字节相同的排除清单，SHA-256 为 \`{v['identical_file_sha256']}\`。独立复核复用了冻结的逐项裁定。规则筛查的绝对召回率未知。[逐项裁定](audit/adjudications.json) · [独立核验](audit/verification.json)

原 1,277 块中第 69、552、1264 块各 mask 一个槽位；逐块比对通过，保留对的有理数权重、分母 4 和回放位置均已核实。完整拟合对应 10,210 次保留候选前向。[调度](audit/masked-schedule.json)

可丢弃的 masked smoke {'已通过' if sm.exists() else '尚未完成'}。正式拟合 {int(init.exists())} 次，已有 {count}/1277 步回执。{guards}累计 {hours:.5f}/12 A800 卡时，外部 API 0 次、费用 $0。[机器回执](summary.json) · [资源与命令](resource-ledger.json)
"""
    (OUT/'REPORT.md').write_text(report)
if __name__=='__main__':record(*sys.argv[1:])

