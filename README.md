# Project MIA — Metacognitive Intelligent Architecture

**v0.3 — Cognitive Learning and Reasoning**

MIA is an experimental persistent digital companion. The project director defines the vision and tests on physical devices; ChatGPT and Codex develop, document and verify changes. Mind first, body later. Functional self-modeling does not establish subjective consciousness.

## Run on Windows or Android (Python 3.10+)

If already cloned, open the Mia folder and run `git pull`. For a fresh checkout:

```sh
git clone --branch mia/cognitive-core-v1 https://github.com/BitsTested/Mia.git
cd Mia
python mia_cognition.py
```

The mind runs in offline mode without an AI model. It supports basic English/Spanish interaction, arithmetic, prerequisite reasoning, planning templates, teachable knowledge and persistent reflection. The previous Python runtime remains as a compatibility module; use mia_cognition.py for current development.

For open-ended conversation, install Ollama separately with a local model, start Ollama and replace YOUR_INSTALLED_MODEL with its installed model name:

```sh
ollama list
python mia_cognition.py --model YOUR_INSTALLED_MODEL
```

The adapter uses loopback at 127.0.0.1:11434, with no external executable tools. The local model's quality, availability, and privacy configuration are separate from MIA. A real model has not yet been tested on target hardware.

## Cognitive functional test

```sh
python mia_cognition.py --self-test
node tests/core.test.js
```

The self-test uses isolated temporary databases and exercises bilingual dialogue, arithmetic, prerequisite reasoning, memory persistence, corrections, language selection, model context with a fake model, automatic study and opt-out, and previous v0.2 regressions. It prints actual test dialogue to the console. GitHub Actions runs both suites on changes; inspect the Actions tab for exact results. Passing tests demonstrate only tested functions, not general intelligence or sentience.

## Talk to MIA

| Input | Function |
| --- | --- |
| Hello / Hola | Bilingual greeting |
| Who are you? / ¿Quién eres? | Identity and limits |
| What do you want to learn? / ¿Qué quieres aprender? | Learning objective |
| What is 18 + 6 * 4? / ¿Cuánto es (12 + 8) / 4? | Bounded arithmetic |
| /order publish <- edit; draft; edit <- draft | Solve explicit prerequisites |
| /ordenar publicar <- editar; escribir; editar <- escribir | Solve prerequisites in Spanish |
| Help me plan a study session | Planning scaffold |
| /learn topic = fact | Explicitly teach a fact |
| Aprende que ejemplo = un cubo rojo | Teach a fact in Spanish |
| /ask topic | Recall a taught fact with source qualification |
| /correct topic = fact | Replace conflicting information explicitly |
| /knowledge | List knowledge |
| /forgetknowledge topic | Delete a lesson |
| /remember TEXT /memory /recall TEXT /forget ID | Explicit personal memory |
| /goal TEXT /goals /done ID /dropgoal ID | Goal management |
| /feedback TEXT /feedbacks /forgetfeedback ID | Feedback and preferences |
| /study | Practice one built-in task |
| /autostudy on or /autostudy off | Automatic practice preference |
| /en or /es | Set language |
| /state /reflect | Inspect cognitive state and decision outcomes |
| /help /quit | Commands and exit |

## Learning and personality

MIA is designed to be curious, patient, analytical and honest about uncertainty. Explicit teaching is stored in SQLite as operator testimony, not independently verified fact. Conflicts require /correct. Relevant lessons and feedback can be supplied to the optional model. Automatic learning is bounded: every third occurrence of a generic knowledge-gap category triggers one built-in practice exercise, unless disabled. It chooses the least-practiced exercise, tracks attempts and results, and retains only aggregate gap counters, not private unanswered questions. Repeated practice is not evidence of model training or a demonstrated improvement in capability. MIA cannot independently browse, execute arbitrary actions or rewrite her source.

## Privacy and architecture

Default database: ~/.mia/mind.sqlite3. It is not encrypted and is intentionally outside the public repository. The existing v0.2 database schema is preserved with additive tables for knowledge, skills, language and gap categories. Ordinary chat text is not saved by the runtime; explicit memories, goals, feedback and lessons are. The model service may have its own logging policy. Decision metadata is bounded to the latest 1,000 entries. Do not commit databases, private exports, or credentials. Deletion is logical, not guaranteed forensic erasure.

## Director-approved long-term objective: MIA's own language model

MIA is intended to become a purpose-built bilingual language model integrated with her persistent cognitive architecture, not merely a scripted chatbot or a permanent wrapper around an unrelated model. The existing memory, identity, goals, reasoning tools and reflection system remain separate durable components.

Development sequence:
1. Establish a reproducible baseline using a small, licensed open-weight model; measure real English and Spanish dialogue, reasoning, factual reliability and device resource use.
2. Build a curated, versioned training/evaluation dataset from licensed or explicitly approved examples. Keep evaluation examples separate from training, exclude private conversations by default, and record provenance.
3. Fine-tune an eligible base model (e.g. parameter-efficient adaptation) to create a MIA-specific checkpoint. Evaluate against the unchanged baseline, including regressions and memory-grounding accuracy. Save model metadata and checksums; use suitable model storage for large weights rather than committing them to ordinary Git.
4. As an independent research track, build a small tokenizer and transformer trained from scratch to understand and validate the full training pipeline. A toy model is not equivalent to a capable general-purpose LLM; scaling requires appropriate compute, data, budget and evaluation.
5. Quantize and benchmark the resulting model for Windows; expose the same private mind to Android and Meta Quest through a secure interface before attempting native inference on each platform.

Learning must be measurable and reversible: propose candidate training updates, review data, evaluate on held-out tests, and retain a prior checkpoint for rollback. No unrestricted self-modification, automatic ingestion of private information, or unreviewed deployment. Database learning is distinct from weight updates. No model training or checkpoint has yet been completed.

## Handoff and next priorities

- Canonical Python entry point: mia_cognition.py. Core database/model adapter: mia_mind.py.
- Test files: tests/test_mind.py, tests/test_cognition.py and tests/core.test.js.
- Development branch: mia/cognitive-core-v1; pull request #1 remains draft.
- Director is not a programmer: provide exact beginner-friendly installation steps, report tests versus unverified features, and preserve GitHub as the source of truth.
- Next: verify live Ollama conversation in both languages, add grounded knowledge provenance and more varied reasoning benchmarks, then design a secure shared brain interface for Windows, Android and Meta Quest 3.
- Keep avatar development deferred. The legacy browser demo remains separate and does not yet share the Python database.


---

## Legacy v0.1 browser prototype

# Project Mia — v0.1 Cognitive Core

Mia is an experimental English/Spanish digital companion. This release builds a functional self-model rather than claiming sentience or subjective consciousness.

## Run locally

Clone this branch and serve the repository from a local HTTP server:

```sh
git clone --branch mia/cognitive-core-v1 https://github.com/BitsTested/Mia.git
cd Mia
python -m http.server 8000 --bind 127.0.0.1
```

Open http://127.0.0.1:8000/ in a modern browser. No API key or package installation is required. Browser speech uses a matching local-service voice if available; voice is opt-in. Local storage availability varies by browser. To run tests with Node.js:

```sh
node tests/core.test.js
```

## Architecture

- `mia-core.js`: deterministic cognitive loop, explicit identity, bounded memory, bilingual intents, goals, simulated energy/affinity, and observable decision summaries.
- `index.html`: responsive conversation interface, introspection panel, reference-image animation, optional local speech, state export and confirmed reset.
- `tests/core.test.js`: regression checks for supported behaviors.
- `assets/reference/mia.jpg`: original visual reference, preserved.

## Try it

| Input | Behavior |
| --- | --- |
| Who are you? | Identity and capability limits |
| /state | Simulated internal state |
| /name Alex | Set a local name |
| /remember I like purple | Store explicit memory |
| /memory | Recall indexed memories |
| /forget 1 | Delete one memory |
| /goal Learn Spanish | Set a goal |
| /rest | Restore simulated energy |
| /es or /en | Change conversation language |
| /help | List commands |

## Privacy and limits

No network calls are made by the application code. The UI and core have no external dependencies. Memories, name and goals are stored in the browser (not encrypted), and can be exported or reset. Use a trusted device. Chat messages are not persisted unless explicitly saved; the latest decision is stored as part of the state snapshot but cleared on restart. No access to sensors, accounts, other files or external tools is granted. The current program is rule-based, not an LLM, and no open-ended reasoning or autonomous execution is implemented. Motion is a 2D transform of the reference image, not a rigged body.

## Development roadmap

1. Replace fixed intents with an optional local or server-side language model behind a validated adapter; keep memory writes and actions explicit and auditable.
2. Expand self-model evaluation with grounded capability checks, goal progress, error recovery, and memory retrieval.
3. Create an adult athletic character mesh from the existing reference: sculpt, retopology, UVs, skeletal rig, skin weights, expression blendshapes and procedural motion. Blender and glTF are candidates for later real-time integration.
4. Integrate English/Spanish speech, then test game-engine and VR embodiment, including Quest 3, subject to hardware testing.

The roadmap describes future work, not implemented features. Functional self-modeling and subjective consciousness are distinct concepts; this release makes no claim of consciousness.
