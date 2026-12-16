# Requirements traceability matrix

**Applies to:** SFDM package v0.2.0 and [consolidated specification revision 0.2](framework-specification.md).

This matrix is the audit index connecting the design target to the implementation, gate/rule, and strongest available test evidence. It covers the specification's acceptance requirements by related capability, not a mechanically generated one-to-one checklist of every sentence or a certification of the database. Requirements grouped in one row must all be considered when extending the implementation. The consolidated specification remains authoritative for functional requirements; this matrix is authoritative only for the documented implementation status, which must be updated as the code and evidence change.

## How to read the matrix

**Implementation status:**

| Status | Meaning |
|---|---|
| Implemented | A code path supports the named requirement within the stated scope. |
| Partial | An executable subset exists; see the explicit gap. |
| Operator | Documented human/operational responsibility; not automatically established by code. |
| Planned | Required by the specification, not implemented in this release. |

Test evidence is independent of implementation status. A named **offline** test passed in the included synthetic regression suite; it establishes only the assertions in that test. A **demo** is a scripted synthetic end-to-end workflow, not an independent human review. **CI not run** means a runnable real-MySQL CI scenario exists but no successful execution is asserted. **No dedicated test** means the requirement has implementation inspection or indirect demo coverage at most. **Not applicable** is used for operator practices that cannot be established by the code suite. A requirement can be implemented but not yet verified in its intended environment.

The IDs below are stable documentation identifiers. They are not executed rule IDs or runtime gate states. The executable engineering registry uses the separate INT, FD, NF, MYSQL and REL identifiers in [rules.json](../src/source_first/engineering/rules.json). Source checks and the rest of the implementation are Python checks; not every specification requirement has a per-rule runtime result yet.

### Evidence key

| Reference | Location |
|---|---|
| S: source implementation | [evidence.py](../src/source_first/evidence.py), [analysis.py](../src/source_first/analysis.py), [gates.py](../src/source_first/gates.py), [cli.py](../src/source_first/cli.py) |
| E: engineering implementation | [model.py](../src/source_first/engineering/model.py), [relational.py](../src/source_first/engineering/relational.py), [mysql.py](../src/source_first/engineering/mysql.py), [workflow.py](../src/source_first/engineering/workflow.py), [export.py](../src/source_first/engineering/export.py) |
| T-S: offline source tests | [tests/test_framework.py](../tests/test_framework.py); names below refer to methods in this file |
| T-E: offline engineering tests | [tests/test_engineering.py](../tests/test_engineering.py); names below refer to methods in this file |
| D-S / D-E: synthetic examples | [run_demo.py](../examples/run_demo.py) / [run_engineering_demo.py](../examples/run_engineering_demo.py) |
| CI: hosted jobs | [ci.yml](../.github/workflows/ci.yml); greenfield and brownfield verification scenarios, not run as part of this delivery |
| Contracts and evaluation | [JSON Schema files](../src/source_first/contracts/); [reviewer fixtures](../evaluations/fixtures/cases.json), [scorer](../evaluations/score.py) and [source rubrics](../src/source_first/prompts/) |

For exact observed results and environment, see [verification.md](verification.md). A source/model-specific run still needs its own gate results and approvals.

## Governance and evidence boundary

Specification: [§2 architecture and evidence boundary](framework-specification.md#2-architecture-and-evidence-boundary), [§3 governance and phase gates](framework-specification.md#3-governance-and-phase-gates), [§11 approval bindings](framework-specification.md#approval-bindings-and-versioning).

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| GOV-01 | Keep source discovery independent of target schema, application requirements and other providers until phase 5 is approved. | Partial — S: source plan/catalog contracts and `gates.phase_checks`; E: `model.source_inputs`, integration intake at phase 6. | D-S/D-E; source-first judgment is also operator policy. The code cannot detect undisclosed external influences in human-authored semantics. |
| GOV-02 | Recompute deterministic results and prohibit progression on failed hard checks. | Implemented — S: `gates.assess`, `is_approved`, CLI prerequisites; E: `workflow.assess`, `require`, `approval`. Gates 1–11. | T-S `test_upstream_approval_and_profile_tamper`; T-E `test_greenfield_end_to_end_and_staleness`. Live-server path still requires execution. |
| GOV-03 | Bind evidence, artifacts, current rules/code, approval and review fingerprints; invalidate affected downstream approvals after changes. | Implemented within current artifact formats — S/E: gate hashes and recursive approval checks. | T-S `test_hash_tamper_blocks_and_invalidates`, `test_new_capture_invalidates_approval`; T-E `test_greenfield_end_to_end_and_staleness`. Local hashes are not signed or authenticated. |
| GOV-04 | Support human-only and independent human approval of model-assisted reviews; never let model output authorize progression. | Partial — S/E: review/approval contracts, source rubrics and `workflow.dimensions`/rubric hashes; author/reviewer checks. | T-S `test_llm_review_required_bound_and_fail_closed`, `test_holdout_exclusion_and_all_gates`; T-E self-approval assertion in `test_greenfield_end_to_end_and_staleness`. Engineering model-assisted review has no dedicated negative test; reviewer identity is an attestation, not authentication. |
| GOV-05 | Preserve versioned decisions, uncertainty, review rationale and iteration history; distinguish blocked, unverified, exception and approved states. | Partial — source and engineering gates/approval records, FD dispositions and normal-form results; current artifacts are revised in place. | D-S/D-E. Complete revision history, a unified workflow-state/result contract, signer authentication and authorized exception lifecycle are planned; the operator must retain historical workspaces. |
| GOV-06 | Keep sensitive workspaces, test clones and disclosures private; authorize collection and any external model access. | Operator — [security policy](../SECURITY.md), provenance and separate workspaces; no automatic LLM calls. | Not applicable as a verified access-control system. Raw store is not encrypted or a sandbox; authorization, redaction, retention and access controls remain operator duties. |

## Source discovery — phases 1–5

Specification: [§4 source discovery](framework-specification.md#4-source-discovery--phases-15); [source-only framework](framework.md).

### Phase 1 — Collection

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| SRC-01 | Enumerate resources, parameters, accessible scope, acquisition provenance and sampling/cohort coverage. | Partial — S: `plan`, `capture`, `attempt` contracts and `gates.source_checks` compare resource and cohort counts. | T-S `test_orphan_and_unknown_exception_block`, `test_repeat_import_time_is_not_temporal_evidence`. Operator identifies resource universe, representative scope, limits, temporal intervals and omissions. |
| SRC-02 | Preserve original bytes and hashes, parser status, exact numeric representation, structure and failed acquisitions. | Implemented for supported formats — S: `evidence.store`, `safe_raw`, `decode`, `record_failure`. Phase 1 integrity. | T-S `test_raw_bytes_and_exact_decimals`, `test_duplicate_json_keys_preserved_but_invalid`, `test_csv_and_ndjson`, `test_hash_tamper_blocks_and_invalidates`. Successful parse is not evidence of source completeness. |
| SRC-03 | Acquire read-only data via reusable source adapters with actual request context and safe acquisition behavior. | Partial — S: local JSON/NDJSON/CSV import and explicit public HTTPS GET via `http_capture`; no redirects and bounded body size. | T-S `test_http_capture_mock_no_redirect` (mocked only). Live/API authentication, pagination, rate-limit orchestration, database extracts, streams and automated retries need collectors or extensions. |
| SRC-04 | Use genuinely independent and repeat observations; preserve distinct discovery/holdout cohorts. | Partial — S: acquisition basis, observation groups, coverage and byte-distinct holdout checks. | T-S `test_repeat_import_time_is_not_temporal_evidence`, `test_holdout_exclusion_and_all_gates`. Byte distinction and timestamps do not prove sample independence or adequate scope. |

### Phases 2–3 — Profiling and entities

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| SRC-05 | Profile observed paths, types, null/absent/empty, exact distinctness, parent counts and array duplicates without imposing entities. | Implemented within baseline profiler — S: `analysis.walk`, `profile`, typed tokens. Phase 2 recomputation. | T-S `test_missing_null_empty_and_array_duplicates`, `test_map_keys_and_literal_wildcard_escape`, `test_upstream_approval_and_profile_tamper`. |
| SRC-06 | Identify structural variants, dynamic-key candidates, full distributions, patterns, cross-resource overlap, temporal change and exceptions. | Partial — S: structural paths and declared map paths; raw evidence persists. | T-S `test_map_keys_and_literal_wildcard_escape`. Automatic map inference, rich distributions, pairwise/co-occurrence analysis and temporal drift mining are missing. |
| SRC-07 | Catalog entities with grain, classification, scoped candidate identity, evidence, alternatives and uncertainty; cover every observed structure. | Implemented for authored catalogs — S: `entities` contract, `gates.phase_checks`. Phase 3. | T-S `test_unsupported_key_and_uncovered_path_block`, `test_holdout_evidence_cannot_be_used_in_discovery_catalog`. Semantic classification and grain are reviewed, not independently inferred. |
| SRC-08 | Test simple/composite/context-derived candidate keys, missingness, collision and stability; distinguish sample uniqueness from a universal key. | Partial — S: `analysis.key_value`, `key_test`, supported-key gate. | T-S `test_unsupported_key_and_uncovered_path_block`; D-S. Explicit hypotheses can be tested; automatic key mining, reuse/lifecycle inference and full temporal stability tests are not implemented. |

### Phases 4–5 — Relationships and conceptual validation

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| SRC-09 | Test explicit scoped associations in both directions, missing or ambiguous matches and observed multiplicity. | Implemented for supported binary tests — S: `analysis.relation_test`, `relationships` contract and phase 4. | T-S `test_holdout_exclusion_and_all_gates` checks six matched reading records; D-S. Semantic cardinality bounds require reviewer evidence, not inferred from sample counts. |
| SRC-10 | Investigate n-ary, recursive, temporal and associative concepts, role participation, attributes and false-match alternatives. | Partial — S: authored relationship catalog and binary test engine. | D-S. No general n-ary or lifecycle inference/test engine; operator must investigate unsupported patterns and record limitations. |
| SRC-11 | Consolidate conceptual model, reconcile source path coverage, preserve ambiguity and export conceptual ERD without target details. | Implemented for contract-supported artifacts — S: `model` contract, phase 5 and source CLI DOT export. | D-S. Conceptual diagram is not a physical schema or complete semantic representation guarantee. |
| SRC-12 | Validate independently on a usable reserved holdout, require explicit discrepancy dispositions and revisit evidence when model changes. | Partial — S: `gates.phase_checks` holdout recomputation and cohort/pointer isolation. | T-S `test_holdout_exclusion_and_all_gates`, `test_novel_holdout_requires_disposition`, `test_holdout_evidence_cannot_be_used_in_discovery_catalog`. No exhaustive raw-document reconstruction, sample adequacy proof, physically enforced holdout isolation or automatic fresh collection. |

## Integration and requirements — phase 6

Specification: [§5 integration and requirements modeling](framework-specification.md#5-integration-and-requirements-modeling--phase-6).

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| INT-01 | Accept one or more separately approved source models; greenfield/brownfield independent of source count; preserve original meaning. | Implemented for current manifests — E: `model.source_inputs`, `config`, `baseline`, `check_integration`; INT-001/gate 6. | T-E `test_combined_sources_and_requirement_fixtures` uses two declarations of a synthetic source workspace; does not establish real multi-domain compatibility. |
| INT-02 | Account for all source entities and paths with explicit dispositions; mapped paths must execute and unresolved mappings must block. | Implemented for supported operators — E: `model.check_integration`, `workflow.logical`; INT-001. | D-E; no dedicated exhaustive mapping-coverage negative test. Arbitrary transformations and some structural/escaped-pointer patterns are outside the projection subset. |
| INT-03 | Define application/operational concepts separately with origin, requirements-linked grain/keys and fixtures. | Implemented for declared requirements/candidates — E: `model.config`, `projections`; integration contract/INT-001. | T-E `test_combined_sources_and_requirement_fixtures`. Requirement truth, lifecycle, authority and ownership remain human-reviewed; fixtures are not production facts. |
| INT-04 | Snapshot actual target metadata read-only, scope permitted changes, and baseline relevant reference data. | Partial — E: `mysql.snapshot`, `model.baseline`, `check_integration`; target-snapshot contract/INT-002. | T-E `test_brownfield_additive_baseline_and_erd` uses authored metadata; live snapshot CI not run. Views, triggers, routines, events and cross-schema references block rather than being fully profiled; no broad baseline data/performance profiler. |
| INT-05 | Distinguish semantic entity mapping and record identity; match exact typed external keys unambiguously to existing records; block unresolved/ambiguous. | Partial — E: `model.lookup`, `mapped_row`, `check_integration`, `mysql.verify`; INT-002. | T-E `test_strict_types_and_identity` tests exact typing and ambiguity. Actual reference reconciliation CI not run. Only a single non-null unique match column; no composite/fuzzy search, manual review queue or alternative runtime quarantine. |
| INT-06 | Persist runtime crosswalk decisions, reviewer/history, correction and rerun policies; handle later/unresolved or ambiguous matches. | Planned — test-batch identity decision evidence is produced; persistent operational state is absent. | No dedicated test for runtime lifecycle; no claim of recurring synchronization. |
| INT-07 | Combine multiple sources with authority/precedence, history and reconciliation; preserve conflicting facts or reject them safely. | Partial — E: `model.projections`, `key_rows`; gate 7/8/9 checks. | T-E `test_combined_sources_and_requirement_fixtures`, `test_strict_types_and_identity`. Identical projected facts deduplicate; conflicting key facts block. No source-priority, update/removal, or history policies. |
| INT-08 | Declare workload, scope, expected volume, operations, retention and security requirements; review concept equivalence and target change impacts. | Partial / operator — integration contract requires scope/workload/requirements; `workflow.assess_single` exposes them in review. | D-E. Detailed operational policy, impact analysis and workload verification are not automated. Existing objects are read-only in this slice. |

## Logical modeling and dependency discovery — phase 7

Specification: [§6 logical modeling and dependency discovery](framework-specification.md#6-logical-modeling-and-dependency-discovery--phase-7).

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| DEP-01 | Reproducibly project source facts to candidate grains, domains, keys and reference constraints without accidental unapproved joins. | Partial — E: `model.config`, `mapped_row`, `projections`, `key_rows`; integration contract. | T-E `test_strict_types_and_identity`, `test_combined_sources_and_requirement_fixtures`; D-E. Supported selectors/context/constant/lookup only. Non-null scalar relational facts; no general ordered-array, arbitrary join or n-ary mapping engine. |
| DEP-02 | Deterministically discover exact and approximate FDs; measure removal fraction, comparable denominator, repeated group support, search scope and budget. | Implemented within bounded search — E: `relational.metrics`, `discover`, `model.discover_all`; FD-001. | T-E `test_approximate_discovery_and_triage` checks one error in 120 rows and test-budget failure. Not HyFD/Pyro or wide/global search; repeated rows are occurrence counts. |
| DEP-03 | Discover unique column combinations, eligible inclusion, multivalued and join dependencies; investigate independent/temporal support. | Partial — E: declared key testing and candidate-key computation from reviewed FD closure; declared FK checks. | T-E `test_transitive_decomposition`, `test_partial_and_bcnf`; no general UCC/inclusion/MVD/JD discovery or independent temporal support tests. |
| DEP-04 | Configure thresholds, search limits, collection budget and coverage before approval; block exhausted search and record the unexplored region. | Partial — E: `relational.DEFAULTS`, `discover`; `dependency_config` contract, hash binding; FD-001. | T-E `test_approximate_discovery_and_triage`. Width/test/time search enforced; collection rounds/time are recorded policy, not scheduled collection; operator sets request/row/byte limits. |
| DEP-05 | Automatically triage key-implied, sample-unique and weak candidates; preserve candidate IDs and reconcile every other emitted candidate. | Implemented for emitted categories — E: `relational.discover`, `model.decision_set`; FD-001. | T-E `test_approximate_discovery_and_triage`, `test_greenfield_end_to_end_and_staleness` (removed disposition blocks). Full equivalent/subsumed FD grouping/canonical implication chains and independent support evidence remain partial. |
| DEP-06 | Independently approve or reject each material candidate; verify reason/counterexample or requirement-backed assertion; checked batch membership must be exact. | Implemented for supported dispositions — E: `model.decision_set`, dependency-decisions contract; FD-001/002. | D-E scripted attestations; T-E missing disposition and stale decisions tests. No dedicated positive/negative counterexample or batch-membership regression for every branch; actual semantic review not verified. Approximate conflicts block approved rules, no automatic remediation. |
| DEP-07 | Resolve material uncertainty by more evidence or safe, independently reviewed non-reliance with counterfactual; block unresolved essentials. | Partial — E: `model.decision_set` checks fixture completeness, violating the uncertain FD, approved FDs/keys and closure; FD-002, NF-002. | Code inspection; no dedicated successful/failing non-reliance regression or live counterfactual execution. Additional collection is operator-run. This check is not a proof of every runtime operator's behavior under uncertainty. |

## Normalization and compliance — phase 8

Specification: [§7 normalization and compliance](framework-specification.md#7-normalization-and-compliance--phase-8).

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| NRM-01 | Compute closure, minimal cover and candidate keys from approved FDs, including projected/implied dependencies. | Implemented in bounded proof domain — E: `relational.closure`, `canonical_cover`, `candidate_keys`, `project`; NF-001/002. | T-E `test_transitive_decomposition`, `test_partial_and_bcnf`. Bound 10 attributes; not arbitrary wide relations. |
| NRM-02 | Enforce atomic relational domains and required 1NF/2NF/3NF; produce deterministic normalized relations. | Implemented for non-null typed scalar facts — E: `model.normalized`, `relational.form_report`, `synthesize`; NF-001. | T-E `test_partial_and_bcnf`, `test_transitive_decomposition`. Nullable facts, JSON variable domains and broad semantic 1NF distinctions require design/manual evidence. |
| NRM-03 | Assess BCNF with documented exception trade-off; do not mark 4NF/5NF passed if prerequisites fail or higher-form evidence is absent. | Partial — E: `relational.form_report`, `model.normalized`; NF-003. | T-E `test_partial_and_bcnf`, `test_transitive_decomposition`. BCNF exception reason required, not a complete mitigation/expiry/enforcement contract; no MVD/JD proof or general BCNF decomposition choice. 4NF/5NF not certified. |
| NRM-04 | Prove lossless decomposition and dependency preservation, not just observed successful reconstruction. | Implemented relative to approved FDs — E: `relational.chase_lossless`, `synthesize`, projected closure; NF-002. | T-E `test_transitive_decomposition` verifies expected parts and both proof outcomes. More gold tests of lossy/complex decompositions and independent proof audit remain needed. |
| NRM-05 | Reconstruct mapped facts with source lineage; account for ordered/repeated values, null/missing states and approved retained/excluded data. | Partial — E: `model.transform`, `workflow.logical`; NF-002 and gate 8. | D-E and T-E `test_greenfield_end_to_end_and_staleness`. Natural-join set reconstruction of projected facts on approved cohorts, not full raw-document round-trip or preservation of unmodeled ordering/multiplicity. |
| NRM-06 | Allow no new or worsened legacy violations using comparable baseline rule findings and affected dependencies. | Partial — E: `workflow.physical` baseline findings, `mysql.compare` unchanged metadata policy; MYSQL-002. | T-E `test_brownfield_additive_baseline_and_erd` tests changed engine detection; CI not run. Missing primary key/non-InnoDB findings only; no full rule-version-aware violation diff, legacy FD assessment, severity extent, or indirect-impact engine. |
| NRM-07 | Choose relational/dependent/JSON representation by semantics; approved deviations need rationale, risk, mitigation and reassessment. | Partial — E: unsupported facts and nullable columns block; retained/excluded source mappings and BCNF reasons allowed. | Code inspection; no JSON/dependent-key exception engine, general SQL/app enforcement or exception-expiry regression. No blanket JSON normalization claim. |

## Physical implementation — phase 9

Specification: [§8 physical design and transformation generation](framework-specification.md#8-physical-design-and-transformation-generation--phase-9). The specification's proposed MYSQL-* rule profile is broader than the implemented MYSQL-001/002/003 identifiers; the following rows map intent to those actual checks.

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| PHY-01 | Generate deterministic, versioned MySQL creation or scoped migration DDL; create-only safety, approved baseline, stable identifiers. | Implemented for new tables — E: `mysql.compile_model`, `ordered`, `model.ident`, `workflow.make_physical`; MYSQL-001. | T-E `test_greenfield_end_to_end_and_staleness`, `test_brownfield_additive_baseline_and_erd`. SELECT preflight executed in verifier, not a standalone migration preflight script. No ALTER, drop, backfill, cutover or cyclic DDL. |
| PHY-02 | Enforce primary and alternate keys, compatible ordered FKs, nullability, explicit update/delete semantics and domain constraints. | Partial — E: `model.normalized`, `mysql.compile_model`; MYSQL-001. | T-E `test_greenfield_end_to_end_and_staleness` checks generated FK; T-E `test_brownfield_additive_baseline_and_erd` checks legacy reference. Actual constraints need CI; RESTRICT only, Boolean checks only, no general domain/check/external enforcement engine. |
| PHY-03 | Select strict supported SQL types and meaningful names/settings; preserve exact precision and reject unsafe conversions. | Implemented for supported type subset — E: `model.sql_type`, `convert`, `ident`, `mysql.compile_model`; MYSQL-001. | T-E `test_strict_types_and_identity` catches scale loss; D-E. No general type inference, timezone conversion, collation variants, arbitrary defaults or full type-boundary tests. |
| PHY-04 | Generate constraint indexes, justify workload-driven additions, avoid redundant indexes and measure plans. | Partial — E: key/FK constraints create or require supporting indexes; compiler emits no speculative workload indexes. | D-E; no dedicated workload tests or EXPLAIN/duplicate-index optimizer. Workload entry is reviewed context only. |
| PHY-05 | Trace physical fields to source/requirement mapping and execute typed transformations with visible failure policy; test referential coverage of resulting batch. | Implemented in bounded fixture subset — E: `model.transform`, `workflow.logical`, `physical`, `make_physical`; INT-001/NF-002/MYSQL-001. | D-E and T-E `test_greenfield_end_to_end_and_staleness`. Native Python mapping execution, not general production transformation export; arbitrary shape conversions unsupported. |
| PHY-06 | Specify idempotent identities, transaction/reconciliation scopes, updates, removals, partial failure, stale input, retry strategy and ownership. | Partial — E: `mysql.load_batch` insert-or-confirm/rollback on conflict; verify fixture rows and repeat loading; MYSQL-003. | CI not run for real load repeat; no production sync, update/delete, stale/concurrent update tests or durable sync state. |
| PHY-07 | Supply deployment/recovery instructions, separate secrets and review change impacts; do not auto-deploy. | Partial / operator — E: compile only, `mysql.connect` loopback/write-name guard, explicit CLI confirmation; [engineering guide](engineering.md). | Code inspection; CI not run. No independent backup/restore or compensating migration, deployment scripts or security attestation. No production auto-deployment. |

## Actual database verification — phase 10

Specification: [§9 database verification](framework-specification.md#9-database-verification--phase-10).

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| VER-01 | Require an authorized disposable instance, exact version/expected baseline, strict settings, separately supplied credentials, masked/representative data. | Partial — E: `mysql.connect`, `verify`, engineering CLI confirmation; MYSQL-002. | CI not run. Loopback and name/confirmation guard; operator establishes disposability, least privilege, authorized masking, representative clone and correct server identity. Not an automated masking service. |
| VER-02 | Execute DDL and compare actual metadata against physical expectations and unchanged approved baseline. | Implemented for supported schema subset — E: `mysql.snapshot`, `compare`, `verify`; MYSQL-002. | T-E `test_brownfield_additive_baseline_and_erd` compares authored metadata; CI not run. New-table comparison covers implemented types, keys/FKs, collation, checks and required properties, not comprehensive server setting/index equivalence or all warnings. |
| VER-03 | On real MySQL, test duplicate primary/alternate keys, required nulls, FK rejection, enforced Boolean check and resulting row state; cover all applicable required tests. | Implemented for constructible negative fixtures — E: `mysql.verify`, `workflow.test_ids`; MYSQL-003. | CI not run. Narrow or compound domains may prevent safe negative mutation; verifier blocks. No broad optionality/domain/cascade/external-rule test engine. |
| VER-04 | Actually load mapped/transformed rows, repeat import and reconcile exact stored facts; match approved lookup evidence to real reference rows. | Implemented for insert-or-confirm fixture semantics — E: `mysql.verify`, `load_batch`, `canonical`; MYSQL-003. | CI not run. No independent second rebuild, production loader, update/delete, partial-source recovery or concurrency scenario. |
| VER-05 | Bind report to exact DDL, input batch, version, code and upstream approval; fail closed on absent/incomplete/stale verification. | Implemented — E: `workflow.verify`, `assess_single`, `test_ids`, `mysql.compare`; MYSQL-002/003. | T-E `test_greenfield_end_to_end_and_staleness` demonstrates phases 10–11 blocked without MySQL and phase 9 blocked on edited SQL. CI not run for a successfully populated report or stale report mutation. |
| VER-06 | Rehearse recovery and backfill, test migration effects on existing data and indirect dependents, test non-reliance in database, measure workload and independently rebuild. | Planned — no general recovery/workload/counterfactual runner; additive workflow is restricted. | No dedicated test. Existing metadata preservation and fixture load do not establish full legacy data behavior or operational resilience. |

## Schema finalization and delivery — phase 11

Specification: [§10 schema finalization and delivery](framework-specification.md#10-schema-finalization-and-delivery--phase-11).

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| REL-01 | Generate physical ERD from verified database metadata, with types/nullability, ordered FK columns, key marks and defensible participation. | Implemented for supported metadata snapshot — E: `export.dot`, `package`; REL-001. | T-E `test_brownfield_additive_baseline_and_erd` checks authored metadata DOT strings; live generation CI not run. Visual readability/composite distinction and app-enforced semantics are not fully automated. |
| REL-02 | Produce usable SVG, editable diagram, local searchable explorer and other advertised exporters; regenerate after drift. | Partial — E: `export.package`: DOT, Graphviz SVG, HTML table filter and deployed JSON. | CI not run. No DBML/Mermaid exporter, full interactive zoom editor, diagram visual-layout verifier or automatic live drift monitoring. |
| REL-03 | Deliver exact SQL, mapping/model/proof/verification metadata, install/recovery guidance and hash manifest; preserve limitations; phase-11 approval. | Partial — E: `export.package`, `check_package`, `workflow.assess_single`; REL-001/gate 11. | T-E phase 11 blocks without verification; successful complete package CI not run. The implemented private flat release folder differs from the richer standard delivery package; no standalone production transform runner or full deployment/backfill/recovery docs. |

## Contracts, rules and evaluation

Specification: [§11 machine-readable contracts and rule engine](framework-specification.md#11-machine-readable-contracts-and-rule-engine), [§12 evaluations and regression suite](framework-specification.md#12-llm-evaluations-and-regression-suite).

| ID | Requirement | Status; implementation / enforcement | Evidence; limitation |
|---|---|---|---|
| SYS-01 | Versioned artifact contracts, unique IDs/reference resolution, schema validation independent of semantic and relational checks. | Partial — 14 JSON Schema contracts, S: `evidence.validate`, S/E gate checks; recomputed generated artifacts. | Schema meta-validation and T-S/T-E regressions (see verification). Not every proposed artifact has independent schema, timestamp/producer/run metadata, stable migration contract or standardized finding result. |
| SYS-02 | Catalog rules with IDs, applicability, methods/authority, evidence, severity, waivability, version and result contract; baseline compares like with like. | Partial — 11 built-in engineering registry entries in `rules.json`, Python gate logic. | Code inspection and corresponding matrix tests. Not a generic rule plugin executor, comprehensive independent per-rule result contract or full comparable baseline diff. Documentation IDs here are not runtime IDs. |
| SYS-03 | Separate proposer/reviewer/approver, evidence-linked semantic rubrics and external model response validation; missed/fabricated/uncertain verdicts block. | Partial — source prompts, `gates.packet` and `assess`, engineering rubric dimensions and CLI import, review contracts. | T-S `test_llm_review_required_bound_and_fail_closed`; D-E human-only. Actual reviewer independence/identity not authenticated; no dedicated engineering external-review regression or live model execution. |
| SYS-04 | Benchmark known-answer semantic cases, score false passes, disagreement and limitations; compare actual human and LLM performance with held-out cases. | Partial — 16 synthetic reviewer cases and offline scoring. | T-S `test_benchmark_scorer` uses mock responses only. Actual model quality, held-out adjudication, cost, latency and human baseline not measured. |
| SYS-05 | Include positive/negative deterministic fixtures, contract tests, source and engineering demos, real MySQL greenfield/brownfield CI and maintenance. | Partial — 24 offline unit tests, D-S/D-E, configured CI matrix and two database scenarios. | Offline suite and phases 1–9 synthetic workflow passed. No hosted CI result asserted; test coverage gaps identified above; no blanket regression coverage claim. |
| SYS-06 | Generalize to unrelated actual domains and inputs; measure performance, security, usability and calibrated release thresholds. | Planned / operator — [release checklist and roadmap](release-checklist.md). | No independent real-source pilot, security audit or supported-scale benchmark measured. |

## Current release decisions and remaining risks

The matrix is intentionally not a pass-rate dashboard. Several groups are partial even though the supported pipeline is executable: they contain mandatory design target requirements outside the initial scope. The reported proof and gate statuses must be read with their limitations.

The critical next evidence is real MySQL greenfield and additive brownfield execution (VER-01 through VER-05 and REL-01 through REL-03), followed by independent source/target pilots (SYS-06). Broader synchronization, baseline-compliance comparison, higher-form proof and semantic calibration require separate implementation and validation work. See [release roadmap](release-checklist.md#implementation-roadmap) for sequencing.

## Maintenance procedure

When a code, specification, rule or test changes:

1. Identify the impacted documentation requirement ID(s) and the affected phase(s). Preserve IDs; split a requirement with new IDs rather than silently changing its meaning.
2. Update the implementation path, actual rule ID/phase, status and scope in the affected rows. New rules need stable identifiers; link the source of the requirement, not just code.
3. Add or reference positive and negative tests appropriate to the requirement. Record the exact test result and environment in [verification](verification.md); keep unrun tests and manual evidence explicitly labeled.
4. Update the [engineering guide](engineering.md), [architecture](architecture.md) and [roadmap](release-checklist.md) when capability boundaries change. Revalidate approval fingerprints with affected workspaces.
5. Review the change with independent domain/engineering expertise. Never change a threshold, omit a requirement or relabel an unverified finding to obtain a favorable status.

This is a curated traceability document, not itself an executable policy engine. It does not grant phase approval, prove formal compliance outside the reviewed assumptions or authorize production deployment.
