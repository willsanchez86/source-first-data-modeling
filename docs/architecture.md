> **Engineering extension:** This document describes the original source-discovery core. For the added integration, dependency discovery, normalization, MySQL and delivery modules, see [Engineering guide](engineering.md). Any old statements excluding schema generation refer to phases 1–5, not the new command group.

# Architecture and implementation boundaries

SFDM keeps collection, analysis, modeling, and approval separate. The source and target database are not dependencies of the core package.

## Components

| Module | Responsibility |
|---|---|
| `source_first.evidence` | Local append-only-by-convention capture storage, formats, byte hashes, manifest, access failures, schema validation and evidence lookup |
| `source_first.analysis` | Structural paths, deterministic profiling, candidate-key and scoped two-sided relationship tests |
| `source_first.gates` | Phase contracts, recomputation, coverage checks, source references, holdout comparison, review and approval binding |
| `source_first.cli` | Explicit operator commands and conceptual DOT export |
| `contracts/` and `prompts/` inside package | Versioned JSON Schema Draft 2020-12 contracts and phase rubrics |
| `evaluations/` | Offline reviewer challenge fixtures/scoring, not a live model service |

The domain source and target database are not dependencies of core code. Capture adapters supply bytes, source locator, parameter context, known time, format and cohort. Analysis uses decoded logical records while raw bytes remain available. Catalogs are authored by a human or an external model and independently reviewed; no model-generated facts are inserted into the profiler. No normalized SQL, canonical identities or target mappings are generated.

## Gate behavior

### What each gate checks

| Phase | Checks |
| --- | --- |
| 1. Collection | Usable discovery body per resource, byte hashes, parser metadata, valid cohorts and repeat scopes, raw-file reconciliation, and plan-based coverage |
| 2. Profiling | Recompute the deterministic profile |
| 3. Entities | Classification coverage, valid references, and tested candidate keys for supported concepts |
| 4. Relationships | Participant references and recomputed typed join evidence in both directions |
| 5. Model | Catalog and path coverage, byte-distinct holdout tests, and explicit dispositions for discrepancies |

Coverage shortfalls or acquisition errors may have explicit plan exceptions; source integrity cannot be waived. Human reviewers assess the substantive accuracy of assertions and exceptions. Many semantic constraints cannot be mechanically verified.

### How approvals stay current

Each gate calculates a subject SHA-256 from canonical JSON serialization of current plan, manifests, failure log, all applicable artifacts and computed observations, phase/rubric and package implementation fingerprints, and the prior approval record. The imported semantic review must match subject and rubric hashes. The gate fingerprint also incorporates the review (or explicit human-only mode). A human approval records that fingerprint, reviewer, time and note.

Upstream checks are recomputed recursively; previous saved reports are not trusted. New evidence or changes invalidate the current approval chain.

Fingerprints are content bindings, **not cryptographic signatures, source authentication or protection against a malicious workspace owner**. JSON formatting-only edits need not change semantic fingerprints. SHA-256 confirms captured-byte integrity against the manifest; it does not certify that an operator supplied a real source response.

### Evidence and holdout isolation

The plan and manifests may include private metadata; packets include artifact contents and source metadata, but not whole raw bodies automatically.

Phase 1 verifies holdout bytes and parser status without exposing its content to authors. Phase 2–4 profiling/tests and ordinary evidence lookup exclude holdout data; reserved cohorts are not physically encrypted or inaccessible to a person with filesystem access. A separate custodian is recommended for stronger holdout separation.

## Contracts and extensions

All runtime contracts live under `src/source_first/contracts/`; access them using `sfdm schema NAME`. They reject unknown properties for catalog/manifest structures. Profile output is recomputed, not accepted solely by schema.

JSON Schema validates structural requirements, not semantic truth. `confidence` uses `supported`, `provisional`, `unresolved` and `contradicted`; `supported` means evidence supports the hypothesis within the sample, not a guarantee. Catalog notes, alternatives, counterexamples and unresolved questions are intentionally explicit. Phase 5 output uses conceptual names and references, not physical data types or table keys.

## Current limitations

### Collection and scale

Source enumeration, pagination, access authorization, representative sampling, rate-limit policies and semantic adequacy are operator/adapter responsibilities. Capture input is bounded to 32 MiB per body; the engine loads data into memory and rescans it. No streaming profiler, large-scale benchmarks, locking, automatic retries or managed encrypted store.

### Profiling

Baseline profiling covers observed structural paths, type/count/distribution summaries and exact typed scalar distinctness, not full value distributions, regex pattern inference, pairwise cross-resource overlap mining, automated dynamic-key detection, full temporal drift analysis or exhaustive co-occurrence tests. Fixed key absence uses immediate parent-object denominators. CSV headers of a header-only export are preserved in raw evidence but not emitted as observed row fields. NDJSON and CSV pointers address parsed row indexes, not original line numbers. Numeric comparison intentionally distinguishes integer, decimal, string and boolean representations; numeric lexemes remain in raw data. Duplicate JSON members and malformed CSV are preserved as invalid evidence rather than silently collapsed.

### Modeling

Key and relationship tests operate on explicit selectors and typed scalar composite values. No automated candidate mining, fuzzy identity matching, functional-dependency discovery, universal cardinality inference, automatic n-ary association tests or temporal lifecycle reasoning. Complex or unsupported hypotheses must remain provisional/unresolved and receive human review. Absence of a deterministic failure does not prove completeness.

### Holdout validation

Holdout checks detect selected structural/key/matching/multiplicity changes; they are not an exhaustive model validation, semantic reconstruction proof, statistical representativeness guarantee or privacy boundary. Byte-distinctness does not prove independent underlying records.

### Semantic review

External LLM execution is not bundled; operator controls model/data sharing and imports result JSON. Rubrics and eight synthetic cases are uncalibrated and have not been run against a live model. No autonomous approvals or verified reviewer identity. Do not rely on this tool as a security or compliance certification.

The methodology applies to more source interfaces and modeling situations than the current implementation supports. Treat the specification as the intended process and this implementation as an extensible starting point, not as complete automation of the specification.
