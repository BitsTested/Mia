# Windows managed runtime staging

The development import command stages Ollama 0.12.11 for Windows x64 from a local copy of the vendor ZIP. It verifies the vendor SHA-256 before extracting the Ollama executable and its CPU and Vulkan libraries. It publishes the completed directory at `~/.mia/runtime/ollama` in one rename. The desktop already checks that path when it needs to start an engine. The importer refuses an existing managed path and leaves the Ollama model cache and MIA data outside its destination. [Ollama release and vendor checksums](https://github.com/ollama/ollama/releases/tag/v0.12.11)

## Offline desktop import

On Windows, choose **Install local AI engine from ZIP** in the MIA menu. Select the pinned `ollama-windows-amd64.zip` from a local disk or USB drive. MIA verifies and stages the selected archive, then checks engine readiness and tells you if its model is missing. If a managed runtime already exists, choose **Retry local AI engine** to check that installation.

The same importer can be run from the source directory for development diagnostics.

```powershell
python -m tools.install_managed_ollama C:\path\to\ollama-windows-amd64.zip
```

The command uses the local ZIP and writes a `runtime-inventory.json` receipt containing the version, ZIP digest and hashes of the staged files. It neither runs the Microsoft redistributable installer nor extracts the unrelated CUDA/ROCm backends. A fresh Ollama model inventory still requires an existing model cache or an approved model installation through a separate path.

## Evidence and remaining work

The official 1,934,442,294-byte ZIP passed full digest verification and staged 91,855,272 bytes across 11 Windows x64 PE files in 5.923 seconds on the Linux development executor. A simulated Windows lookup found the staged executable. This exercise covered offline file staging. Actual executable startup, CPU or Vulkan inference, Windows prerequisite availability and restart behavior require a Windows execution test.

The managed runtime workflow prepares the vendor ZIP, imports it under a clean temporary Windows user-data directory and checks the live server version and empty local model inventory. It uploads no binaries. The Windows runner can verify executable startup and the HTTP service. A clean device still needs an offline installation and inference test. [Managed runtime workflow](../.github/workflows/managed-runtime.yml)

- Package a relocatable desktop Python and Tk runtime with a Windows launcher. A frozen executable would need explicit handling for the source updater, shortcut target, voice worker and virtual environment setup because those paths expect a Python interpreter or source script. Confirm stable model and profile paths before installing on an existing device.
- Validate CPU and Vulkan launches and detect missing Windows loader prerequisites on a clean Windows installation. Test setup and recovery with networking disabled, an existing cache, a missing model and a cold reboot. Check audio and controller behavior on the base Ally. Prepare a separate native SteamOS runtime package and run its tests on both Deck models.
- Complete the notices and redistribution review for the exact selected binary dependencies, speech engines, converted weights and voice vectors. Ollama source is MIT-licensed, the upstream Qwen model and Kokoro weights list Apache 2.0, and Claude's model card lists Apache 2.0 for the dataset. Check the exact conversion artifacts and transitive dependencies before creating a bundle. [Ollama license](https://github.com/ollama/ollama/blob/v0.12.11/LICENSE) · [Qwen model](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507) · [Kokoro upstream model](https://huggingface.co/hexgrad/Kokoro-82M) · [Pinned Claude model card](https://huggingface.co/rhasspy/piper-voices/blob/0c9c5d340496a47205a799eb046aab69334a88e9/es/es_MX/claude/high/MODEL_CARD)
