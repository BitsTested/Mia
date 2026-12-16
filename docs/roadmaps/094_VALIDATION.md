# MIA 0.9.4 validation

The exact physical results and archive verification are in the [recovery roadmap](094_RECOVERY_ROADMAP.md). Hosted comparisons run on an AMD EPYC 9V74 VM with a two-CPU cgroup quota and no hardware GPU device. Ollama 0.15.6 serves the approved pinned Qwen model on an isolated loopback listener. Directly measured hosted results will be appended alongside the full synthetic prompts and responses.

Initial context increment local regression: 580 passed and one historical skip. Focused prompt routing: 3/3. Live prompt and answer comparisons are in progress.
