### Staging memory comparison

One pair of offline Linux runs used the same verified Qwen GGUF, llama.cpp b13171 CPU server and Whisper Base int8 snapshot. Each ran in a fresh Python process and exercised the host validation procedure, including a synthetic memory save and reopen, one generated response, recognizer load and server shutdown. The first used the original host from e1ba9069ad8b577d63da3d035d6c121abe375468. The second used the revised host. Both used the same current application modules otherwise. The harness supplied already verified Linux assets in place of the Windows installer.

| Validation order | Python RSS at peak (KiB) | Server RSS at peak (KiB) | Combined peak (KiB) | Samples with both loaded |
|---|---:|---:|---:|---:|
| Whisper before Qwen | 175,056 | 2,819,976 | 2,995,032 | 1,202 / 1,375 |
| Whisper after Qwen shutdown | 30,548 | 2,819,804 | 2,850,352 | 0 / 1,498 |

The revised order reduced the largest observed combined RSS by 144,680 KiB (141.29 MiB, 4.83%). The sampler read Linux /proc VmRSS for both processes in each sampling cycle with a nominal 10 ms pause. Short peaks can be missed and summed RSS can double-count shared pages. The result measures staging only. It does not establish Windows physical or commit headroom, in-use voice memory, device readiness, or latency.

Run from the repository root with the pinned models and speech dependencies provisioned offline. Supply a new output path. The first host module must be available in the local Git history.

```sh
python qa/rc096/staging_memory.py /path/to/llama-server /path/to/model-store /path/to/whisper-cache /path/to/staging-memory.json
```
