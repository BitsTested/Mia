# Project MIA — Metacognitive Intelligent Architecture

**v0.2 — Mind First**

Mia is an experimental persistent digital companion. The current priority is cognitive architecture, not animation or embodiment. Functional self-modeling is not evidence of subjective consciousness.

## Run the mind (Python 3.10+)

```sh
git clone --branch mia/cognitive-core-v1 https://github.com/BitsTested/Mia.git
cd Mia
python mia_mind.py
```

The standard-library-only runtime works without a model for memory, goals, feedback and introspection. For open-ended conversation, install Ollama separately and download a compatible **local** model. With Ollama running on your machine, use the exact name of your installed model:

```sh
ollama list
python mia_mind.py --model YOUR_INSTALLED_MODEL
```

Replace YOUR_INSTALLED_MODEL with the actual local model name. The adapter connects only to loopback at 127.0.0.1:11434. Use an offline/local Ollama model and configuration if privacy is required; the app cannot verify whether the server itself forwards inference elsewhere. Model availability and quality depend on your hardware.

## Cognitive commands

| Command | Function |
| --- | --- |
| /state | Inspect actual capabilities, counters and latest decision |
| /reflect | Inspect ten recent decision outcomes |
| /remember TEXT | Explicitly save a memory |
| /memory | List saved memories with stable IDs |
| /recall TEXT | Retrieve matching memories |
| /forget ID | Delete one memory |
| /goal TEXT | Create an active goal |
| /goals | List goals |
| /done ID | Mark a goal completed |
| /dropgoal ID | Delete a goal |
| /feedback TEXT | Save a behavioral preference or correction |
| /feedbacks | List feedback |
| /forgetfeedback ID | Remove feedback |
| /help | Display commands |
| /quit | Exit without losing state |

### Example session

```text
You> /remember I prefer short explanations
You> /goal Practice Spanish
You> /feedback Ask before assuming facts
You> /state
You> /reflect
You> /quit
```

Restart the runtime and use /memory and /goals to inspect persistence.

## Mind architecture

- SQLite: durable explicit memories, goals, feedback, and decision summaries.
- Retrieval: ranked keyword overlap over up to 1,000 memories, maximum five matches.
- Context assembly: identity, relevant memories, active goals and recent feedback.
- Optional local model: generates natural-language replies, with no executable tools.
- Reflection: records actual routing and outcome, including unavailable model failures and unverified generated answers.
- Feedback: preferences influence later model context; this is not weight training or independent learning.
- Control boundary: generated text cannot execute commands or write to the database. Only explicit operator commands can change saved personal content.

## Private runtime data

The default database is ~/.mia/mind.sqlite3, outside the repository. It is not encrypted. Do not commit your database, secrets, or private export files. Ordinary conversation text is not persisted by the runtime; the model service may have its own logging behavior. Deleting a record removes it from active database queries, not necessarily forensic copies or backups. Use a separate database for testing with --db PATH.

## Tests

```sh
python -m unittest discover -s tests -p "test_mind.py" -v
node tests/core.test.js
```

Eight Python tests cover persistence, deletion, retrieval, goals, feedback, error handling, context assembly, and rejection of implicit model writes. These tests are included but have not been executed against the committed Python implementation in the development environment.

## Roadmap

1. Validate the Python runtime and local inference on target hardware.
2. Add measured self-evaluation, contradiction handling, provenance and confidence calibration.
3. Add bounded planning, explicit review and feedback-driven evaluation.
4. Improve retrieval, bilingual behavior and controlled learning.
5. Only then revisit the 3D model, animation, voice and VR.

The existing v0.1 browser interface and reference image are retained, but the Python mind currently has its own separate database and is not connected to the browser. No claim of consciousness, autonomous execution or self-modifying code is made.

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
