# Project MIA — Metacognitive Intelligent Architecture

**v0.5 — Stage 2: Functional Awareness**

MIA is an experimental persistent digital companion. The project director defines the vision and tests on physical devices; ChatGPT and Codex develop, document and verify changes. Mind first, body later. Functional self-modeling does not establish subjective consciousness.

## MIA Desktop — development preview

A native Tkinter desktop conversation window is now available in `mia_desktop.pyw`. This is a separate interface to the same CognitiveMind runtime and default private database, not a second AI or browser simulation. It uses the existing local Ollama model and installed Whisper environment. No new third-party GUI dependency is required on standard Windows Python with Tcl/Tk.

- Type a message and tap Send, or tap Speak to record one eight-second turn. Review/edit the transcription and send or discard it. The microphone never records automatically.
- The window displays preparation, listening, transcription, thinking and speaking status. Model and database work runs on a single worker thread; the GUI remains responsive. New messages are disabled while a turn runs. Closing waits for current work to finish.
- Select auto, English or Spanish recognition, enable spoken replies, and select a microphone. The selected device index and name, language and spoken reply preference persist in SQLite. Reselect the device if Windows changes its enumeration.
- Memory and New chat buttons access the existing runtime. Chat history is displayed in RAM; explicit memories and settings persist. Replies are displayed when complete, not streamed.
- Ollama must be running with the configured model installed. No automatic downloads or setup run at desktop launch.

After the new updater and desktop files are installed, run `py -3.12 mia_maintenance.py shortcuts` once. The new **MIA Desktop** shortcut targets pythonw.exe in the installed voice environment when available, and opens the graphical window directly rather than CMD. **Update MIA** remains a separate maintenance shortcut. The existing shortcut files are never overwritten. The desktop app and shortcut require Windows physical-device validation; the original working CLI is retained. Keep the known-good installation until the updated source is tested.

## v0.5 — Functional awareness

The runtime now keeps an observable self-model: whether its local language model is configured, has responded, or last failed; the last input modality actually observed by the console; whether the voice setup was checked; elapsed session time, local clock, saved-memory counts, learning goals, and operator-rated outcomes. These observations do not imply feelings, subjective consciousness, or access to sensors beyond explicitly supplied input.

| Command | Function |
| --- | --- |
| /awareness | Read current observable self-model and local time |
| /why | Inspect last tracked answer route, provenance and evidence counts |
| /growth | Recommend a learning priority based on recorded skill failures or gaps |
| /rate correct /rate incorrect /rate uncertain | Explicitly assess the last tracked answer once |

The model receives a compact self-model and source rules in context. Operator memories and MIA's identity must not be confused. Verified calculations are labeled separately from unverified neural outputs. The evidence counts indicate records supplied, not proof that a generated claim is correct. Feedback ratings are stored as aggregate outcomes (up to 1,000 rows), not conversation transcripts or independently verified labels. Ratings do not alter model weights. Session reset or memory corrections clear the last rateable answer. The latest model status is an observation of a past call, not a continuous health probe.

MIA can answer basic English and Spanish questions about her own capabilities and the distinction between functional monitoring and consciousness without requiring a neural model. No new user installation steps or external dependencies are introduced.

The previous speech CI test failed at physical audio initialization because the Linux runner has no PulseAudio server. The revised CI readiness probe uses headless mode solely for synthetic waveform tests; the actual Windows launcher still checks audio initialization. Physical microphone and speaker verification remain outstanding.

## Optional voice interface — local transcription prototype

Typed chat remains available without extra dependencies. On Windows, install 64-bit Python 3.12 (supported 3.10–3.13) and Ollama, download and extract the **entire** MIA project ZIP, then double-click **Start-MIA.cmd**. No separate voice installer is needed. On first launch, the unified startup script offers to install voice packages in ~/.mia/voice-venv and download the multilingual Whisper base model into the private speech cache. It also checks Ollama, attempts to start its local server if needed, and offers to download the language model if missing. Subsequent launches verify the cached voice model and installed dependencies without downloading them again when ready. Setup-Voice.cmd remains an optional standalone repair shortcut, not a required step. No microphone access or spoken output happens automatically at startup. Internet is needed for missing initial downloads or repairs, not normal local operation. If downloads are declined or fail, MIA can still run with typed input. An installed English or Spanish Windows local voice is needed for spoken output in that language.

In the MIA console:

| Command | Function |
| --- | --- |
| /listen | Start one eight-second recording from the default microphone |
| /listen 15 | Start one 15-second recording (2–20 seconds supported) |
| /voice auto | Detect spoken language |
| /voice en or /voice es | Force English or Spanish |
| /mic | List microphone indices |
| /mic INDEX or /mic default | Select microphone or reset to OS default |
| /speak on or /speak off | Opt in or out of Windows local spoken replies |
| /hearfix ola ma = Ollama | Explicitly teach a recurring transcription correction |
| /hearfixes | View stored correction mappings |
| /hearforget ID | Delete a mapping |

After each recording, MIA shows the original transcript, uncertain words and any literal learned correction suggestion. Press Enter to send the original, type /suggest to approve the suggestion, type an edited sentence to send that instead, or /cancel to discard. A typed edit does not become a permanent correction unless explicitly taught. Slash commands in transcripts cannot execute. Confirmed ordinary text reaches the same cognitive engine as typed messages; explicit natural-language memory requests may save information as usual. There is no always-listening mode.

Speech uses [faster-whisper](https://github.com/SYSTRAN/faster-whisper) CPU int8 inference and [sounddevice](https://python-sounddevice.readthedocs.io/en/latest/) input. Recording and resampling occur in memory; raw audio and rejected transcripts are not intentionally saved. Operating system, driver or model dependencies may have separate behavior. User-approved phrase mappings are stored in the existing private SQLite database and included in its backups. Word probability and language detection thresholds are heuristic, not proof of transcription accuracy. Correction matching is literal and case-insensitive, not semantic or automatic retraining. Auto-language recognition may be wrong on short or mixed-language recordings; select a language explicitly if necessary.

Windows local speech synthesis prefers an installed feminine voice matching the language, falling back to another installed voice in that language; if none is available, text remains available. No custom voice has been trained. The voice interface is turn-based timed recording, not continuous hands-free speech. Actual Ally microphone, speaker and Windows setup still require physical-device testing. `python mia_cognition.py --self-test` tests correction and confirmation with simulated speech; the separate live-voice workflow tests actual Whisper transcription on synthetic English and Spanish audio without a physical microphone.

The earlier neurocontext live run passed five of five simple automated matching criteria, but the model occasionally confused its own preferences with the operator's and produced an unnecessary contradictory sentence when explaining a correct calculation. These are real quality limitations. Raw neural arithmetic still failed two strict checks; see the [run](https://github.com/BitsTested/Mia/actions/runs/46879635046).

## v0.4.1 — Neurocontext

MIA's working memory now retains up to 24 exchanges in RAM, rather than only three. The model receives the latest three exchanges plus up to four relevant earlier user statements, ranked by lexical overlap and a small explicit bilingual vocabulary. Older generated replies are not recalled as facts. Relevant persistent memories and lessons use weighted keyword matching, accent normalization, common-word filtering, and a small English/Spanish alias dictionary. The context builder fits complete records into a 10,000-byte context budget; the user message and system prompt are separate. This is a byte budget, not a guaranteed model-token count. It is not embedding-based semantic search or comprehensive translation.

- `/context` shows counts and context size without revealing stored personal text.
- `/revise ID TEXT` explicitly updates an existing personal memory using its stable identifier. Corrections and deletions clear stale session context. Use /memory to see IDs.
- `/newchat` clears working memory; it does not delete permanent knowledge.
- Supported deterministic natural-language calculation results can be used in a later neural follow-up.
- Normal conversation remains RAM-only; only explicit saves persist in the private SQLite database. No training of neural weights occurs.

Run `python mia_cognition.py --self-test` for the regression suite, including ten new context checks. Run `python evaluate_context.py` with the installed baseline model for a separate live five-prompt evaluation of cross-language recall, memory correction, older session recall and verified-result follow-up. The original raw-model benchmark remains distinct. Passing synthetic context-selection tests does not establish the live model will reliably use the supplied evidence.

The existing Start-MIA.cmd launcher remains the entry point; no new package installation is required beyond Python and Ollama. Windows installation and physical-device validation are deferred until the director is ready. Future priorities: test live context grounding, broaden multilingual semantic retrieval and implement explicitly approved training examples with independent evaluation.

## Maintenance — no reinstall required

After downloading and extracting this revision, three Windows launchers are available:

- **Start-MIA.cmd:** run MIA with the installed local model or use rule-based mode.
- **Backup-MIA.cmd:** copy the default memory database into your home folder under .mia/backups, using SQLite's backup API and a database integrity check. No internet is required. These copies contain private information and are not encrypted. Keep an additional protected copy somewhere you control.
- **Update-MIA.cmd:** close MIA, run the updater, then type YES. It downloads the current development branch archive into temporary storage, validates it, backs up the default memory database, and updates managed source files inside the existing installation. Identical files are not rewritten; new files are added and obsolete managed files removed. Unmanaged local files are preserved, and collisions with them stop the update. The update journal retains only one previous source delta for rollback. No model, dependency environment, or live memory database is replaced.

The updater uses the public development branch (not a signed stable release). Internet is needed for source updates. Close all MIA sessions first. The updater serializes maintenance operations but does not lock out an already running MIA session. Use `python mia_maintenance.py rollback` to restore the previous source revision, or `python mia_maintenance.py recover` if an interruption leaves pending changes; both are source-only recovery, not database migration rollback. A successful update keeps the newest automatic memory snapshot in ~/.mia/backups/automatic; separately created manual backups are not pruned. Updates are for extracted application folders, not Git checkouts. Review source changes before launching. Windows physical-device validation remains required.

### Windows desktop shortcuts

After obtaining the new updater and desktop files in the existing extracted folder, run `py -3.12 mia_maintenance.py shortcuts` once from that folder. The helper creates standard MIA Desktop and Update MIA desktop shortcuts without overwriting existing shortcuts. MIA Desktop uses the existing private voice Python environment if available and opens the graphical application directly; Ollama must already be running and its model installed. Desktop voice preferences persist. Update MIA opens the in-place updater; close the running app before updating. If Smart App Control blocks a shortcut or script, keep security enabled; the shortcut mechanism has not yet been tested on the Ally. Existing v0.5 installs must adopt the two new updater files once; the original updater cannot install in place.

## Stage 2 live evaluation findings

The first actual Qwen baseline [run](https://github.com/BitsTested/Mia/actions/runs/46877738394) completed all eight prompts: three automatic passes (learned fact and two session continuity checks), two strict failures, and three human-review items. The English word problem returned the correct result (51) with extra calculation text contrary to the requested number-only format. The Spanish word problem returned 45 instead of 46. The reviewed English and Spanish open dialogue and uncertainty responses were coherent on these examples. This is not a complete language benchmark. The original raw-model evaluator remains unchanged so failures are reproducible.

The integrated cognitive runtime now has a narrow deterministic route for supported bilingual equal-group subtraction templates with numeric quantities. It calculates the result and detects inconsistent quantities. This is not a general word-problem solver; /chat still explicitly invokes the raw model. Separate regression tests measure the integrated route. Continue to evaluate live neural reasoning independently.

## Stage 2 — Start MIA with a real language model

**First on Windows (ROG Xbox Ally):**

1. Install [Python 3.10 or newer](https://www.python.org/downloads/windows/) and [Ollama for Windows](https://ollama.com/download/windows). Enable Python's launcher/PATH if the installer offers it. Open Ollama once.
2. On the [development branch](https://github.com/BitsTested/Mia/tree/mia/cognitive-core-v1), choose Code > Download ZIP. Extract the entire ZIP to a folder. If you previously cloned with Git, use git pull instead.
3. Double-click Start-MIA.cmd. Approve the optional automatic voice setup and initial local language-model download. The recommended language model is about 2.5 GB, excluding speech packages, speech model, runtime and memory overhead. No additional installer or manual pip command is required under normal conditions.
4. When the console says You>, type a message in English or Spanish, or type /listen to record and /speak on to enable spoken replies. Type /quit to close. Type /state to inspect the active configuration; /newchat clears temporary conversation context.

If using a terminal instead:
```sh
ollama pull qwen3:4b-instruct-2507-q4_K_M
python mia_cognition.py --intelligent
```

The baseline is Qwen3-4B-Instruct-2507, a four-billion-parameter open-weight model licensed Apache-2.0. [Model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) and [Ollama tags](https://ollama.com/library/qwen3/tags). The exact Ollama tag is pinned by name; live reports record the actual installed model digest. The 8,192-token runtime context and capped output are chosen to limit resource use on a 16 GB handheld. Performance is not yet measured on the Ally. This is a borrowed baseline, not a MIA-trained checkpoint.

Use /chat followed by a question to explicitly route to the neural model; ordinary open-ended conversation also uses the model when configured. Known deterministic tasks and explicit memory commands remain local. Up to 24 exchanges are retained in RAM only; the context builder selects the latest three and relevant earlier user statements, not a permanent transcript. Knowledge corrections and deletion clear stale dialogue context. Only explicit operator commands alter stored memories or lessons; generated text is not executable. Ollama itself may have its own logging behavior, so review its configuration before using private data.

## Evaluate Stage 2

```sh
python mia_cognition.py --self-test
python evaluate_model.py --output mia-baseline.json
```

The first command runs isolated regression tests without needing model weights. The second requires an installed running local model and evaluates real generation on synthetic English/Spanish dialogue, word problems, taught facts, session continuity and uncertainty. Five checks use simple deterministic criteria; three open-ended responses require human review. A digest and available latency/token metrics are captured. A passing smoke test is not a claim of broad language fluency or general intelligence. Neither evaluation uses your personal database.

A separate GitHub Actions live-model workflow downloads the baseline to an isolated runner on its first workflow-file push or manual dispatch. It publishes synthetic evaluation results when available. See the Actions tab for actual run status. Do not confuse mocked integration tests with real neural output.

Android may still run the Python offline runtime using Termux. Native Android or Meta inference and secure shared access to the Windows mind are future milestones, not implemented in this release.

## Offline or advanced installation (Python 3.10+)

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

Default database: ~/.mia/mind.sqlite3. It is not encrypted and is intentionally outside the public repository. The existing v0.2 database schema is preserved with additive tables for knowledge, skills, language and gap categories. Ordinary chat text is not saved to disk by the runtime; recent neural exchanges are temporarily held in RAM; explicit memories, goals, feedback and lessons are. The model service may have its own logging policy. Decision metadata is bounded to the latest 1,000 entries. Do not commit databases, private exports, or credentials. Deletion is logical, not guaranteed forensic erasure.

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
- Test files: tests/test_mind.py, tests/test_cognition.py, tests/test_language_model.py and tests/core.test.js. Live evaluation: evaluate_model.py.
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


### Desktop experience and voice design requirements

The desktop home screen is a dark minimalist welcome view, with a centered greeting, an Ask MIA composer, and menu-accessible memories and settings. Sending a prompt opens the conversation view. New chat clears temporary context and returns to the welcome screen without deleting saved memories.

Turn-taking is deliberately sequential: with spoken replies enabled, new input is disabled during generation and until local speech synthesis finishes (or reports an error). The UI remains responsive; no overlapping conversation turns. Full reply text is passed to synthesis without the former 2,000-character truncation.

Operator feedback (2026-12-02): the existing feminine Windows synthesized voice sounds robotic but is acceptable for the current prototype. A more natural feminine voice is a future quality improvement, not a current dependency change. Preserve offline-first speech and user control. The current voice is not GPT voice and no custom voice model has been trained.


### Sprite MIA v1 — lightweight embodiment

MIA's provisional pixel-art avatar uses 12 aligned 32×48 pixel frames (three per direction) stored as a small, locally decoded PNG asset. The Tk renderer requires no additional GUI or game-engine dependency. On initial startup and each accepted conversation turn it randomly selects down, left, right or up, with replacement. The selected direction stays constant for the complete processing interval; subsequent prompts may choose the same direction. Each walk cycles idle/step A/idle/step B at 160 ms per frame. The avatar walks in place, returns to front-facing idle as soon as the reply arrives, and remains idle during spoken playback. Input is still locked until speech finishes. Missing artwork falls back to the text status rather than preventing conversation. No model calls, networking, or memory writes are caused by the animation. Lip sync, full-body movement commands, and 3D mixed reality remain future work. The avatar is an artistic prototype, not a validated reconstruction of the original 3D reference.


### Trainer portrait — experimental speech-driven animation

During spoken desktop replies, the overworld walking sprite stops and an aligned trainer portrait appears beside the conversation. Its four initial mouth shapes (rest/closed, narrow, open, rounded) are selected by local System.Speech viseme events, not a repeating talking GIF. The speech bridge transmits only event ID, audio position and duration to the UI; the spoken text and audio are not saved by the bridge. The full utterance is spoken synchronously on the worker, keeping the input locked. When playback completes or reports failure, the portrait returns to rest and is hidden. If the event-enabled synthesizer fails before speaking begins, the original local voice path is used without fabricated animation. This is approximate viseme grouping, not verified lip sync: actual event availability, callback/audio latency, English and Spanish pronunciations and the Windows voice path need Ally validation. Natural gestures, blinking and more mouth poses remain future work. No new neural model or online speech service is required.


### In-app release updates (development implementation)

MIA Desktop checks once at startup for the latest published, non-draft, non-prerelease GitHub release. A network failure does not block local conversation. The update button also permits a manual retry. Newer releases must have a vMAJOR.MINOR.PATCH tag and a matching MIA-VERSION.txt in their source archive. The user approves the specific version before closing the app; no experimental branch commit is silently installed. The approved tag is resolved to a pinned commit SHA. Versions may be skipped (e.g. 0.7.0 directly to 0.9.0); a stale approval cannot downgrade the installation.

Update controls are disabled during active conversation turns, recording review and spoken playback. After the cognitive worker closes its database connection and the desktop process releases the application lock, a separate window downloads the source archive, backs up profile databases and applies the recoverable same-folder updater. It keeps one source rollback, skips unchanged files and preserves local models, user files and live memory. A successful update reopens the same app; a failed update reports the error without automatically launching potentially incomplete source. Recovery is available via the maintenance utility. The existing manual development-branch updater remains separate.

The current source identifies itself as 0.6.0-dev; there is no published stable release yet. Stable release publication requires tested source and matching version metadata. HTTPS and pinned revisions are not a cryptographic release signature. Signed distribution, packaged installer, dependency migrations, cross-version database migration testing, and actual Windows restart/recovery testing remain outstanding. This does not promise that future versions with changed dependencies can always upgrade through source replacement alone.


### MIA voice identity — Dora (primary), Claude (backup)

Dora (Kokoro ef_dora) is the default selection. Open the desktop menu, Speaking voice, and select Dora to prepare the optional engine and model files after approving the download. Choose Claude (Piper es_MX-claude-high) if Dora is not preferred. The selected voice persists separately for each profile. Windows voice remains an explicitly selectable compatibility option. Spoken replies must still be enabled in voice settings.

Neural speech runs in an isolated user-local environment under ~/.mia/neural-voice, not the existing recognition environment. Setup uses pinned top-level engine versions (kokoro-onnx 0.6.1 and piper-tts 1.3.0) and upstream model files; transitive packages are not locked. It is initiated only by the user's consent, and tests local synthesis before marking a voice prepared. Models are not bundled in the source ZIP. No network service is used for normal speech. The whole reply is synthesized in RAM and played synchronously; the existing worker keeps input locked until playback returns. If synthesis cannot start, Windows speech is used with a notice. Failed/uncertain playback is not replayed automatically.

Dora is a Spanish voice; English with the same voice vector is experimental. Claude is Mexican Spanish; when Claude is selected, English routes through Dora (or the installed Windows voice if Dora is unavailable). These engines do not yet supply the SAPI viseme events used by the speaking portrait. The neural portrait stays at rest; precise lip-sync and full-body animation remain pending. Real audio, pronunciation, package installation, model integrity and performance must be validated on the Ally. No claim of an exact North Philadelphia accent or modified pitch is made.

Upstream: https://github.com/thewh1teagle/kokoro-onnx (MIT wrapper; Kokoro model Apache-2.0), https://github.com/OHF-Voice/piper1-gpl (GPL-3.0-or-later, separately installed), https://huggingface.co/rhasspy/piper-voices/tree/main/es/es_MX/claude/high (voice model card and dataset licensing). Review third-party license obligations before distributing a bundled installer.


### Desktop wardrobe prototype

Use the Wardrobe menu or type/say "MIA, change into business attire", "change into gym attire", "change into casual clothes", or "take a shower" (also supports listed Spanish phrases). The existing sprite moves through a covered base outfit, shirt and final outfit. Shower is represented by a private curtain followed by fresh casual clothes. These are provisional palette and frame changes on the existing sprite, not detailed garment handling. Changes run after the reply and any speech finish; new input is locked until the sequence completes. The outfit remains for the current desktop session. No explicit nudity. Speaking portrait art is separate and does not yet follow wardrobe state. 
