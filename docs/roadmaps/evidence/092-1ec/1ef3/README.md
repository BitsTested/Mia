# 1E-F.3 examination evidence

| Files | Source |
|---|---|
| `1ef2-windows-150803027781.log`, `1ef2-windows-package-report.zip`, `1ef2-windows-provenance.json` | Recovered exact historical Windows job and verified GitHub artifact. |
| `1ef3-local-regression.log`, `deterministic.json` | Local exact application tests and synthetic direct SQLite recall. |
| `1ef3-windows-terminal.log`, `1ef3-windows-package-report.zip`, `1ef3-local-package-report.json` | Integrated hosted Windows job `150810935738` and equivalent local package projection. The selected Windows terminal lines supplement the GitHub job. |
| `host.txt`, `model-verification.json`, `ollama-actual.json`, `ollama-runner.log` | Two-CPU Cloud guest, pinned manifest and local Ollama examination. |
| `captured-requests.json`, `native-actual.json`, `native-runner.log`, `native-memory.json`, `native-runtime.json` | Synthetic request capture and actual isolated native CPU execution. |
| `1ef3-ollama-four-core-evidence.zip` | Initial true integrated four-vCPU run, includes wrong fixed-load response and application-rejected Spanish cutoff. |
| `1ef3-guarded-regression.log`, `1ef3-guarded-browser.log`, `1ef3-guarded-package-report.json` | Final guarded-code local suite, browser core and exact canonical package. |
| `1ef3-guarded-en-evidence.zip`, `1ef3-guarded-es-evidence.zip` | Exact guarded English and Spanish answers, partial text, runner records and memory/latency metrics from run `49030920522`. Verified SHA-256 respectively `2278f1abbef907b3f78b5567b74bc41ef13e3787538d5ee2af0315047e5158a2` and `2fea53ba449bbfc192975859e50835e5aceeebd0984b8af3b44a69a2546f2f5d`. |
| `1ef3-guarded-windows-terminal.log`, `1ef3-guarded-windows-package-report.zip` | Final exact passing Windows desktop and update/rollback evidence on `77613f7`, job `150814437229`, artifact `16641101798`. |
| `stream-boundary/*` | 13 December direct Ollama 0.12.11 and 0.15.6 timed frames, pinned model and CPU attribution, plus application replay. |
| `walk-approved/*` | All four native original sequences, audit and four unmodified Linux application captures from run `49029837854`. |

The reports disclose timeouts and output rejections. The synthetic capture files contain test prompts and application-owned context. The model and runtime binaries are absent from the evidence.
