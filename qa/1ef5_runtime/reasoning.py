"""One held-out bilingual causal bank. Preserve actual candidate replies."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evaluate_model import model_inventory_entry
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel
from mia_runtime import _local_json
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
from tools.install_managed_ollama import CANDIDATE_VERSION

CASES = (
    ("en", "fixed_load", "Why would a larger output piston on an ideal hydraulic platform affect the pump effort and stroke? The platform raises the same crate by the same height, and the pump piston diameter stays fixed."),
    ("es", "fixed_input", "¿Cómo cambian la presión del fluido y la fuerza en el émbolo de salida de una prensa hidráulica ideal si duplicamos el área de salida y dejamos fijos el empuje aplicado y el área de entrada?"),
    ("en", "rigid_gas", "Why does the pressure in a rigid, airtight vessel filled with dry air change when it is warmed? Can the gauge inside tell us whether the surrounding pressure changed?"),
    ("es", "flexible_gas", "¿Qué ocurre si el gas de un recipiente flexible sellado se enfría al mismo tiempo que disminuye la presión exterior? ¿Se puede concluir que la pared se hunde?"),
)
FOLLOW_UP = (
    ("en", "gauge_reference", "How does a gauge connected to a rigid sealed air tank respond if room pressure rises while the tank's temperature stays fixed? Explain the tank pressure and the gauge reading."),
    ("es", "stroke_ratio", "¿Cómo cambian el esfuerzo de entrada y la carrera de entrada al reducir el área del émbolo de salida de una plataforma hidráulica ideal? La carga, la altura de elevación y el área del émbolo de entrada se mantienen fijas."),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--follow-up", action="store_true")
    args = parser.parse_args()
    if args.port == 11434 or args.output.exists():
        parser.error("Use an isolated port and a fresh output path.")
    version = _local_json("version", args.port).get("version")
    digest = model_inventory_entry(PINNED_TAG, port=args.port)["digest"].removeprefix("sha256:")
    if version != CANDIDATE_VERSION or digest != PINNED_DIGEST:
        raise ValueError("Expected the candidate runtime and approved model.")
    model = LocalModel(PINNED_TAG, api_port=args.port, cpu_threads=2, gpu_layers=0,
                       scoped_prompt=True, reusable_prefix=True, reasoning_guard=True, stream=True)
    report = {"runtime": version, "model_digest": digest, "rows": []}
    with TemporaryDirectory() as tmp:
        session = DesktopSession(Path(tmp) / "fixture.sqlite3", model=model, speech=object())
        try:
            for language, name, prompt in (FOLLOW_UP if args.follow_up else CASES):
                session.configure(language, False, None)
                session.mind.clear_context()
                fragments = []
                model.on_text = fragments.append
                answer = session.respond(prompt, lambda _: None)["text"]
                row = dict(name=name, language=language, prompt=prompt, answer=answer,
                           partial=fragments[-1] if fragments else None,
                           outcome=session.mind.turn_outcome, metrics=dict(model.last_metrics))
                report["rows"].append(row)
                args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(name, row["outcome"], answer, flush=True)
        finally:
            session.close()


if __name__ == "__main__":
    main()
