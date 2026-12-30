# Public source notes

Only small public metadata and documentation were retrieved. No weights were fetched. GitHub evidence files record matched source lines and the Git blob identifier returned by the GitHub connector. Other files are verbatim publisher or registry responses. The checksum list records the local evidence bytes.

- [LICENSE](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/resolve/cdbee75f17c01a7cc42f958dc650907174af0554/LICENSE)
- [README.md](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/resolve/cdbee75f17c01a7cc42f958dc650907174af0554/README.md)
- [bnb-install.json](https://github.com/bitsandbytes-foundation/bitsandbytes/blob/0.49.2/docs/source/installation.mdx) at Git blob `3d170436d0f1261f7731b347f1eaa6685cd88713`
- [config.json](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/resolve/cdbee75f17c01a7cc42f958dc650907174af0554/config.json)
- [hf-bnb.json](https://github.com/huggingface/transformers/blob/v4.56.2/docs/source/en/quantization/bitsandbytes.md) at Git blob `60c3c2dfebf9812ccd40bba3482be5068dc54b69`
- [hf-peft.json](https://github.com/huggingface/peft/blob/v0.17.1/docs/source/developer_guides/quantization.md) at Git blob `a094f82cfc4c865d26c8f992a7d2707e797b139b`
- [hf-qwen3.json](https://github.com/huggingface/transformers/blob/v4.56.2/src/transformers/models/qwen3/modeling_qwen3.py) at Git blob `81b16c4ee6b6eb30acc531bf8cddd31d07065ac1`
- [hf.json](https://huggingface.co/api/models/Qwen/Qwen3-4B-Instruct-2507?blobs=true)
- [llama-b13171-adapter.json](https://github.com/ggml-org/llama.cpp/blob/b13171/src/llama-adapter.cpp) at Git blob `824601ed6f6a0b6f75d7ca429090fd17bc58c65a`
- [llama-b13171-convert.json](https://github.com/ggml-org/llama.cpp/blob/b13171/convert_lora_to_gguf.py) at Git blob `a6c9002aa6e78e8d87a52c0c40ef4ab23dc34c2e`
- [llama-b13171-hf.json](https://github.com/ggml-org/llama.cpp/blob/b13171/convert_hf_to_gguf.py) at Git blob `11fa4a353cd8eedd92156f487ed409c06b5810e6`
- [llama-b13171-quantize.json](https://github.com/ggml-org/llama.cpp/blob/b13171/tools/quantize/README.md) at Git blob `3d5cb72ce447775c2f080de808185d75cf945db3`
- [llama-b13171-qwen.json](https://github.com/ggml-org/llama.cpp/blob/b13171/conversion/qwen.py) at Git blob `f65aea3569828d3793785562a66080cbace65c21`
- [llama-b13171-server.json](https://github.com/ggml-org/llama.cpp/blob/b13171/tools/server/README.md) at Git blob `fc295641db95dba004a9b3a8db3c9be918770ddb`
- [model.safetensors.index.json](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507/resolve/cdbee75f17c01a7cc42f958dc650907174af0554/model.safetensors.index.json)
- [ollama-config.json](https://registry.ollama.ai/v2/library/qwen3/blobs/sha256:b72accf9724e93698c57cbd3b1af2d3341b3d05ec2089d86d273d97964853cd2)
- [ollama-license](https://registry.ollama.ai/v2/library/qwen3/blobs/sha256:d18a5cc71b84bc4af394a31116bd3932b42241de70c77d2b76d69a314ec8aa12)
- [ollama-manifest.json](https://registry.ollama.ai/v2/library/qwen3/manifests/4b-instruct-2507-q4_K_M)
- [peft-prepare.json](https://github.com/huggingface/peft/blob/v0.17.1/src/peft/utils/other.py) at Git blob `97334c8863f5a69d2c5d34b99f132b358eaba328`

The Qwen revision lists three BF16 safetensors shards. The following are publisher claims from the metadata, unverified against the actual shard bytes.

- model-00001-of-00003.safetensors · 3,957,900,840 bytes · SHA-256 `75311d91bb08cf0b882913da464a1e722a31fb44db35208663487efb7a3d8ed6`
- model-00002-of-00003.safetensors · 3,987,450,520 bytes · SHA-256 `0b48adbb1f60e901153d91907ba11ce63bd4b8b584482e730f48808d055dfba1`
- model-00003-of-00003.safetensors · 99,630,640 bytes · SHA-256 `7dd39ccca5e4de123c74c14af44c9bf2eb75df33b4614382af0134528e060d5d`

There are 4,022,468,096 BF16 parameters per the model API and direct calculation from config. Their raw payload is 8,044,936,192 bytes. Shard file sizes total 8,044,982,000 bytes. The model index metadata reports 8,045,591,552 bytes, so avoid treating it as an exact parameter or storage count. The API totalFileSize of 8,045,014,819 bytes is the sum of the shards and index. The actual shard headers and contents were not inspected.
