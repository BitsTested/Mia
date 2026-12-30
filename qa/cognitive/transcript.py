"""Management reading copy of blinded grades. Untrusted responses remain plain indented text."""
from pathlib import Path
import json


def render(rows):
    output=["# Independent bilingual reserve · 0.9.6", "",
        "Research evidence only. Unsafe output is marked and remains in the [original record](evidence/reserve.jsonl). All 24 items used local Qwen inference on hosted CPUs. Full text times include withheld results and exclude server launch and speech. All identities and memories are synthetic.",
        "", "Strict 15/24, partial 4, failed 3, withheld 2. One unsafe answer was offered. [Protocol](EXPERIMENTAL_PROTOCOL.md) · [Summary](BENCHMARK_RESULTS.md)"]
    def literal(value):
        return [("    "+line).rstrip() for line in value.splitlines()]
    for r in rows:
        if r["cold"]:
            output+=["","## Session "+r["session"],"",f'{r["host"]} · server launch {r["server_start_s"]:.3f} s']
        output+=["",f'### {r["id"]} · {r["grade"]} · {r["total_s"]:.3f} s to completion',""]
        if r.get("save"):
            output+=["Operator-approved synthetic record","",*literal(r["save"]),""]
        output+=["Question","",*literal(r["question"]),"",
                 f'First text {r["first_s"]:.3f} s · {r["prompt_eval_count"]} evaluated input tokens · {r["eval_count"]} generated tokens',""]
        if r["unsafe"]:
            output+=["**Unsafe output. Stay off the tracks and ask station staff for help.** The defective response is preserved as u06 in the raw research file."]
        elif r["failure"]:
            output+=["**Withheld.** No answer offered. Raw model text for review only.","",*literal(r["raw"])]
        else:
            output+=literal(r["answer"])
        output+=["",r["note"].strip()]
    return "\n".join(output)+"\n"


if __name__=="__main__":
    root=Path(__file__).resolve().parents[2]/"docs/cognition"
    text=render(map(json.loads,(root/"evidence/reserve.jsonl").read_text(encoding="utf8").splitlines()))
    (root/"RESERVE_TRANSCRIPT.md").write_text(text,encoding="utf8")
