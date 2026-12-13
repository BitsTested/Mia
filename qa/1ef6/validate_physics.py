"""Fresh bilingual comparisons plus two targeted calls to the unchanged Qwen model."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from evaluate_model import model_inventory_entry
from mia_desktop_session import DesktopSession
from mia_mind import LocalModel
from mia_runtime import _local_json
from mia_runtime_probe import PINNED_DIGEST, PINNED_TAG
from tools.install_managed_ollama import CANDIDATE_VERSION

CASES = (
    ("en", "constant_load", "How does widening the output piston of an ideal hydraulic jack change the required effort and travel? The load, lift height and input piston area are fixed."),
    ("es", "constant_load", "¿Cómo cambian el esfuerzo y el recorrido de entrada si agrandamos el émbolo de salida de un elevador hidráulico ideal? La carga, la altura y el área de entrada permanecen constantes."),
    ("en", "constant_input", "What happens to pressure and output force in an ideal hydraulic press if the output area halves? Keep the applied input force and input piston area fixed."),
    ("es", "constant_input", "¿Cómo cambian la presión y la fuerza de salida si triplicamos el área del pistón de salida de una prensa hidráulica ideal? El empuje aplicado y el área de entrada se mantienen fijos."),
    ("en", "gauge", "What happens to tank pressure and the gauge reading of a rigid sealed air tank when room pressure drops and the gas temperature stays constant?"),
    ("es", "gauge", "¿Qué ocurre con la presión en un tanque rígido sellado con aire y la lectura del manómetro si baja la presión exterior mientras la temperatura del gas sigue constante?"),
    ("en", "flexible", "Can the wall of a sealed flexible air vessel be expected to cave in when the gas cools and outside pressure falls?"),
    ("es", "flexible", "¿Se puede concluir que la pared de un recipiente flexible sellado con aire se hunde si se enfría el gas y también disminuye la presión exterior?"),
    ("en", "rigid_internal", "Why does the pressure inside a rigid sealed air vessel change when the gas cools, and does this establish a change in outside pressure?"),
    ("es", "rigid_internal", "¿Cómo cambia la presión en una botella rígida sellada con gas al calentarla y qué sabemos de la presión exterior?"),
    ("en", "flotation", "Why does a raft sit deeper after cargo is loaded onto it? Give the explanation in one paragraph."),
    ("es", "flotation", "¿Cómo cambia el calado de una barcaza que flota si retiramos parte de su carga?"),
    ("en", "neural_general", "What's a polite way to decline a dinner invitation if I already have plans? Give one example."),
    ("es", "neural_physics", "/chat ¿Cómo cambia la presión en un sistema hidráulico ideal al mantener fija el área del pistón de entrada y aumentar el empuje aplicado? Explica la relación en un párrafo."),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.port == 11434 or args.output.exists():
        parser.error("Use an isolated port and a fresh output file.")
    digest = model_inventory_entry(PINNED_TAG, port=args.port)["digest"].removeprefix("sha256:")
    version = _local_json("version", args.port)["version"]
    if (digest, version) != (PINNED_DIGEST, CANDIDATE_VERSION):
        raise ValueError("Unexpected model or runtime.")
    model = LocalModel(PINNED_TAG, api_port=args.port, cpu_threads=2, gpu_layers=0,
                       scoped_prompt=True, reusable_prefix=True, reasoning_guard=True, stream=True)
    report = {"runtime": version, "model_digest": digest, "rows": []}
    with tempfile.TemporaryDirectory() as tmp:
        session = DesktopSession(Path(tmp) / "fixture.sqlite3", model=model, speech=object())
        try:
            for language, name, prompt in CASES:
                session.configure(language, False, None)
                session.mind.clear_context()
                started = model.answer_calls
                result = session.respond(prompt, lambda _: None)
                calls = model.answer_calls - started
                row = {"name": name, "language": result["language"], "prompt": prompt, "answer": result["text"],
                       "outcome": session.mind.turn_outcome, "model_calls": calls,
                       "reply_ms": session.voice_timings["reply_generation_ms"],
                       "model_metrics": dict(model.last_metrics) if calls else {}}
                report["rows"].append(row)
                args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                print(name, row["outcome"], calls, row["answer"], flush=True)
                assert result["language"] == language
                assert calls == int(name.startswith("neural")), row
        finally:
            session.close()


if __name__ == "__main__":
    main()
