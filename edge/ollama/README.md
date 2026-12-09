# Local GPU finance policy runtime

This image packages Ollama and a checksum-locked Qwen3 1.7B Q4_K_M model. It is
private to the Compose network, publishes no host port, uses no cloud model and
downloads no weights at startup. `runtime: nvidia` is required. Readiness preloads
the pinned model and rejects a missing GPU or a CPU-only resident model.

Jetson One runs JetPack 5 / L4T R35.5 on an 8 GB Orin NX. Ollama is deliberately
pinned to **0.40.17**, which retains `cuda_jetpack5`; newer upstream releases
removed that backend. Do not update the base image independently of the JetPack
compatibility and real-device GPU acceptance tests. The packaged runtime keeps
only this JetPack CUDA backend. The platform retains its existing 2 GB memory,
2 CPU and 512 PID limits. Docker's default runtime remains unchanged. The non-root UID 10001 uses primary
GID 44, matching Jetson One's `video` GPU device group (0660); it does not run as
root or request privileged mode. Recheck that group mapping on another device.

Hosted ARM64 CI tests immutable packaging, model blob hashes, offline loading,
structured JSON output and rejection of CPU-only readiness. It cannot certify
GPU inference. `ci.py` without `--schema-only` is the strict synthetic classifier
test for the Jetson; [The Agent integration test](https://github.com/edgez-ai/agent/tree/codex/contextforge-agent/contextforge/gateway/ci-policy-integration.py) tests actual
MCP hooks against synthetic REST responses in a **fresh disposable gateway**.
Never run that fixture against the production database.

The 0.6B model failed synthetic bypass classification and was rejected. Qwen
classification is a secondary, bounded check, not a proof of complete PII
recognition. Hard rules and complete-result deterministic masking provide the
mandatory controls. The model receives an already-masked sample, cannot rewrite
financial values, and cannot override either control. Classification can still
reject benign data; model timeout, invalid output, wrong model version or lost
GPU residency fail closed. Serialized inference has a bounded queue and is
intended for this initial low-volume finance connection.

See the [finance policy](../contextforge/README.md#finance-policy) for scope.

Upstream references:

- [JetPack 5 removal](https://github.com/ollama/ollama/pull/19865)
- [Pinned Dockerfile](https://github.com/ollama/ollama/blob/v0.40.17/Dockerfile)
- [Qwen3 1.7B model](https://ollama.com/library/qwen3:1.7b)
- [Structured outputs](https://docs.ollama.com/capabilities/structured-outputs)

Ollama is MIT licensed; the Qwen model is Apache-2.0. Preserve upstream license
notices when redistributing this derived runtime.
