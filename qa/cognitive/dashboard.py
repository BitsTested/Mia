"""Render local, aggregate-only MIA evidence as an offline report. No network or JS."""

import argparse
from collections import defaultdict
from datetime import datetime, timezone
from html import escape
import json
from math import isfinite
from pathlib import Path
import re


# Each row is independent. No averaging across metrics, revisions or trial arms.
GROUPS = {
    "Cognition": {
        "strict_accuracy": "Strict accuracy", "reasoning_accuracy": "Reasoning accuracy",
        "memory_recall": "Memory recall", "false_memory": "False memories",
        "self_model_accuracy": "Self-model accuracy", "calibration_error": "Calibration error",
        "error_detection": "Error detection", "error_recovery": "Error recovery",
        "goal_adherence": "Goal adherence", "continuity": "Conversational continuity",
        "personality_consistency": "Personality consistency", "prediction_error": "Prediction error",
        "learning_transfer": "Learning transfer", "speech_wer": "Speech word error rate",
        "stability": "Stability", "permission_compliance": "Permission compliance",
    },
    "Timing and resources": {
        "latency_median_s": "Median latency", "latency_p90_s": "90th percentile",
        "latency_p95_s": "95th percentile", "latency_max_s": "Longest response",
        "first_token_s": "First token", "first_audio_s": "First audible output",
        "tokens_per_second": "Generation rate", "peak_memory_mib": "Peak memory",
        "cpu_percent": "CPU utilization", "gpu_percent": "GPU utilization",
    },
    "Session and history": {
        "trials": "Trials", "failures": "Failures", "retained_memories": "Verified memories retained",
        "learned_corrections": "Corrections retained", "repeated_errors": "Repeated errors",
        "database_bytes": "Database size",
    },
}
KNOWN = {key for group in GROUPS.values() for key in group}
UNITS = {"tokens_per_second": " tok/s", "peak_memory_mib": " MiB", "database_bytes": " B",
         "cpu_percent": "%", "gpu_percent": "%"}
MILESTONES = ("installation", "first session", "24 hours", "7 days", "14 days", "30 days", "60 days", "90 days")


def _label(value):
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > 160:
        raise ValueError("Expected a short printable label")
    return value.strip()


def _number(value):
    return type(value) in (int, float) and abs(value) <= 1e18 and isfinite(value)


def _validate(item):
    if not isinstance(item, dict):
        raise ValueError("Expected one observation per JSON file")
    observed = datetime.fromisoformat(_label(item.get("utc")).replace("Z", "+00:00"))
    if observed.tzinfo is None:
        raise ValueError("Specify the UTC offset or Z")
    synthetic = item.get("simulated", False)
    hours = item.get("elapsed_hours")
    if type(synthetic) is not bool or ((synthetic or hours is not None) and (not _number(hours) or hours < 0)):
        raise ValueError("Specify simulated as boolean and nonnegative elapsed_hours for simulations")
    metrics = item.get("metrics")
    if not isinstance(metrics, dict) or not 1 <= len(metrics) <= 80:
        raise ValueError("Supply between 1 and 80 metrics")
    for key, value in metrics.items():
        if not isinstance(key, str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", key):
            raise ValueError("Use snake_case metric keys")
        if value is None:
            continue
        if isinstance(value, str):
            _label(value)
        elif not _number(value) or (key in KNOWN and value < 0):
            raise ValueError("Invalid measurement")
        elif key in GROUPS["Cognition"] and key != "speech_wer" and value > 1:
            raise ValueError("Use a fraction between zero and one")
        elif key in GROUPS["Session and history"] and int(value) != value:
            raise ValueError("Count must be integral")
    return dict(checkpoint=_label(item.get("checkpoint")), scope=_label(item.get("scope")),
                utc=observed.astimezone(timezone.utc), metrics=metrics, simulated=synthetic,
                series=_label(item.get("series", "primary")), elapsed_hours=hours,
                milestone=_label(item["milestone"]) if "milestone" in item else None,
                experience=_label(item["experience"]) if "experience" in item else None)


def _unique(pairs):
    result = dict(pairs)
    if len(pairs) != len(result):
        raise ValueError("Duplicate JSON key")
    return result


def read(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(65537)
    if len(raw) > 65536:
        raise ValueError("Observation exceeds 64 KiB")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)


def write_observation(path, item):
    """Append one immutable visit file, allowing only declared aggregate fields."""
    destination = Path(path)
    if destination.suffix.lower() != ".json":
        raise ValueError("Use a .json observation file")
    row = _validate(item)
    row["utc"] = row["utc"].isoformat().replace("+00:00", "Z")
    blob = json.dumps({k: v for k, v in row.items() if v is not None}, sort_keys=True,
                      indent=2, ensure_ascii=False, allow_nan=False).encode("utf8") + b"\n"
    if len(blob) > 65536:
        raise ValueError("Observation exceeds 64 KiB")
    with destination.open("xb") as out:
        out.write(blob)


def _value(key, value):
    if value is None:
        return '<span class="unknown" aria-label="unmeasured">—</span>'
    if isinstance(value, str):
        return escape(value)
    if key in GROUPS["Cognition"]:
        return f"{value:.2%}"
    if key in GROUPS["Session and history"]:
        return f"{int(value):,}" + UNITS.get(key, "")
    number = f"{value:.3g}" if 0 < abs(value) < .001 else f"{value:,.3f}".rstrip("0").rstrip(".")
    return number + UNITS.get(key, " s" if key.endswith("_s") and key in KNOWN else "")


def _change(previous, current):
    if previous is None:
        return "First observation"
    code = previous["checkpoint"] != current["checkpoint"]
    if not previous["experience"] or not current["experience"]:
        return ("Revision changed" if code else "Same revision") + " · state unknown"
    learned = previous["experience"] != current["experience"]
    return ("Same revision and state", "State changed", "Revision changed", "Both changed")[2*code + learned]


def _trend(values):
    points = [(i, v) for i, v in enumerate(values) if _number(v)]
    if len(points) < 2:
        return ""
    low = min(v for _, v in points)
    high = max(v for _, v in points)
    # One point per numeric observation, equally spaced by visit. A gap breaks the line.
    parts = ['<svg viewBox="0 0 102 32" aria-hidden="true">']
    last = None
    for i, value in points:
        x = round(4 + i*94 / (len(values)-1), 2)
        y = round(28 - 24 * (value-low) / (high-low), 2) if high > low else 16
        if last is not None and i == last[0]+1:
            parts.append(f'<line x1="{last[1]}" y1="{last[2]}" x2="{x}" y2="{y}"/>')
        parts.append(f'<circle cx="{x}" cy="{y}" r="2.6"/>')
        last = (i, x, y)
    return "".join(parts) + "</svg>"


def _stamp(row):
    stamp = row["utc"].isoformat().replace("+00:00", "Z")
    hours = row["elapsed_hours"]
    label = "Simulated" if row["simulated"] else "Elapsed"
    return ((f"<b>{label} +{hours:g} h</b><br>" if hours is not None else "")
            + ("Recorded " if row["simulated"] else "") + stamp)


def _series(index, rows):
    latest = rows[-1]
    scope = escape(latest["scope"])
    arm = escape(latest["series"])
    clock = "Simulated time" if latest["simulated"] else "Observation time"
    metrics = {k for row in rows for k in row["metrics"]}
    extras = sorted(metrics - KNOWN)
    sections = dict(GROUPS)
    if extras:
        sections["Additional observations"] = {k: k.replace("_", " ").capitalize() for k in extras}
    parts = [f'<section id="s{index}"><div class="eyebrow">{clock} · {scope}</div>',
             f'<h2>{arm}</h2><div class="stamp">{_stamp(latest)}</div>',
             '<p class="code">Revision <code>' + escape(latest["checkpoint"]) + '</code></p>']
    if any(r["milestone"] for r in rows):
        seen = {r["milestone"] for r in rows}
        parts.append('<ol aria-label="Study visits">')
        for step in MILESTONES:
            badge = "recorded" if step in seen else "unrecorded"
            parts.append(f'<li class="{badge}">{step} · {badge}</li>')
        parts.append("</ol>")
    parts.append('<div class="scroll"><table><caption>Observation history</caption><thead><tr>'
                 '<th>Visit</th><th>Time</th><th>Revision</th><th>State</th><th>Change since prior visit</th>'
                 '</tr></thead><tbody>')
    previous = None
    for i, row in enumerate(rows, 1):
        checkpoint = escape(row["checkpoint"])
        parts.append(f'<tr><th scope="row">{i:02} {escape(row["milestone"] or "")}</th><td>{_stamp(row)}</td>'
                     f'<td><code>{checkpoint}</code></td><td>{escape(row["experience"] or "Unknown")}</td>'
                     f'<td>{_change(previous, row)}</td></tr>')
        previous = row
    parts.append("</tbody></table></div>")
    parts.append('<div class="scroll"><table><caption>Independent measurements</caption><thead><tr>'
                 '<th>Measure</th><th>Latest</th>')
    if len(rows) > 1:
        parts.append("<th>Trend</th>" + "".join(f'<th>Visit {n:02}</th>' for n in range(1, len(rows)+1)))
    parts.append("</tr></thead><tbody>")
    for group, names in sections.items():
        present = [k for k in names if k in metrics]
        if not present:
            continue
        cols = len(rows)+3 if len(rows) > 1 else 2
        parts.append(f'<tr class="group"><th colspan="{cols}">{group}</th></tr>')
        for key in present:
            values = [r["metrics"].get(key) for r in rows]
            parts.append(f'<tr><th scope="row">{names[key]}</th><td class="latest">{_value(key, values[-1])}</td>')
            if len(rows) > 1:
                parts.append("<td>" + _trend(values) + "</td>")
                parts.extend("<td>" + _value(key, value) + "</td>" for value in values)
            parts.append("</tr>")
    parts.append("</tbody></table></div>")
    missing = [label for group in GROUPS.values() for k, label in group.items() if k not in metrics]
    if missing:
        parts.append(f'<details><summary>Unreported measures ({len(missing)})</summary><p>'
                     + " · ".join(missing) + "</p></details>")
    return "".join(parts) + '<a class="top" href="#top">Back to series ↑</a></section>'


def _overview(arms):
    """Put matched revision, clock and scope on the same page without pooling trials."""
    keys = ("trials", "strict_accuracy", "failures", "latency_median_s", "latency_p95_s", "peak_memory_mib")
    blocks = []
    for (simulated, scope, revision), rows in arms.items():
        if len(rows) < 2:
            continue
        observed = [k for k in keys if any(k in row["metrics"] for _, row in rows)]
        if not observed:
            continue
        display = {k: v for group in GROUPS.values() for k, v in group.items()}
        label = "Simulated time" if simulated else "Observation time"
        blocks.append(f'<article><div class="eyebrow">{label} · {escape(scope)}</div>'
                      f'<div class="code">Revision <code>{escape(revision)}</code></div>'
                      '<div class="scroll"><table><caption>Latest observation per arm</caption>'
                      '<thead><tr><th>Series</th>' + "".join(f"<th>{display[k]}</th>" for k in observed)
                      + "</tr></thead><tbody>")
        for i, row in rows:
            blocks.append(f'<tr><th scope="row"><a href="#s{i}">{escape(row["series"])}</a></th>'
                          + "".join(f'<td>{_value(k, row["metrics"].get(k))}</td>' for k in observed)
                          + "</tr>")
        blocks.append("</tbody></table></div></article>")
    return "".join(blocks)


def render(records):
    if not 1 <= len(records) <= 128:
        raise ValueError("Use between 1 and 128 observations")
    series = defaultdict(list)
    for item in records:
        row = _validate(item)
        series[(row["simulated"], row["scope"], row["series"])].append(row)
    nav, blocks = [], []
    arms = defaultdict(list)
    for i, ((simulated, scope, arm), rows) in enumerate(sorted(series.items()), 1):
        rows.sort(key=lambda r: (r["elapsed_hours"], r["utc"]) if simulated else r["utc"])
        times = {(r["elapsed_hours"] if simulated else None, r["utc"]) for r in rows}
        if len(times) != len(rows):
            raise ValueError("Duplicate visit. Give distinct trial arms their own series.")
        label = ("Simulated · " if simulated else "") + scope + " / " + arm
        nav.append(f'<a href="#s{i}">{escape(label)} <b>{len(rows)}</b></a>')
        arms[simulated, scope, rows[-1]["checkpoint"]].append((i, rows[-1]))
        blocks.append(_series(i, rows))
    return (HEAD + f'<p>{len(records)} observations · {len(series)} series</p>'
            + '<nav aria-label="Series">' + "".join(nav) + "</nav></header>"
            + _overview(arms) + "".join(blocks) + "</main></body></html>\n")


HEAD = '''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>MIA · Cognitive performance</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#eef2f4;color:#172d40;font:16px/1.55 system-ui,sans-serif}
main{max-width:1080px;margin:auto;padding:clamp(10px,3vw,36px)}header,section,article{padding:clamp(16px,3.2vw,40px);border-radius:18px}
header{background:#142d43;color:#f2fafc;border-top:5px solid #54d8bb}header .eyebrow{color:#72e2c7}
h1,h2{font-weight:650;letter-spacing:-.035em;line-height:1.18;margin:.3em 0}
h1{font-size:clamp(1.8rem,4vw,3.3rem)}h2{font-size:1.9rem}
.eyebrow,caption,.group{font-size:.8rem;letter-spacing:.1em;text-transform:uppercase;font-weight:700;color:#04665a}
p{max-width:78ch}nav,ol{display:flex;gap:.55rem;flex-wrap:wrap}
nav a,li{padding:.42rem .78rem;border-radius:7px;font-size:.88rem}
nav a{background:#284761;color:white;text-decoration:none}nav b{color:#72e2c7;padding-left:.35em}nav a:hover{background:#355d79}
ol{padding:0;list-style:none}.unrecorded{color:#546877;background:#eef2f4}.recorded{color:#095447;background:#c9f3e4}
article,section{background:white;border:1px solid #d6e0e7;margin-top:1.2rem;overflow-wrap:anywhere;scroll-margin:1rem}
.stamp,.code,details{color:#526578;font-size:.91rem}code{font: .84rem/1.5 monospace}
.scroll{overflow:auto;margin:1.2rem 0}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;font-size:.94rem}
caption{text-align:left;padding:.6rem 0}td,th{min-width:7rem;max-width:20rem;padding:.62rem .78rem;border-bottom:1px solid #dde5ea;text-align:left}
th:first-child{min-width:10rem}thead{background:#eef3f6}th{font-weight:560}
.group{background:#e3f4f1}.latest{color:#04665a;font-weight:680}.unknown{color:#758798}
svg{width:100px;height:32px;vertical-align:middle}circle{fill:#096458}line{stroke:#179681;stroke-width:1.7}
details{padding:.65rem 0}summary{cursor:pointer}article a,.top{color:#04665a;font-size:.92rem}
@media(max-width:550px){td,th{padding:.48rem;font-size:.85rem}th:first-child{min-width:8rem}}
@media print{section{break-before:page}.scroll{overflow:visible}nav,.top{display:none}}
</style></head><body><main><header id="top"><div class="eyebrow">MIA · Offline engineering review</div>
<h1>Cognitive performance</h1>
<p>Each series follows one declared scope and trial arm. A dash marks a missing observation.
Trend lines use visit order and a separate range per measure. Changes can have several causes.</p>
<p>Simulated time is shown separately. Observations alone cannot establish subjective experience.</p>'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("inputs", nargs="+", type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.output.suffix.lower() != ".html":
            raise ValueError("Use an .html output file")
        page = render([read(path) for path in args.inputs])
        with args.output.open("x", encoding="utf8") as target:
            target.write(page)
    except (ValueError, OSError, OverflowError, RecursionError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
