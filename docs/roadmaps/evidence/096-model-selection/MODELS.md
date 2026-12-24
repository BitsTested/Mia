# Model provenance for the 0.9.6 selection lab

All four text models use Q4_K_M. No vision or audio projector is needed. The links pin the exact inference files. The model cards identify reference checkpoints. The publishers of the conversions do not establish the exact source revision used for each conversion.

| Reference checkpoint | Inference artifact | Bytes | SHA-256 of the GGUF |
|---|---|---:|---|
| [Qwen3 4B Instruct 2507](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/tree/cdbee75f17c01a7cc42f958dc650907174af0554) | [Ollama control](https://registry.ollama.ai/v2/library/qwen3/blobs/sha256:85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9) | 2,497,280,480 | `85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9` |
| [Microsoft Phi-4-mini-instruct 3.8B](https://huggingface.co/microsoft/Phi-4-mini-instruct/tree/cfbefacb99257ffa30c83adab238a50856ac3083) | [bartowski](https://huggingface.co/bartowski/microsoft_Phi-4-mini-instruct-GGUF/resolve/7ff82c2aaa4dde30121698a973765f39be5288c0/microsoft_Phi-4-mini-instruct-Q4_K_M.gguf) | 2,491,874,688 | `01999f17c39cc3074afae5e9c539bc82d45f2dd7faa3917c66cbef76fce8c0c2` |
| [Qwen3.5-4B](https://huggingface.co/Qwen/Qwen3.5-4B/tree/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a) | [Unsloth](https://huggingface.co/unsloth/Qwen3.5-4B-GGUF/resolve/e87f176479d0855a907a41277aca2f8ee7a09523/Qwen3.5-4B-Q4_K_M.gguf) | 2,740,937,888 | `00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4` |
| [Google Gemma 4 E2B IT](https://huggingface.co/google/gemma-4-E2B-it/tree/4adf15748de9e1a0097b6274cee9c15836c41c37) | [Unsloth](https://huggingface.co/unsloth/gemma-4-E2B-it-GGUF/resolve/0314792d7f1f7e229411f620751375812bb9faf2/gemma-4-E2B-it-Q4_K_M.gguf) | 3,106,738,272 | `740185b21d22ceb83a11c3aa62ad5842ef32c70f6096d756bbee85a1e4ec34b8` |

**Scope of verification.** Anonymous HEAD requests returned HTTP 200 and matching lengths for all four artifacts. The three Hugging Face repositories list direct quantizations of the named checkpoints. Their LFS object IDs matched the pinned URLs’ linked ETags. The [control manifest](https://registry.ollama.ai/v2/library/qwen3/manifests/4b-instruct-2507-q4_K_M) matched the existing MIA pin `0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0`. Each inference job also checked GGUF magic, size and SHA-256 before loading. See the startup records and QA pins.

**Gemma identity.** The Unsloth GGUF is a third-party conversion of Google's original instruction-tuned model. Google’s [own Q4_0 file](https://huggingface.co/google/gemma-4-E2B-it-qat-q4_0-gguf/tree/675cff42a74c774d6cb76f76d8eacb49b48c9b93) derives from a separately trained QAT checkpoint and was excluded. Google reports 2.3B effective parameters and 5.1B including embeddings for the full model. E2B alone cannot predict resident memory.

## Native text prompts

The lab used [llama.cpp b13171](https://github.com/ggml-org/llama.cpp/blob/b13171/tools/server/README.md) with a fixed 2,048-token allocation. Qwen3 retains the frozen MIA ChatML renderer. Each challenger uses the server's native `/apply-template` with `chat_template_kwargs.enable_thinking=false`, followed by `/completion` with the model's stop tokens. This disables the template's optional reasoning mode where supported. There was no switch to a separate reasoning model. No evaluation label or expected answer entered the request.

* Phi uses `<|end|>` between turns and ends the prompt with `<|assistant|>`. Its template has no thinking switch.
* Qwen3.5 ends with `<|im_start|>assistant\n<think>\n\n</think>\n\n` when thinking is disabled. The embedded and upstream defaults differ. Set the flag explicitly.
* Gemma uses `<|turn>model\n` and omits the system `<|think|>` token with thinking disabled.

For the three challengers, the repository-level GGUF template and corresponding publisher template produced identical prompts in sandboxed Jinja 3.1.6 on three sample histories each, with thinking off. These checks covered a single turn, a Spanish follow-up and consecutive user messages. They exclude tools, runtime parsing and inference. Loaded-file checks proceeded separately. The first Gemma job stopped before generation. The runtime had trimmed whitespace from the embedded template. On the repaired pair, the raw template and runtime template matched after trimming. For every subsequent Gemma prompt the lab rendered the pinned Google template with sandboxed Jinja, checked the plain text structure and compared token IDs including the beginning-of-sequence token. See `qa/selection/gemma.py` and the recorded `native_match` fields.

## License and tuning boundaries

* Microsoft’s [MIT license](https://huggingface.co/microsoft/Phi-4-mini-instruct/blob/cfbefacb99257ffa30c83adab238a50856ac3083/LICENSE) permits adaptation and redistribution with the copyright and permission notice. Review the [third-party notices](https://huggingface.co/microsoft/Phi-4-mini-instruct/blob/cfbefacb99257ffa30c83adab238a50856ac3083/NOTICE.md) for included components. The converter’s card lacks a separate license declaration.
* [Qwen3](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/blob/cdbee75f17c01a7cc42f958dc650907174af0554/LICENSE), [Qwen3.5](https://huggingface.co/Qwen/Qwen3.5-4B/blob/851bf6e806efd8d0a36b00ddf55e13ccb7b8cd0a/LICENSE) and [Gemma 4](https://ai.google.dev/gemma/docs/gemma_4_license) use Apache 2.0. Adaptation and redistribution are permitted subject to its terms. Ship the license, identify modified files, preserve applicable attributions and carry forward relevant NOTICE text. Trademark rights remain separate.
* For any later tuning, start from a pinned original checkpoint, document data rights, keep private profiles and held-out evaluation data out of training, and version adapters separately. Review all component terms before packaging. No distribution or default change is authorized by this inventory.
