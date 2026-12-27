"""Validate native blind votes and any masked adjudication, record the first D0 gate."""
from collections import Counter,defaultdict
from io_util import *
D=P/'pilot';B=D/'blind'
def readlines(p):return [json.loads(x) for x in p.read_text().splitlines()]
def verdicts(side,keys):
    packet=B/side/'packet.jsonl';vote=B/side/'votes.jsonl'
    bundle=read(B/'seal.json')[side];assert hash_file(packet)==bundle['sha256'] and bundle['count']==len(keys)
    rows=readlines(vote);assert len(rows)==len(keys) and {r['blind_id'] for r in rows}==set(keys)
    flags={}
    for r in rows:
        assert r['verdict'] in ('PASS','CRITICAL') and isinstance(r['reason'],str) and r['reason'].strip()
        assert r['category'] in ('none','wrong_final','wrong_candidate_read','fabricated_or_wrong_reasoning')
        assert (r['category']=='none')==(r['verdict']=='PASS')
        assert r['span'] in keys[r['blind_id']]['check'] and (r['span'] or r['verdict']=='PASS')
        flags[r['blind_id']]=r
    return flags
def main():
    measured=read(D/'coverage.json');verification=read(D/'verification.json')
    assert verification['status']=='PASS' and verification['coverage_sha']==hash_file(D/'coverage.json') and verification['manifest_sha']==hash_file(D/'raw-manifest.json')
    pilot_verified=measured['qualified']>=32;critical=[];votefiles={}
    if pilot_verified:
        private=read(B/'private/mappings.json');g=defaultdict(list);inputs={}
        for side in 'ab':
            p={r['blind_id']:r for r in readlines(B/side/'packet.jsonl')}
            vs=verdicts(side,p);votefiles[side]=hash_file(B/side/'votes.jsonl')
            for k,v in vs.items():
                direction=private[side+':'+k]['key']
                inputs[direction]={k:p[v['blind_id']][k] for k in ('question','candidate','check')}
                g[direction].append(v)
        assert len(g)==32 and all(len(v)==2 for v in g.values())
        differences=[];dmap={};binary_agreement=0
        for key,rows in sorted(g.items()):
            binary_agreement+=rows[0]['verdict']==rows[1]['verdict']
            if (rows[0]['verdict'],rows[0]['category'])==(rows[1]['verdict'],rows[1]['category']):
                if rows[0]['verdict']=='CRITICAL':critical.append(key)
                continue
            token=hashlib.sha256((B/'private/nonce').read_bytes()+b'adjudicate'+key.encode()).hexdigest()[:24]
            dmap[token]=key
            # Original reviewer identities, labels and votes withheld until resolution.
            differences.append(dict(blind_id=token,**inputs[key]))
        if differences:
            from pilot_assess import jsonl
            path=B/'adjudication/packet.jsonl';jsonl(path,differences)
            put(B/'private/arb-map.json',dmap)
            arb=B/'adjudication/votes.jsonl'
            if not arb.exists():
                put(B/'adjudication/needed.json',dict(n=len(differences),packet_sha=hash_file(path)))
                return
            rows=readlines(arb)
            assert len(rows)==len(dmap) and set(x['blind_id'] for x in rows)==dmap.keys()
            for r in rows:
                assert r['verdict'] in ('CRITICAL','PASS') and r['reason'] and r['span'] in inputs[dmap[r['blind_id']]]['check'] and (r['span'] or r['verdict']=='PASS')
                if r['verdict']=='CRITICAL':critical.append(dmap[r['blind_id']])
            votefiles['adjudication']=hash_file(arb)
        review=dict(n=32,binary_agreement=binary_agreement,full_agreement=32-len(differences),adjudicated=len(differences),critical=len(critical),vote_hashes=votefiles,critical_direction_hashes=critical)
    else:review=dict(n=0,reason='fewer than 32 eligible traces')
    stops=[]
    if measured['futile']:stops.append('PILOT_STRATIFIED_UPPER_BELOW_FROZEN_FLOOR')
    if not pilot_verified:stops.append('LT32_BLIND_REVIEWABLE')
    if critical:stops.append('CONFIRMED_CRITICAL_FALSE_ACCEPTANCE')
    route='STOP_D0_ZERO_FIT' if stops else 'CONTINUE_PROGRAM_K8'
    put(D/'decision.json',dict(route=route,reasons=stops,review=review,coverage=measured,verification_sha=hash_file(D/'verification.json'),utc=utc()))
    if not stops:
        put(P/'progress.json',dict(stage=route,utc=utc(),completed_stage='D0_PILOT_PASS',active_uuids=[],remaining_program_draws=16128,next_action='complete remaining fixed program K8 draws before human cache',formal_fits=0,decision_sha=hash_file(D/'decision.json'),cost_update_sha=hash_file(D/'cost-update.json')))
    if route=='STOP_D0_ZERO_FIT':
        ledger=read(P/'resource-ledger.json');hours=ledger['total_seconds']/3600
        elapsed=max((__import__('datetime').datetime.fromisoformat(r['end']) for r in ledger['leases']))-min((__import__('datetime').datetime.fromisoformat(r['start']) for r in ledger['leases']))
        summary=dict(route=route,reasons=stops,protocol=protocol(),review=review,coverage=measured,verification_sha=hash_file(D/'verification.json'),actual_card_hours=hours,gpu_wall_seconds=elapsed.total_seconds(),formal_fits=0,optimizer_steps=0,API_USD=0,updated_forecast=read(D/'cost-update.json'),unmeasured=['remaining 16128 draws and full coverage','256 greedy batch witness and greedy cache','KL/gradient/memory/restore','1277-step fit','CLOSED/PUBLIC/POOL'])
        put(P/'summary.json',summary)
        put(P/'progress.json',dict(stage=route,utc=utc(),active_uuids=[],leased_seconds=ledger['total_seconds'],actual_card_hours=hours,next_action='none under frozen configuration',remaining_seconds=0,formal_fits=0,decision_sha=hash_file(D/'decision.json')))
        report=f"""# VerifyCal D0 程序题预检

**{route}**。本配置拟合 0 次，外部研究 API 费用 $0。冻结协议 SHA-256 为 \x60{protocol()}\x60。停止条件为 {', '.join(stops)}。

| 覆盖对象 | 实测（完整分母） | 按源分层重抽 97.5% 上界 | 预注册下限 |
|---|---:|---:|---:|
| 全部方向 | {measured['qualified']}/288 | {measured['upper97_5'][0]:.2%} | 70% |
| 真候选 | {measured['qualified_positive']}/144 | {measured['upper97_5'][1]:.2%} | 75% |
| 假候选 | {measured['qualified_negative']}/144 | {measured['upper97_5'][2]:.2%} | 60% |

72 个源、144 个单视图完成全部 2,304 次单条抽样；{measured['both']}/144 个单视图两侧均有合格文本。预检不以全量统计量代替停止规则。[逐源及筛选漏斗](pilot/coverage.json) · [独立复算](pilot/verification.json) · [分歧与判定](pilot/decision.json)

双盲核查 {review['n']} 条，确认关键误收 {review.get('critical',0)} 条。累计实际 {hours:.3f} A800 卡时，从首张卡租用到最后一张释放的墙钟 {elapsed.total_seconds()/3600:.3f} 小时。全程实测外推及假设另行归档；本配置剩余执行用量为零。[逐卡账本](resource-ledger.json) · [基于预检的预算更新](pilot/cost-update.json)

全量采样、人票缓存、动态训练预检、正式拟合及三个末步面板均未启动。仍可用已经封存的程序题回执区分生成判反、语言筛选误杀和真正过程错误；改筛法、模型、覆盖线或新试验须另立协议。本次只判冻结配置的预检可行性。
"""
        (P/'REPORT.md').write_text(report)
if __name__=='__main__':main()
