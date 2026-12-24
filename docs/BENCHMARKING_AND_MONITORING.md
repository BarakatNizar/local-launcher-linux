# Benchmarking and monitoring

## 1. Separate benchmark engines

The application has two benchmark classes. Their results must never be treated as directly interchangeable.

### A. Native llama-bench

Use the benchmark executable resolved by the selected runtime adapter.

Capabilities include prompt-processing and generation scenarios, repeated measurements, context depth, parameter combinations, and structured output formats. Exact flags/output schema must be discovered from the pinned executable.

Capture:
- raw stdout/stderr and raw structured output;
- executable/runtime ID and source commit;
- model and asset fingerprint;
- backend/device information;
- complete benchmark arguments;
- warm-up/repetition settings;
- each individual result where emitted;
- average and standard deviation;
- wall-clock start/end and exit code.

Native llama-bench documentation notes that tokenization and sampling time are not part of its measurements. Label these metrics accordingly.

### B. Application-level server benchmark

This sends controlled requests to a managed llama-server instance and measures end-to-end behavior.

Configurable test definition:
- prompt corpus or generated prompt sizes;
- target input token range;
- output token limit;
- request count;
- concurrency level;
- warm-up request count;
- streaming/non-streaming;
- inter-request delay;
- request timeout;
- stop conditions;
- sampling/default request configuration.

Collect when measurable:
- time to first token (TTFT);
- total request latency;
- prompt tokens processed;
- generated tokens;
- generation tokens/second;
- prompt-processing throughput when exposed;
- requests/second;
- concurrency;
- HTTP status/error class;
- timeout count;
- latency percentiles;
- CPU and memory samples;
- GPU metrics when available.

For streaming requests, define TTFT as time from request dispatch to first received generated-content event. Define total latency from dispatch to response completion. Record measurement method and clock source.

Do not compare streaming and non-streaming tests as equivalent without labeling the difference.

## 2. Benchmark reproducibility

Each run must retain immutable snapshots:
- model identity and asset fingerprint;
- runtime source commit and build variant;
- executable identity;
- complete effective configuration;
- benchmark suite and case definitions;
- request payload or prompt-corpus reference and privacy policy;
- CPU model/features;
- RAM;
- GPU/device/driver information;
- OS/kernel;
- relevant background-load notes;
- start/end and duration;
- application version.

Benchmark result comparisons should disclose any differences in model, runtime commit, backend, device, prompt lengths, output lengths, context, or concurrency.

## 3. Statistics

Store raw samples where available. Derived summaries may include:
- count;
- mean;
- median;
- standard deviation;
- min/max;
- p50/p90/p95/p99 for request latency;
- throughput mean and variance.

Do not derive percentile claims from aggregated averages. If raw samples are unavailable, mark which summaries cannot be calculated.

## 4. Monitoring sources

### Server
Use only endpoints confirmed by the runtime adapter/server capability snapshot:
- readiness/health;
- slot state;
- Prometheus-compatible metrics when enabled;
- server properties where exposed and authorized.

### Operating system
Collect process CPU, RSS/memory, uptime, threads, and exit state using Linux process telemetry.

### Vulkan
GPU telemetry is optional and hardware/driver dependent. Report a metric only if a reliable source is available. Use an explicit unavailable state rather than zero.

## 5. Sampling and retention

- Configure monitoring interval.
- Store timestamps in UTC.
- Avoid excessive database writes.
- Batch telemetry inserts.
- Support retention by age and sampling density.
- Never delete execution events or benchmark results through telemetry cleanup.
- Make retention changes visible to the user.

## 6. Benchmark UX

Benchmark Lab must support:
- create/edit/duplicate suites;
- select native or server benchmark;
- choose runtime/model/profile;
- run and cancel;
- show progress and logs;
- inspect individual samples;
- compare selected historical runs;
- chart throughput and latency;
- export raw and normalized data to CSV/JSON;
- explain comparability warnings.

## 7. Required tests

Test parser fixtures for output formats, missing fields, malformed records, failed runs, partial output, repeated test aggregation, unit normalization, streaming timing, concurrency, timeout, cancelled benchmark, unavailable GPU telemetry, and comparison warnings.
