# Benchmarking and monitoring

## 1. Separate benchmark engines

Native llama-bench results and application-level server results measure different things and must not be presented as interchangeable.

### A. Native llama-bench

The selected runtime's llama-bench executable is invoked with an argv array. The current GUI exposes model, prompt token count, generation token count and repetitions. The raw output and command are retained in the benchmark record and log file.

Native measurements reflect llama.cpp's benchmark modes; they are not equivalent to end-to-end client request latency.

### B. OpenAI-compatible server benchmark

The HTTP benchmark sends controlled chat-completion requests to a selected server endpoint.

Current controls:
- endpoint/base URL;
- server model alias;
- prompt;
- request count (1–100);
- output token limit (1–4096);
- concurrency (1–32, not greater than request count);
- streaming or non-streaming mode.

The worker uses bounded concurrency and retains each individual request sample. Failed requests are recorded as failures so the run can be marked PARTIAL instead of silently discarded.

Streaming mode measures TTFT from request dispatch until the first non-empty streamed content event. The overall request duration ends when the stream completes. It requests server usage metadata where supported.

Token throughput is calculated only when the server reports completion token usage. Stream chunk counts and character counts are not treated as token counts. When usage is unavailable, the throughput field is null.

Current summaries include successful/failed request count, concurrency, wall duration, mean and p95 request latency, mean TTFT when streaming, reported completion-token total and usage-based aggregate tokens/second where possible.

For local managed servers, results are associated automatically with the matching session/model/runtime. For external servers, the user selects the model represented by the server alias in the current workspace; the runtime reference remains null.

## 2. Reproducibility

Each saved run retains:
- start/end timestamps;
- endpoint and server model alias;
- prompt and output-token limit;
- request count, concurrency and streaming mode;
- per-request results and error information;
- aggregate measurements and measurement notes;
- related workspace/model and runtime when known.

Prompts are stored in the local benchmark configuration. Do not include them in a diagnostic export unless the user explicitly chooses to share the benchmark record.

## 3. Monitoring

### Server
When available, the monitor reads:
- /health;
- /metrics and parsed Prometheus samples;
- /slots.

Unsupported endpoints remain explicitly unavailable. They are never represented as fabricated zero values.

### Linux process
The monitor reads available /proc process data including VmRSS, VmSize and thread count. Unsupported GPU measurements are not fabricated.

### Sampling
Automatic monitoring is enabled by default. It checks active server sessions in round-robin order. The interval can be set to 5, 10, 15, 30 or 60 seconds. Each sample is stored in telemetry_samples and is visible in the selected session's history table. Manual refresh remains available.

## 4. Current limitations

- Native llama-bench raw output is saved, but its output is not yet normalized into a complete structured metrics table for all upstream versions.
- Server load testing supports concurrency and streaming TTFT but does not yet expose warm-up sequences, prompt corpora, inter-request delay, cancellation controls or latency comparison charts.
- Historical UI shows raw per-session telemetry snapshots; it is not yet a continuous chart dashboard.
- CPU/RAM telemetry is limited to fields available from the current /proc adapter. GPU telemetry depends on device/driver tooling and may remain unavailable.
- CSV export and full benchmark comparison suite authoring are not implemented.

## 5. Test coverage

The test suite includes local HTTP fixtures for concurrent requests, partial failure handling, streaming event parsing and TTFT, plus database persistence of benchmark snapshots and telemetry samples. Hardware-dependent GPU tests remain opt-in.
