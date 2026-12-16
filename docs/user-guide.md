> This guide covers the source-only phases 1–5. Continue with the [Engineering guide](engineering.md) after current phase 5 approvals.

# User guide

Follow this guide to build a source conceptual model from your own data. Each phase ends with checks, review, and approval before the next phase begins. For a working example without real data, start with the [README quick start](../README.md#quick-start).

## 1. Install and choose a private workspace

Install Python 3.10 or later, create a virtual environment, and install from the repository root:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
sfdm --help
```

On Windows PowerShell, use `.venv\Scripts\Activate.ps1` instead. Double-quoted JSON shell arguments may require PowerShell-specific escaping; using an empty context `{}` or a local script is an alternative.

`python -m source_first` is equivalent to `sfdm`. Place the `-w` or `--workspace` argument before the command. Use one local writer at a time; the workspace is not a multi-user server.

### Create a workspace

```bash
sfdm -w workspace-private init
```

The workspace is separate from the framework source code:

```text
workspace-private/
  plan.json
  manifest.jsonl
  attempts.jsonl
  raw/<capture-id>.body
  artifacts/{profile,entities,relationships,model}.json
  gates/phase-N.json
  reviews/phase-N.json
  approvals/phase-N.json
```

### Configure the plan

The plan initially has no declared resources. Edit it before collecting. Start with the [example plan](../examples/plan.template.json), or inspect the contract with `sfdm schema plan`.

Declare every resource in scope, even if it is not relevant to a future application. The framework does not make persistence decisions. Numeric sample targets are operator-defined, not proof of representative sampling. Do not put credentials or sensitive identifiers in locator or context strings.

`review_mode` is either `llm-assisted` (default; imported review required each phase) or `human-only` (human takes responsibility for all semantic criteria). Both require named human approval. Choose the mode before discovery; changing the plan invalidates approvals.

## 2. Phase 1 — Discovery and collection

**Goal:** Build a representative collection of source records with enough evidence to assess coverage.

### Import source records

Capture original exports, not documentation examples or model-generated samples. Include request identity/parameters in `--context`, set the **actual** acquisition time if importing older data, and use a sanitized locator. For example (all paths, dates and identifiers below are placeholders):

```bash
sfdm -w workspace-private capture-file discovery.json \
  --resource records --format json --locator 'records export' \
  --context '{"partition":"A"}' --observation-group batch-1 \
  --acquired-at 2026-01-01T12:00:00Z
sfdm -w workspace-private capture-file repeat.json \
  --resource records --format json --locator 'records export' \
  --context '{"partition":"A"}' --observation-group batch-2 \
  --cohort repeat --acquired-at 2026-01-02T12:00:00Z
sfdm -w workspace-private capture-file holdout.json \
  --resource records --format json --locator 'records export' \
  --context '{"partition":"B"}' --observation-group batch-3 \
  --cohort holdout --acquired-at 2026-01-03T12:00:00Z
```

Use `--format csv` or `--format ndjson` for those exports. Actual bytes are retained in all supported formats.

A local import without `--acquired-at` records import time, not proven source extraction time, and cannot count as a temporal repeat. Repeat captures must have the same resource, locator and request context, with a later known acquisition timestamp; `observation_group` is a separate operator-supplied comparison group that can vary between repeats.

Select holdouts independently, record selection rules and keep their contents away from the author until validation. Byte-distinctness is only a minimal automated independence check.

### Capture a public API response

For a public HTTPS endpoint you may use a one-shot GET:

```bash
sfdm -w workspace-private capture-http https://example.invalid/records --resource records --locator 'public records endpoint'
```

Substitute an authorized real endpoint; example.invalid is deliberately non-resolving. See [adapters](adapters.md) for constraints. A complete HTTP error body is retained but excluded from profiling. Network/oversize/incomplete transfers record a sanitized attempt without a body.

Record external acquisition failures separately:

```bash
sfdm -w workspace-private record-failure --resource records --locator 'records export' --category timeout
```

### Check coverage

Review the gate:

```bash
sfdm -w workspace-private gate 1
```

It writes `gates/phase-1.json`. Integrity, required baseline per declared resource, valid repeat context and correct exception identifiers are hard checks. Sample shortfalls and errors can be accepted via `plan.json` coverage exceptions, with a specific failing `check_id`, reason and residual risk. Example:

```json
{"check_id":"records:repeat","reason":"A second historical export is not yet available","risk":"Identity stability cannot be assessed from the current corpus"}
```

Do not remove resources or relabel cohorts just to pass a gate. Exceptions only apply to listed waivable shortfalls, must correspond to an actual failing check, and require substantive human review.

Phase 5 still requires at least one usable, byte-distinct holdout; collect it before phase 1 approval when practical.

New captures or changed plans invalidate downstream approvals and require re-review. A source that exposes only a static file may need a documented repeat exception; don't create fabricated temporal evidence.

### Review and approval pattern (repeat for phases 1–5)

In `llm-assisted` mode, a full `gate N` initially blocks until the semantic review is supplied. When objective checks pass, export a packet:

```bash
sfdm -w workspace-private review-packet 1 --out workspace-private/review-packet-1.json
sfdm schema review
```

Give a separate evaluator the packet, exact review contract, and only authorized, relevant evidence excerpts. Do not share holdout bodies before phase 5 or send confidential data to an unapproved service. The packet includes its phase-specific rubric. Ask the evaluator to return valid JSON, save it as `review-1.json` in private storage, and import it:

```bash
sfdm -w workspace-private import-review 1 review-1.json
sfdm -w workspace-private gate 1
sfdm -w workspace-private approve 1 --reviewer 'actual-reviewer' --note 'Specific assessment of evidence, sampling and residual risks'
```

Use the relevant phase number each time.

#### Human-only review

In `human-only` mode skip packet/import; a human must review the same rubric, inspect source evidence and record a substantive note. `ready` means machine checks and required review status allow human approval; it does not mean approved. For phases 3–5 the human reviewer string must differ from the artifact author. This is a local attestation, not authentication; separate actual people when practical.

#### Check your progress

Run `sfdm -w workspace-private status` to check current approvals. Exit `0` for successful CLI execution; `2` for a blocked gate or invalid operation. Saved reports are informational; the CLI recomputes current evidence and upstream approvals before advancing.

## 3. Phase 2 — Structural profiling

**Goal:** Measure the structures and values without assuming which concepts are entities.

After approval 1:

```bash
sfdm -w workspace-private profile
sfdm -w workspace-private gate 2
```

Read `artifacts/profile.json`. The profile uses only discovery and repeat cohorts. Each observed path has an opaque `id`, `resource`, pattern, occurrence/type counts, scalar distinct count, null/empty counts, ranges/length bounds, array duplicate count, key-set frequencies, parent-object denominator and sample evidence references.

Missingness applies only to a fixed key within observed parent objects; absent parent structures are not counted in that denominator. Counts are per structural occurrence, not assumed entity counts. Raw evidence retains actual keys, array order and numeric lexemes. No scalar value lists are emitted; numeric extrema and key names may still disclose sensitive data.

### Read structural paths

Patterns are typed structural paths, not JSON Pointer: root `""`, `/k:items/*/k:id` means a fixed object key `items`, any array position, and fixed key `id`. `k:` distinguishes literal keys named `*` or `@`. Escape `~` and `/` as `~0` and `~1`. An optional plan `map_paths` entry (e.g. `/k:lookup`) groups keys below an object as `/@`; this is an explicitly documented structural hypothesis, not proof those keys represent identifiers. Exact instance paths are retained as RFC 6901 JSON Pointers, for example `/items/0/id`.

### Inspect the underlying evidence

Inspect an observation locally:

```bash
sfdm -w workspace-private evidence CAPTURE_ID /items/0/id
```

Output is a Python diagnostic representation, not executable input or a JSON serialization; Decimal values retain exact precision.

The profiler recomputes all baseline metrics at gate time and rejects edited counts. It does not yet implement every advanced profiling dimension in the methodology (see [architecture](architecture.md)). Record extra analysis in private notes and have the reviewer evaluate whether evidence is adequate. Complete review and approval 2.

## 4. Phase 3 — Entity identification

**Goal:** Identify distinct concepts and test their identity, grain, and scope.

### Author the entity catalog

Create `artifacts/entities.json` using `sfdm schema entities` and the generated synthetic demo artifact as a structural reference. Each candidate contains definition, grain, identity scope, confidence, classification, candidate keys, evidence, alternatives, counterexamples and unresolved questions. Classify each profiled path exactly once, linking to a concept or marking unresolved. Do not assume the endpoint or field name is an entity.

### Test a candidate key

A key test is a JSON object such as:

```json
{
  "id": "observed-id",
  "selector": {"resource": "records", "pattern": "/*"},
  "fields": ["/id"],
  "scope": ["$capture"]
}
```

Save it as `key-hypothesis.json` in private storage and run:

```bash
sfdm -w workspace-private test-key key-hypothesis.json
```

A selector addresses one structural occurrence pattern. `fields` are relative JSON Pointers from each selected value; `""` addresses the scalar itself.

Scope is prepended to the typed key: `$capture` for local uniqueness, `$observation` for explicitly supplied observation group, `$cohort` for cohort, otherwise an exact context key name. An empty scope is a deliberate global comparison across sampled occurrences, not a global identity guarantee.

Null, absent and container-valued components are unusable; an empty string or zero is a real value and must be interpreted by the reviewer. Multiple key components are allowed. Repeated representations within a scope count as collisions; choose scope explicitly and do not silently deduplicate.

The current implementation requires a tested observed unique candidate key for `supported` entity confidence; conceptual entities without that evidence may remain provisional or unresolved. Supported does not mean universally established.

Run `gate 3`, inspect key metrics and resolve evidence discrepancies; complete review and approval 3. A model may be authored manually or with an external assistant using only the permitted source artifacts. Automated semantic inference is not included.

## 5. Phase 4 — Relationship identification

**Goal:** Test how concepts are associated and measure the relationships observed in the sample.

### Author the relationship catalog

Create `artifacts/relationships.json` using `sfdm schema relationships`. Define each candidate relationship's two participating roles, selectors, relative field pointers, scope, meaning, optionality, identity dependency, temporal interpretation, alternatives, evidence and confidence. In this version `permitted_cardinality` must be `unknown` because samples cannot establish permitted bounds.

Each side's field and scope arity must match the other. Comparison is position-by-position and type-sensitive. Use shared `$observation` or compatible explicit context values for cross-resource comparisons; `$capture` cannot join different resources. Do not compare all snapshots as though they occurred together.

### Test a proposed relationship

Save a single candidate object as `relationship-hypothesis.json` and run:

```bash
sfdm -w workspace-private test-relationship relationship-hypothesis.json
```

The gate recomputes both directions: record count, unusable/missing keys, matched/unmatched records, records with multiple matches, min/max matches per usable record and distribution.

The results measure occurrence-level correspondence, not proven business relationships. Missing and ambiguous references need interpretation; matching values can be coincidental.

Binary comparisons are implemented; recursive, n-ary, association-lifecycle and cross-representation hypotheses require explicit manual review or provisional/unresolved representation. `supported` relationship confidence requires supported participants and positive observed matches in both directions. Complete review and approval 4.

## 6. Phase 5 — Conceptual model and independent validation

**Goal:** Reconcile the model with the source evidence and validate it against previously reserved samples.

### Author the model

Only after phase 4 approval may the CLI expose holdout evidence (`evidence CAPTURE_ID /path --holdout`). Create `artifacts/model.json` with `sfdm schema model`. Include every catalog ID, discovery path coverage with a specific disposition, a reconstruction/information-preservation review, unresolved questions, and initially empty `holdout_dispositions`.

Run:

```bash
sfdm -w workspace-private gate 5
```

### Review holdout findings

The report compares byte-distinct holdout captures against discovery/repeat profiles, flags missing resource coverage, novel paths/types/absence, previously observed paths not seen, failed observed-key tests, new unmatched or missing records, and expanded observed match ranges. Inspect `details.holdout.issues`.

Address each finding: revise earlier hypotheses and collect fresh validation samples where practical, or add a specific reason keyed by the exact issue ID in `holdout_dispositions`. If a contradiction remains, mark the relevant conclusions provisional/unresolved and revisit the earlier gates.

A disposition is a recorded residual risk, not a machine proof that the model is correct. Unaddressed and stale dispositions block. Holdout evidence must not be used to silently tune discovery claims. Human and external reviewer must assess genuine independence and information preservation; the toolkit is not a formal reconstruction proof.

### Approve and export the diagram

Complete semantic review and approval 5, then:

```bash
sfdm -w workspace-private diagram --out workspace-private/artifacts/conceptual.dot
sfdm -w workspace-private status
```

Optionally use Graphviz: `dot -Tsvg workspace-private/artifacts/conceptual.dot -o conceptual.svg`. The diagram labels observed ranges and confidence, not permitted cardinality. Preserve the approved plan, evidence, catalogs, gate reports, reviews, approvals and version in private storage. Introduce application requirements and target architecture only in the subsequent logical and physical schema design phase.

## 7. Updating the source

Any change in capture manifest, failure log, sampling plan, artifacts, rubrics, implementation or upstream approval fingerprints invalidates affected approvals. Re-run deterministic analysis, obtain new semantic reviews, and re-approve in order. Use a new workspace for a new source version or holdout cycle when practical. This conservative policy avoids silently approving old evidence against a changed source; it is not designed for continuously running pipelines.
