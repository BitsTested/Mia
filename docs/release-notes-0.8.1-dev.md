# Project MIA 0.8.1-dev Cognitive Refresh

The original hardware checkpoint is preserved at `940a29d5fdb10842e4b0edab2c61cb0fe5e2b14c` on `mia/checkpoint-0.8.0-dev-940a29d`. The separately tested 0.8.0-dev combination remains at `be336c3b231753fe5578f94dcac7dc47402ff9fc`. This development branch retains its runtime and voice work, with the current owner-directed quarantine for the seven exercise clips. The gym directions, outfit idle poses and established voice controls are available. The exercise atlases remain available in the offline animation audit.

## Correct saved facts

- Type or say “Correct this saved fact: my favorite drink is soursop juice” or “Corrige este dato guardado: mi bebida favorita es papelón con limón”.
- The complete corrected statement identifies one private field by subject and relationship. MIA resolves conflicting older values for that field in one SQLite transaction. Other subjects and other profiles keep their own records.
- Ask the preference again in either language after starting a new chat and after restarting MIA. The corrected record is operator testimony. Use `/why` to inspect the last preference answer’s evidence category.
- The quoted replacement command still handles exact private text edits. See the [memory architecture](memory-architecture.md).

## Repeatable QA

Run the deterministic battery in temporary test profiles with no inference. It checks the live device date, identity, a bilingual correction that resolves two conflicting memories, speaker attribution, profile isolation, a working-memory follow-up after 16 intervening turns, and persistence after closing and reopening SQLite. It also checks that an arithmetic answer and a saved preference have different evidence categories.

```text
python evaluate_cognitive_refresh.py --output cognition-assessment.json
```

Compare already installed models with the raw-model battery. It bypasses application answer rules and records the exact model digest, test failures, prompt and decode timings, first text, and reported CPU/GPU allocation when available. Use a new output file and keep the server, thread count and power conditions consistent across models.

```text
python evaluate_cognitive_refresh.py --model qwen3:4b-instruct-2507-q4_K_M --threads 2 --output qwen3-assessment.json
```

The deterministic battery passed 33 of 33 checks, up from 29 of 33 on the combined 0.8.0-dev source. The raw-model results are tracked separately from that improvement. Physical Xbox Ally and Steam Deck testing remains required for inference speed and allocation, offline boot and recovery, microphone and speaker behavior, controller input and extended operation.

This source candidate uses the existing installed Python runtime, model caches and speech assets. For hardware QA, back up the local profiles and run the pinned candidate from its own directory. Keep the original shortcut available for rollback. The in-app update feed follows published stable releases.
