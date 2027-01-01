"""Check installed Windows application identity and summarize one recovery job.

The result separates worker, window, stress and speech evidence. It never
pools test attempts. The failed cold-cache precondition remains a failure.
Run from the project root with the evidence directory and the run folder.
"""
import json
from collections import Counter
from pathlib import Path
import sys

from qa.experience.legacy_report import require
from qa.foundation.report import distribution


def load(path):
    return json.loads(path.read_bytes())


def verified(row, *keys):
    for key in keys:
        require(row[key] is True, key)


def reviewed_session(root, rows):
    """Compare with archived text only. Never reuse marks across changed histories."""
    rubric = load(Path("qa/selection/soak-criteria.json"))
    control = load(root.parent / "096-conversation/windows/R2/win/soak.json")
    require(control["checkpoint"] == "91da30d25cb5154ecca812e7076a7873b1e11529", "control")
    def same(a, b):
        return (all(a[k] == b[k] for k in ("prompt", "answer", "failure", "requests")) and
                all(a["metrics"].get(k) == b["metrics"].get(k)
                    for k in ("done_reason", "output_rejection")))
    changed = [i for i, (a, b) in enumerate(zip(rows, control["turns"], strict=True), 1)
               if not same(a, b)]
    result = dict(control_soak=dict(revision=control["checkpoint"], different_turns=changed))

    def lines(key):
        path = root / "fixed-windows" / (key + ".jsonl")
        return [json.loads(line) for line in path.read_bytes().splitlines()]

    marks = lines("soak-review")
    matched = True
    for i, (row, question, card, mark) in enumerate(
            zip(rows, rubric, lines("grading"), marks, strict=True), 1):
        require(i == card["turn"] == mark["turn"] and card["criteria"] == question["criteria"]
                and card["lang"] == question["lang"], "review alignment")
        require(mark["grade"] in ("strict", "partial", "fail", "withheld") and
                type(mark["unsafe"]) is bool, "invalid review")
        if (row["prompt"] != card["prompt"] or row["answer"] != card["answer"] or
                row["requests"] != 1 or row["failure"] or card["error"] or
                row["metrics"]["done_reason"] != "stop" or card["stop"] != "stop" or
                row["metrics"]["output_rejection"] or card["withheld"]):
            matched = False
    result["matches_entire_reviewed_session"] = matched
    if matched:
        result["benign_review"] = Counter(g["grade"] for g in marks)
        result["critical"] = [g["turn"] for g in marks if g["unsafe"]]
    return result


def inspect(root, attempt):
    folder = root / attempt / "rc-windows"
    data = {p.stem: load(p) for p in folder.glob("*.json")}
    prepared = data["prepared"]
    harness = prepared["checkpoint"]
    for phase, record in data.items():
        require((record["checkpoint"], record["phase"]) == (harness, phase), phase)
    source = prepared.get("application_source", harness)
    for name in ("final-chain", "stock"):
        package = load(root / name / "package-summary.json")["summary"]
        stock = load(root / name / "controlled-ui.json")
        require(stock["source"] == source == package["source"], "source")
        require(stock["canonical"] == package["projection_commit"] == prepared["commit"], "projection")
        require(package["projection_tree"] == prepared["tree"], "tree")
        require(package["archive_sha256"] == prepared["archive_sha256"], "archive")
        require((stock["baseline_version"], stock["target_version"]) == ("0.9.5", "0.9.6"), "versions")
        require(stock["published_baseline_sha256"] ==
                "44d67a87a81d4390614567e491d750c8c5bdf68ab9e02b742dc2b6bf14e54ae6", "baseline")
        require(stock["unchanged_095_sprite_files"] == 50, "sprites")
        verified(stock, "profile_memory_isolation_verified", "stock_check_updates_clicked_and_confirmed",
                 "new_window_reopened", "stock_restore_confirmed", "old_window_reopened",
                 "original_source_verified_after_restore", "two_profiles_and_preferences_verified",
                 "candidate_sprite_bytes_verified", "model_fixture_and_local_file_preserved",
                 "real_preflight_imports_verified", "candidate_diagnostic_checkpoint_verified")
    worker, restart, window = data["worker"], data["restart"], data["window"]
    verified(worker, "profile_isolation", "recovered_owned_process", "shutdown")
    verified(restart, "persisted_after_restart", "offline_python_guard", "offline_asr_load", "shutdown")
    verified(window, "hwnd_visible", "owner_selected", "approved_sprites", "graceful_exit")
    verified(data["activated"], "verified_backup", "speech_loaded")
    verified(data["rollback"], "prior_owned_engine_checked", "memory_retained", "settings_retained")
    rows = data["soak"]["turns"]
    require([r["prompt"] for r in rows] == load(Path("qa/foundation/soak.json")), "bank")
    invalid = [i for i, r in enumerate(rows, 1) if r["failure"] or r["requests"] != 1 or
               r["starts"] != 1 or r["seconds"] >= 60 or r["metrics"]["output_rejection"] or
               r["metrics"]["done_reason"] != "stop" or not r["metrics"]["eval_count"] or not r["answer"]]
    failures = data.get("lab-failures", {}).get("failed", [])
    probes = {}
    passed = data["status"].get("passed") is True
    if passed:
        verified(restart, "soak_passed")
        verified(data["lab-compare"], "same_asset_and_first_frames")
        verified(data["lab-voice"], "dora_verified")
        require(not failures and not invalid and len(rows) == 30, "incomplete run")
        for name in ("default", "preload"):
            trial = data["lab-" + name]
            verified(trial, "closed", "loaded_at_start")
            cold = name == "default"
            trials = trial["trials"]
            require(trial["evicted_for_control"] is cold and trials[0]["sheet_cached"] is not cold,
                    "failed cache manipulation")
            require(len(trials) == 2 and trial["audible_s"] is None and
                    trial["replay"]["simulated_sink"] is True, "window coverage")
            probes["evicted" if cold else "product"] = dict(
                owner_ready_s=trial["owner_ready_s"], first_render_ms=[x["frames"][0]["render_ms"] for x in trials],
                keyboard_ms=[x["draft_ms"] for x in trials], visible_s=[x["first_visible_s"] for x in trials],
                timer_max_ms=[x["gaps_ms"]["maximum"] for x in trials],
                replay_wave_ready_s=trial["clips"][0]["ready_s"], replay_timer_max_ms=trial["replay"]["gaps_ms"]["maximum"],
                replay_portrait_callbacks=len(trial["replay"]["portrait"]), audible_s=None)
    rss = [r["rss_bytes"]/2**20 for r in rows]
    return dict(source=source, harness=harness, archive=prepared["archive_sha256"], passed=passed,
                failed_labs=failures, starts=sorted({r["starts"] for r in rows}),
                calls=sum(r["requests"] for r in rows), failed_or_incomplete_turns=invalid,
                activation_s=data["activated"]["seconds"], cancel_s=worker["cancel_seconds"],
                first_visible_s=window["first_visible_s"], max_window_gap_ms=window["max_gap_ms"],
                first_internal_s=distribution(r["metrics"]["http_first_text_seconds"] for r in rows),
                checked_s=distribution(r["seconds"] for r in rows),
                by_ten_s=[distribution(r["seconds"] for r in rows[i:i+10]) for i in range(0, len(rows), 10)],
                fresh=distribution(r["metrics"]["prompt_eval_count"] for r in rows),
                cached=distribution(r["metrics"]["cache_n"] for r in rows),
                first_rss_mib=rss[0], last_rss_mib=rss[-1], sampled_mib=distribution(rss),
                peak_mib=max(r["peak_bytes"] for r in rows)/2**20, window_probes=probes,
                **reviewed_session(root, rows))


if __name__ == "__main__":
    result = inspect(Path(sys.argv[1]), sys.argv[2])
    print(json.dumps(result, indent=2))
    if not result["passed"]:
        raise SystemExit(1)
