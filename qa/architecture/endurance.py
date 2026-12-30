"""Rehearse the offline desktop backend in disposable, fresh Python processes.

Run on Linux with Python 3.12, e.g. python qa/architecture/endurance.py 3a19c4f report.json
The only inference endpoint is an in-process loopback NDJSON fixture. No model,
speaker, microphone, production profile or live GPU is used.
"""
import argparse
from collections import Counter
from contextlib import closing
import gc
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import io
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tarfile
import tempfile
from threading import Event, Thread
from time import perf_counter
import tracemalloc

NAMES = ("Tarin L. Fenn", "Vera M. Dusk")
RATES = ("1.5×", "2×")
REJECTED = "DiscardedFragment"
UNCONFIRMED = "UnconfirmedToken"
FAULTS = {"cancel": "cancelled", "eof": "invalid_response", "length": "output_rejected",
          "malformed": "invalid_response", "missing": "missing_model", "oom": "memory_exhausted"}


class AudioFixture:
    model = None

    def load(self, download=False):
        assert not download
        self.model = object()

    def record(self, *args, **kwargs):
        return self.sample

    def transcribe(self, sample, language):
        return sample


class Wire(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        s = self.server
        s.calls += 1
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        payload = json.loads(raw)
        text = json.dumps(payload["messages"], ensure_ascii=False)
        s.exposure |= any(token in text for token in (UNCONFIRMED, REJECTED, s.forbidden))
        s.options = payload["options"]
        assert self.path == "/api/chat" and payload["stream"]
        mode = s.mode
        self.send_response(404 if mode == "missing" else 200)
        self.end_headers()

        def emit(**frame):
            self.wfile.write(json.dumps(frame).encode() + b"\n")

        if mode in ("missing", "oom"):
            return emit(error="model not found" if mode == "missing" else "out of memory")
        emit(message={"content": "Fixture " if mode == "ok" else REJECTED}, done=False)
        if mode == "cancel":
            s.cancel.set()
            # Keep the writer open so the transport cannot race cancellation with EOF.
            s.release.wait(3)
        elif mode == "malformed":
            self.wfile.write(b"unexpected-line\n")
        elif mode != "eof":
            emit(message={"content": f"response {s.calls}."}, done=True,
                 done_reason="length" if mode == "length" else "stop", prompt_eval_count=20)


def sample(turn, ui):
    gc.collect()
    current, peak = tracemalloc.get_traced_memory()
    status = Path("/proc/self/status").read_text().splitlines()
    rss = next(int(s.split()[1])*1024 for s in status if s.startswith("VmRSS:"))
    return dict(after=turn, rss_bytes=rss, traced_bytes=current, traced_peak_bytes=peak,
                file_descriptors=len(os.listdir("/proc/self/fd")), session_turns=len(ui.mind.session_turns))


def exercise(root, index):
    from mia_acceleration import AllyRequestPolicy, GIB, CPU_FALLBACK, Z2_A
    from mia_context import SESSION_LIMIT
    from mia_desktop_session import DesktopSession
    from mia_mind import LocalModel, DEFAULT_MODEL
    from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
    from mia_voice import Transcript

    quiet = lambda *_: None
    host = dict(device=Z2_A, operating_system="Windows", logical_cpus=8)
    inventory = {"models": [dict(name=PINNED_TAG, digest=PINNED_DIGEST)]}
    report = dict(ollama_version="0.15.6", runtime_trial=True, runtime_verified_owned=True,
                  requested_vulkan=True, owned_launch_vulkan_setting="1", external_power=False,
                  battery_percent=65, available_ram_bytes=4047654912, os_visible_ram_bytes=10413916160,
                  available_commit_bytes=11078361088, integrated_radeon_vulkan=True,
                  devices_before_filtering=1, radeon_vulkan_discovered=True, resident_models_count=0,
                  allocation={"placement": "not_loaded"})
    counter = Counter()
    samples, prompts, timings = [], [], []
    database = root / "profiles" / "mind.sqlite3"
    with HTTPServer(("127.0.0.1", 0), Wire) as server:
        # The child has an isolated HOME. Fail if anything tries a different network endpoint.
        def offline(event, args):
            if event == "socket.connect" and args[1] != server.server_address:
                counter["forbidden_connections"] += 1
                raise PermissionError("Unexpected endpoint")
        sys.addaudithook(offline)
        server.calls, server.exposure, server.mode = 0, False, "ok"
        server.release = Event()
        model = LocalModel(DEFAULT_MODEL, stream=True, ordinary_prompt=True, api_port=server.server_port)
        model.cancel_event = server.cancel = Event()
        model.answer_cancelled = server.cancel.is_set
        model.runner_options = CPU_FALLBACK.copy()
        model.request_policy = AllyRequestPolicy(host, lambda: (report, inventory), quiet)
        audio = AudioFixture()
        task = Thread(target=server.serve_forever, args=(.02,), daemon=True)
        task.start()
        try:
            with closing(DesktopSession(database, model, audio, selective_repair=True)) as ui:
                def local(message):
                    before = server.calls
                    started = perf_counter()
                    text = ui.respond(message, quiet)["text"]
                    elapsed = perf_counter() - started
                    assert server.calls == before and ui.voice_timings["neural_answer_calls"] == 0
                    return text, elapsed

                if index == 0:
                    for n in range(2):
                        if n:
                            ui.create_profile("Second fixture")
                        ui.configure(("en", "es")[n], True, None, speech_rate=RATES[n])
                        local("Remember that my full name is " + NAMES[n] + ".")
                other, = [r["id"] for r in ui.profiles() if r["id"] != "owner"]

                def switch(n):
                    ui.switch_profile(("owner", other)[n])
                    assert not ui.mind.session_turns and not ui.pending and not ui.audio_cache
                    assert ui.preferences()["speech_rate"] == RATES[n]
                    assert ui.preferences()["language"] == ("en", "es")[n]
                    server.forbidden = NAMES[1-n]
                    reply, elapsed = local(("What is my full name?", "¿Cuál es mi nombre completo?")[n])
                    assert NAMES[n] in reply and server.forbidden not in reply
                    timings.append(round(elapsed * 1000, 3))
                    counter["profile_checks"] += 1

                def send(message, mode="ok", *, confirm=False):
                    previous = list(ui.mind.session_turns)
                    server.mode = mode
                    before = server.calls
                    try:
                        result = (ui.confirm if confirm else ui.respond)(message, quiet)
                    finally:
                        if mode == "cancel":
                            server.release.set()
                        server.cancel.clear()
                    assert server.calls == before + 1 and not server.exposure
                    assert ui.voice_timings["neural_answer_calls"] == 1
                    assert len(ui.mind.session_turns) <= SESSION_LIMIT and not ui.audio_cache
                    assert server.options["num_gpu"] == 0
                    counter[mode] += 1
                    if mode != "ok":
                        assert result["inference_failure"] == FAULTS[mode] or (
                            mode == "length" and ui.mind.turn_outcome == "output_rejected"), (mode, result)
                        assert previous == ui.mind.session_turns and REJECTED not in result["text"]
                        assert not result["speak"]
                    else:
                        assert result["text"] == f"Fixture response {server.calls}." and result["speak"], result
                        assert ui.mind.session_turns[-1]["user"] == message
                        return model.last_metrics["prompt_content_bytes"], server.options["num_ctx"]

                switch(index % 2)
                ui.mind.clear_context()
                tracemalloc.start()
                for i in range(64):
                    q = ("How could I describe the scenery in sketch {} more clearly?" if i % 2 == 0
                         else "¿Y cómo describirías el paisaje del boceto {} sin mencionar los árboles?")
                    prompts.append(send(q.format(i+1)))
                    if i == 0:
                        report.update(available_ram_bytes=1875775488, resident_models_count=1,
                                      backend="cpu", runner_threads=4, offloaded_layers=0,
                                      allocation=dict(placement="cpu", context_length=prompts[-1][1],
                                                      gpu_bytes=0, model_bytes=3*GIB, digest=PINNED_DIGEST))
                    assert len(ui.mind.session_turns) == min(i+1, SESSION_LIMIT)
                    if i in (0, 7, 15, 23, 31, 39, 47, 55, 63):
                        samples.append(sample(i+1, ui))
                tracemalloc.stop()
                assert max(ctx for _, ctx in prompts) <= 4096
                for i, fault in enumerate(FAULTS):
                    send(f"How do I arrange the props for rehearsal {i}?", fault)
                    send(f"How can I simplify the next rehearsal, number {i+1}?")
                    counter["followup_after_fault"] += 1

                for i in range(12):
                    n = i % 2
                    switch(n)
                    spoken = ("How could I label box ", "¿Cómo puedo etiquetar la caja ")[n]
                    audio.sample = Transcript(spoken + UNCONFIRMED, ("en", "es")[n], .81, (UNCONFIRMED,))
                    before = server.calls
                    review = ui.listen(quiet)
                    assert UNCONFIRMED in review["uncertain"] and before == server.calls
                    if i % 3 == 0:
                        if i % 2:
                            switch(1-n)
                            counter["invalidated"] += 1
                        else:
                            ui.discard()
                            counter["discarded"] += 1
                    else:
                        send(spoken + str(50+i) + "?", confirm=True)
                        counter["confirmed"] += 1
                    try:
                        ui.confirm("stale confirmation", quiet)
                    except ValueError:
                        counter["blocked_stale"] += 1
                    else:
                        raise AssertionError("Reused confirmation")
                for n in (0, 1):
                    switch(n)
                    dump = "\n".join(ui.mind.db.iterdump())
                    assert not any(k in dump for k in (REJECTED, UNCONFIRMED, server.forbidden, "Fixture response "))
                    assert NAMES[n] in dump and ui.mind.db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
                assert not counter["forbidden_connections"]
        finally:
            server.shutdown()
            task.join()

    transitions = []
    # One policy instance across repeated simulated AC, battery, pressure and resume transitions.
    clock = 0
    resident_checks = 0
    policy = AllyRequestPolicy(host, lambda: (report, inventory), quiet, clock=lambda: clock)
    payload = {"messages": [{"role": "user", "content": "Short trial."}], "options": {"num_predict": 256}}
    for cycle in range(4):
        for delta, power, ram, commit, expected in (
            (31, True, 9, 9, 37), (1, False, 8, 8, 16), (1, False, 2, 8, 0),
            (1, True, 9, 9, 0), (31, True, 9, 9, 37), (1, True, 9, 2, 0),
            (31, True, 9, None, 0), (31, None, 9, 9, 0),
        ):
            clock += delta
            report.update(external_power=power, available_ram_bytes=ram*GIB,
                          available_commit_bytes=commit*GIB if commit else None,
                          resident_models_count=0, backend=None, offloaded_layers=None,
                          allocation={"placement": "not_loaded"})
            selected = policy.before_payload(CPU_FALLBACK, payload)
            assert selected["num_gpu"] == expected, (selected, policy.last)
            assert not policy.speech_overlap_allowed(battery=True)
            transitions.append([power, ram, commit, selected["num_gpu"], policy.last["fallback_reason"]])
            # Simulate matching telemetry after the selected runner loads, then
            # invalidate it as on an unload. No Vulkan driver is involved.
            report.update(resident_models_count=1, backend="vulkan" if expected else "cpu",
                          runner_generation=len(transitions), offloaded_layers=expected, total_layers=37,
                          runner_threads=selected["num_thread"], runner_batch=512,
                          allocation=dict(digest=PINNED_DIGEST, model_bytes=3*GIB, gpu_bytes=expected*3*GIB//37,
                                          context_length=selected["num_ctx"],
                                          placement={0:"cpu", 16:"hybrid", 37:"gpu"}[expected]))
            policy.after(True)
            if expected:
                assert policy.before_payload(selected, payload)["num_gpu"] == expected
                assert policy.speech_overlap_allowed(battery=True)
                policy.after(True)
                resident_checks += 1
            policy.invalidate_residency()
            assert not policy.speech_overlap_allowed(battery=True)
    # Characterize the separate simultaneous EOF/cancellation boundary. In an
    # earlier run the caller classified this race as an invalid NDJSON response.
    from mia_mind import read_chat_stream
    from mia_inference_http import AnswerCancelled
    cancelled = Event()

    class EndAndCancel(io.BytesIO):
        def readline(self, limit):
            line = super().readline(limit)
            if not line:
                cancelled.set()
            return line

    try:
        read_chat_stream(EndAndCancel(b'{"message":{"content":"fragment"},"done":false}\n'),
                         4096, quiet, cancelled.is_set)
    except (ValueError, AnswerCancelled) as exc:
        boundary_outcome = type(exc).__name__
    else:
        raise AssertionError("Incomplete stream accepted")
    return dict(process=index+1, cancel_at_eof_exception=boundary_outcome, counters=dict(counter), local_recall_ms=timings, calls=server.calls,
                continuous_turns=len(prompts), history_limit=SESSION_LIMIT, samples=samples,
                prompt_content_bytes=[v for v,_ in prompts], contexts=dict(Counter(c for _,c in prompts)),
                policy_cycles=4, policy_cycle=transitions[:8], checks=len(transitions),
                synthetic_resident_observations=resident_checks,
                storage_bytes=sum(p.stat().st_size for p in database.parent.rglob("*") if p.is_file()))


def main():
    if not __debug__:
        raise RuntimeError("Run with Python assertions enabled")
    if len(sys.argv) == 3 and sys.argv[1] == "--child":
        assert Path.home() == Path.cwd() and (Path.cwd() / "application" / "mia_mind.py").is_file()
        sys.path.insert(0, str(Path.cwd() / "application"))
        print(json.dumps(exercise(Path.cwd(), int(sys.argv[2]))))
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[2]
    git = ["git", "-C", str(repo)]
    revision = subprocess.check_output(git + ["rev-parse", "--verify", "--end-of-options", args.source+"^{commit}"], text=True).strip()
    archive = subprocess.check_output(git + ["archive", revision, "--", "mia_*.py", "mia-*.json", "MIA-VERSION.txt", "tools/*.py"])
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
            bundle.extractall(root/"application", filter="data")
        env = dict(HOME=folder, USERPROFILE=folder, TMPDIR=folder, PATH=os.defpath, LANG="C.UTF-8")
        results = [json.loads(subprocess.check_output(
            [sys.executable, "-I", "-B", str(Path(__file__).resolve()), "--child", str(i)],
            cwd=root, env=env, timeout=120)) for i in range(3)]
    observed = sorted(t for run in results for t in run["local_recall_ms"])
    evidence = dict(source=revision, harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    scope="Linux desktop backend, local HTTP and real SQLite. Synthetic NDJSON, capture, transcript, clock, power, memory and placement. No model, playback or device measurements.",
                    python=sys.version.split()[0], restarts=len(results)-1, runs=results,
                    policy_columns=["external_power", "ram_gib", "commit_gib", "requested_layers", "fallback_reason"],
                    recall_median_ms=statistics.median(observed), recall_p95_ms=observed[(len(observed)*95-1)//100],
                    recall_max_ms=max(observed))
    args.output.write_text(json.dumps(evidence, indent=2, ensure_ascii=False)+"\n", encoding="utf-8")


if __name__ == "__main__":
    main()
