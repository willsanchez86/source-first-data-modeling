# Source adapters and acquisition

Use an existing export, capture a public endpoint, or write a source-specific collector. Every route into the framework must preserve the evidence and its provenance.

## Supported input adapters

| Source interface | Current approach |
|---|---|
| Local JSON | `capture-file --format json` preserves exact original bytes |
| CSV | `capture-file --format csv`; UTF-8/BOM, comma delimiter, unique header names and equal row widths; all field values remain strings |
| NDJSON | `capture-file --format ndjson`; UTF-8/BOM, one JSON value per nonblank line; logical array for profiling |
| Public HTTPS GET | `capture-http`; explicit operator URL, no automatic redirects, 30-second HTTP socket timeout, 32 MiB limit, safe selected headers, sanitized failure records |
| REST pagination / authenticated APIs / GraphQL | Source-specific authorized collector, export exact bodies separately, then import each with request context |
| Database extracts / event streams / other formats | Read-only external adapter exporting supported formats, with original source snapshot/offset/encoding information recorded in context and plan; semantic export transformations must be disclosed |

Do not convert data simply to satisfy the toolkit if that destroys information or changes its meaning. Keep original records in separate private evidence storage when exporting from unsupported formats, document provenance and conversion, and mark unresolved observations. Direct adapters for additional formats are future work.

## Adapter contract

An adapter enumerates accessible resources and acquisition prerequisites without defining entities. It captures exact bytes and invokes the CLI `capture-file` for each response or calls `source_first.evidence.store()` from a local Python adapter. This Python interface may change in future releases. The source resource must already be declared in the plan.

For every capture, supply:

- Resource ID and original body bytes.
- Parser format and cohort.
- Sanitized locator and request context.
- Actual acquisition time, if known.
- Optional observation group and status/HTTP status.

Store header data only if nonsecret. Log transport failures with `record-failure`, never pass a partial or fabricated body as a successful capture. Record pagination tokens or source version/offsets only when safe; do not log tokens that grant access. Keep the manifest and raw bodies together. Avoid direct edits to generated manifests.

### Example: import an API response from Python

For an already downloaded response:

```python
from pathlib import Path
from source_first.evidence import store

workspace = Path('workspace-private')
response_bytes = Path('original-response.json').read_bytes()
store(workspace, 'records', response_bytes, 'json', 'discovery',
      {'partition': 'A', 'page': 1}, 'authorized source export',
      acquired_at='2026-01-01T12:00:00Z', observation_group='batch-1')
```

Use actual source values and timestamp; the values above are illustrative. The existing export's provenance is an operator attestation.

### Live requests and failures

For live capture, enforce provider terms, authorization, rate limits, retry/backoff, timeouts and record completeness. The built-in GET is one-shot by design; it does not schedule or automatically retry (including 429). Review response status and Retry-After before further requests.

It is not a crawler or SSRF-safe service; never expose it to untrusted remote URLs. No authentication is implemented for the built-in GET. Do not pass secrets via URL, command history, request context or locator. Transport errors record only a sanitized category, not credentials or a claimed HTTP body.

## Choosing scopes and cohorts

Record request context (stable parameters) separately from observation group (comparison batch/time). Align groups only where source evidence and acquisition timing justify comparing records. Repeated identical parameters with known later acquisition time support temporal observation; distinct parameter values alone do not establish longitudinal data. Use separate cohorts for discovery, repeats and holdouts. A data custodian should independently select and protect holdout records from the model author. The built-in gate verifies minimal evidence requirements but cannot verify independence or adequacy on its own.
