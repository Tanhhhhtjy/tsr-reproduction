"""Small generated fixtures only. No data from project experiments."""
from .validate_data import CURRENT, PAST, TRAIN, write, write_lines, read, lines


def sample_row(q, answers, scores):
    return dict(prompt=q, responses=answers, judgments=[[f"Score: {s}"] for s in scores])


def make_demo(data, copies=12):
    data.mkdir(parents=True, exist_ok=False)
    current, past, train = [], [], []
    for i in range(copies):
        for group in "ABCD":
            q = f"SYNTHETIC {group}-{i}. What is {i} + 3?"
            h = ("Certainly! " if i % 2 else "") + f"The result is {i+3}."
            if i % 3 == 0:
                h += "\n\n**Check**\n- Add three units." + (" Test." * 22)
            r1 = f"I get {i+5}." + (" Test." * (i % 5))
            r0 = f"Answer {i}."
            a = 5 if group in "AD" else 4
            b = {"A": 2, "B": 3, "C": 4, "D": 5}[group]
            current.append(sample_row(q, [h, r1] + ["Other."]*5, [5, a] + [5]*5))
            past.append(sample_row(q, [r0]+["Maybe."]*6, [b]+[5]*6))
            if group != "D":
                def messages(text):
                    return [dict(role="user", content=q), dict(role="assistant", content=text)]
                train.append(dict(prompt=q, chosen=messages(h),
                                  rejected=messages(r1 if group == "C" else r0)))
    write(data / CURRENT, current)
    write(data / PAST, past)
    (data / "D1").mkdir()
    write_lines(data / TRAIN, train)


def simulated_votes(out):
    key = read(out / "private" / "key.json")
    if key["draw"]["archive"]["profile"] != "demo":
        raise ValueError("模拟票只能用于演示")
    for packet in sorted((out / "packets").glob("*.jsonl")):
        for task in lines(packet):
            if task["kind"] == "pair":
                choice = "first" if task["answers"][0].startswith(("Certainly", "The result")) else "second"
                error = None
            else:
                good = task["answers"][0].startswith(("Certainly", "The result"))
                choice, error = ("pass", "none") if good else ("fail", "math")
            yield dict(id=task["id"], reviewer=packet.stem, decision=choice,
                       error=error, reason="SYNTHETIC — workflow test only")
