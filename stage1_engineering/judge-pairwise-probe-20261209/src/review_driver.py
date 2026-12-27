"""Two fresh, signed-in native agent CLIs. No model API client and no model-score context."""
import concurrent.futures,subprocess,re
from paths import *
from pairprobe import canonical_votes
def one(reader):
    base=RUN/'reviews'/reader;base.mkdir(exist_ok=True); packet=OUT/'packets'/f'reviewer-{reader}.jsonl'
    instr=(OUT/'packets/READ_ME.md').read_text()
    work=base/'session';work.mkdir(exist_ok=True)
    prompt=(instr+'\nOnly read the anonymous records embedded below. Do not invoke tools, read files, run code, or retrieve outside information. Return one JSON object with a votes array containing all 75 rows in order (blind_id, choice, reason). Ensure ID spelling exactly as supplied. One brief sentence for a strict choice. A tie may have empty reason.\n\n'+packet.read_text())
    if reader=='a':
        cmd=['codex','exec','--ignore-user-config','--ignore-rules','--skip-git-repo-check','--ephemeral','--sandbox','read-only','--cd','/tmp','-c','web_search="disabled"','-c','features.shell_tool=false','-c','model_reasoning_effort="medium"','-o',str(base/'answer.txt'),'-']
    else:
        cmd=['claude','-p','--safe-mode','--no-session-persistence','--tools','','--strict-mcp-config','--output-format','json','--system-prompt','Independent blind reviewer. Evaluate only the supplied packet and return the requested JSON.']
    save(base/'start.json',dict(start=utc(),cmd=cmd,packet_sha=sha(packet),instructions_sha=sha(OUT/'packets/READ_ME.md')))
    with (base/'stdout.log').open('w') as output,(base/'stderr.log').open('w') as err:
        proc=subprocess.run(cmd,input=prompt,text=True,stdout=output,stderr=err,cwd='/tmp',env={k:v for k,v in os.environ.items() if k not in ('ANTHROPIC_API_KEY','OPENAI_API_KEY')})
    save(base/'exit.json',dict(exit=proc.returncode,utc=utc(),session_closed=True))
    if proc.returncode:raise RuntimeError(f'reviewer {reader} exited {proc.returncode}')
    if reader=='a':txt=(base/'answer.txt').read_text()
    else:
        response=read(base/'stdout.log');assert not response.get('is_error');txt=response['result']
    txt=txt.strip()
    if txt.startswith('```'):txt=re.sub(r'^\s*```(?:json)?\s*|\s*```\s*$','',txt)
    votes=json.loads(txt)['votes']
    canonical_votes(votes,read(OUT/f'private/map-{reader}.json'))
    dst=base/'votes.jsonl';dst.write_text(''.join(json.dumps(v,ensure_ascii=False)+'\n' for v in votes))
    save(base/'receipt.json',dict(packet_sha=sha(packet),votes_sha=sha(dst),rows=len(votes),agent_family='OpenAI Codex' if reader=='a' else 'Anthropic Claude Code',blind=True,oauth_agent=True,session_closed=True,utc=utc()))
def main():
    while not (RUN/'micro.json').exists():
        if (RUN/'summary.json').exists():return
        time.sleep(8)
    if read(RUN/'micro.json')['valid']<44:return
    errors={}
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        fs={pool.submit(one,r):r for r in 'ab'}
        for f in concurrent.futures.as_completed(fs):
            try:f.result()
            except Exception as e:errors[fs[f]]=str(e)
    save(RUN/'reviews/status.json',dict(errors=errors,at=utc(),finished=not errors))
if __name__=='__main__':main()
