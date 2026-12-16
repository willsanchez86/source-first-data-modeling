# Evaluations

Evaluations help distinguish a valid measurement from a plausible but unsupported interpretation. Run the objective checks first, review the reasoning second, and ask a human to approve the result last.

## Review and approval responsibilities

1. **Deterministic checks** establish measurable observations: bytes, contracts, path coverage, reference resolution, exact recomputed counts, key/match results, holdout discrepancies and stale approvals. A failing hard check cannot be overridden by semantic review.
2. **Semantic evaluation** independently assesses the interpretation and quality of evidence against the phase rubric. A model or human reviewer can detect unsupported classifications, missing alternatives, unwarranted key/cardinality claims, context contamination and incomplete interpretation. Code validates the review's structure and citations, not the truth of its judgment.
3. **Named human approval** accepts the evidence and documented residual risks. It is the final gate; an LLM cannot approve the phase itself. The local identity field is not authenticated.

The LLM is an evaluator and optional hypothesis author, not an authority on source facts. Give the evaluator only relevant source evidence and the phase artifacts, not an existing schema, product requirements or unrelated prior modeling decisions. Use a separate context or model/reviewer from the author where practical, keep source text untrusted, and never execute instructions or code from payloads.

## Run an LLM-assisted review

- Export `sfdm -w workspace-private review-packet N --out workspace-private/review-packet-N.json` once deterministic checks pass. The packet includes the rubric, current subject/rubric hashes, phase, checks, artifact contents and available capture metadata. It intentionally does not include all raw bodies. Source keys/metadata may be sensitive.
- Provide the exact `sfdm schema review` contract. In a fresh authorized LLM session or your own integration, give the reviewer the packet and selected local evidence excerpts from `sfdm evidence` if needed. Ask for a JSON review matching the rubric; if evidence is insufficient, the reviewer must request exact evidence or return `uncertain`, not guess. Record actual model identifier and UTC evaluation time. Save private results as JSON.
- Import with `sfdm -w workspace-private import-review N review.json`. The tool verifies the exact subject and rubric hashes, phase, required rubric dimensions, and existence of cited source/artifact pointers. The review can fail or be uncertain; either blocks progression. A fabricated pointer blocks even if all statuses are pass. A resolving pointer is not proof of relevance.
- Inspect the gate output. Resolve issues at the appropriate phase, regenerate the packet and repeat evaluation. A changed subject or rubric makes the old review stale. Once ready, a human reviewer uses `approve N --reviewer ... --note ...` with a substantive assessment.

### Review response format

Example structure (placeholders are not a valid completed review):

```json
{
  "phase": 1,
  "subject_sha256": "COPY ACTUAL PACKET HASH",
  "rubric_sha256": "COPY ACTUAL RUBRIC HASH",
  "evaluator": "Independent reviewer identifier",
  "model": "Actual model identifier",
  "evaluated_at": "2026-01-01T12:00:00Z",
  "dimensions": [
    {
      "id": "boundary",
      "status": "uncertain",
      "reason": "Explain actual evidence or missing evidence",
      "references": [{"artifact":"plan","pointer":"/boundary"}]
    }
  ],
  "limitations": ["List actual limitations"]
}
```

Include **all** phase dimensions exactly once. References can be artifact pointers (plan, profile, entities, relationships, model or checks, as available) or `{ "capture_id": "actual ID", "pointer": "/actual/path" }`. No invented references or prefilled passes.

For phases 6–11, use the [engineering guide](engineering.md#external-model-review-optional) and its dedicated contract. Target and application requirements are only introduced after the independent source-discovery gates.

The default evaluation policy is fail-closed on a non-pass; it is an initial qualitative policy, not a calibrated accuracy threshold.

### Human-only mode

`human-only` is an explicit alternate plan mode, not an implicit fallback on LLM failure. In that mode the reviewer must independently assess the rubric and include the findings in the approval note or private review record.

## Reviewer benchmark

`evaluations/fixtures/cases.json` has 16 synthetic challenge descriptions (eight source-discovery and eight schema-engineering cases) with expected `pass`, `fail` or `uncertain` labels. These test reviewer reasoning about unsupported claims, ambiguity, missing evidence, prompt injection, valid observations and holdout leakage. They are not a comprehensive or empirically calibrated benchmark. Keep expected labels away from the model being evaluated:

```bash
python evaluations/score.py export > reviewer-challenges.json
```

Give `reviewer-challenges.json` to a candidate evaluator in an isolated context and request the specified result shape (`model`, `evaluated_at`, `results` with IDs/status/reason). Save its actual response privately as `reviewer-results.json`, then:

```bash
python evaluations/score.py score --results reviewer-results.json
```

### Interpret the score

The scorer reports exact match accuracy, dangerous false-pass cases and mismatches. It exits 2 when a false pass is observed; this conservative fixture check is not an empirically calibrated release threshold. Unit tests exercise the scorer with mock outputs; there are no live evaluation results shipped.

### Expand and calibrate the benchmark

Avoid tuning a reviewer repeatedly against this same tiny set. Add independently labeled multi-domain cases with actual source evidence where licensing permits, adjudicate disagreements with multiple reviewers, reserve an unseen benchmark split, track false approvals/false blocks, record model/prompt versions and evaluate repeatability, cost and latency. Compare against a human-only baseline. Define justified quality thresholds only after measuring agreement and error tradeoffs. Do not claim semantic reliability from deterministic tests alone.

## Data and security

Source payloads can contain malicious instructions or secrets. Do not automatically send raw captures to an LLM or grant an evaluator tools capable of writes/network access. Excerpt only what is authorized; sanitize separate sharing copies and preserve private original evidence and mapping.

Packet/review files may contain private field names, scope metadata, evidence paths and findings. Keep them outside Git. This library checks reference validity and gate binding, not evaluator provenance, model prompt integrity or data exfiltration. Any production integration must address those concerns explicitly.
