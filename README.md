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
