# Architecture and implementation boundaries

This document describes the **v0.2.0 executable implementation**, not every requirement in the [consolidated specification](framework-specification.md). For the intended methodology and formal acceptance criteria, use the specification. For the mapping between requirements, implementations and test evidence, use the [requirements traceability matrix](requirements-traceability.md).

## System overview

The package has two coordinated, independently usable workflows:

- **Source modeling (phases 1–5).** Source discovery, measurements, conceptual entities and relationships. It has no database or hosted-model dependency and does not admit application or destination requirements.
- **Schema engineering (phases 6–11).** Integrates one or more independently approved source workspaces with explicit requirements and an optional existing MySQL schema. It computes relational dependencies, generates normalized structures, compiles a constrained MySQL implementation and gates release on real server evidence.

A project may stop after phase 5. Greenfield and brownfield are target-environment choices; single-source and multi-source are separate composition choices. The optional MySQL connector and Graphviz are used only when the relevant engineering tasks need them.

```mermaid
flowchart TD
    Input[Authorized source captures] --> E[Evidence store]
    E --> P[Neutral source profiler]
    P --> C[Entity and relationship catalogs]
    C --> S[Phase 5 approved source models]
    S --> I[Phase 6 integration workspace]
    T[Target snapshot and requirements] --> I
    I --> D[FD discovery and decisions]
    D --> N[3NF synthesis and proofs]
    N --> M[MySQL compiler and fixture transform]
    M --> V[Disposable MySQL verifier]
    V --> R[Physical ERD and release package]
```

The arrow from approved source models to integration is an evidence boundary: target information does not flow back into conceptual discovery. Users may revisit earlier phases when genuine new source evidence contradicts an interpretation; those revisions invalidate dependent approvals.

## Components

### Source modeling

| Module | Responsibility |
|---|---|
| [`evidence.py`](../src/source_first/evidence.py) | Capture storage, original bytes, provenance, format parsing, manifest integrity, JSON Schema validation, record pointers, acquisition attempts and explicit HTTPS GET acquisition |
| [`analysis.py`](../src/source_first/analysis.py) | Structural traversal and typed profiling; explicit candidate-key and scoped relationship tests |
| [`gates.py`](../src/source_first/gates.py) | Phase 1–5 checks, coverage, recomputation, evidence references, holdouts, review packets and approval bindings |
| [`cli.py`](../src/source_first/cli.py) | Source commands, conceptual DOT export and dispatch to the engineering command group |
| [`contracts/`](../src/source_first/contracts/) and [`prompts/`](../src/source_first/prompts/) | JSON Schema Draft 2020-12 contracts and source-phase review rubrics |

### Schema engineering

All implementation modules below are in [`src/source_first/engineering/`](../src/source_first/engineering/).

| Module | Responsibility |
|---|---|
| [`cli.py`](../src/source_first/engineering/cli.py) | Integration workspace initialization; snapshot, discovery, normalize, compile, verify and package commands; gate, review and approval interfaces |
| [`model.py`](../src/source_first/engineering/model.py) | Validate integration inputs and upstream source approvals; enforce entity/path coverage and baseline ownership; typed projection, exact lookup, dependency dispositions, normalized-model construction and fixture transformation |
| [`relational.py`](../src/source_first/engineering/relational.py) | Bounded FD enumeration and error/support metrics; closure, canonical cover, candidate keys, projected dependencies, normal-form checks, 3NF synthesis and FD chase |
| [`mysql.py`](../src/source_first/engineering/mysql.py) | Deterministic additive DDL, live metadata snapshot/comparison, disposable-server verification, insert-or-confirm test loads and negative constraint tests |
| [`workflow.py`](../src/source_first/engineering/workflow.py) | Phase 6–11 orchestration, artifact generation, recursive recomputation, engineering rubrics, current approval and verification evidence checks |
| [`export.py`](../src/source_first/engineering/export.py) | Metadata-derived DOT and rendered SVG, local HTML explorer, package assembly and manifest validation |

The [`rules.json`](../src/source_first/engineering/rules.json) catalog records the built-in engineering rules. Python implementations enforce them; this is not yet a configurable rule-engine plugin system. [Evaluations](../evaluations/) supplies an offline semantic benchmark and scorer; [tests](../tests/) contains deterministic regression tests. The package does not call an external LLM automatically.

## Workspace and artifact boundaries

An operator creates source workspaces with `sfdm -w SOURCE init` and a separate integration workspace with `sfdm -w INTEGRATION engineer init`. Do not store either in a public Git repository.

### Source workspace

| Artifact | Meaning |
|---|---|
| `plan.json` | Source boundary, resource declarations, sampling requirements, coverage exceptions and review mode |
| `manifest.jsonl`, `attempts.jsonl`, `raw/*.body` | Captured bytes, metadata and acquisition/failure record |
| `artifacts/profile.json` | Recomputed structural profile |
| `artifacts/entities.json`, `artifacts/relationships.json` | Authored catalogs with evidence references and test definitions |
| `artifacts/model.json` | Conceptual coverage, uncertainty and holdout dispositions |
| `gates/phase-N.json`, `reviews/phase-N.json`, `approvals/phase-N.json` | Saved gate report, optional imported semantic review, explicit human approval; N is 1–5 |

Conceptual DOT can be exported after current phase-5 approval. The incoming source workspace paths and approvals identify the source-model handoff; the engineering workflow does not substitute a copied catalog from an unapproved workspace.

### Integration workspace

| Artifact | Meaning |
|---|---|
| `integration.json` | Target version/environment, source workspaces, requirements/workload, relation candidates, mappings, identity rules/reference rows, discovery policy |
| `target-schema.json` | Required version-matched read-only snapshot for brownfield; greenfield uses an in-memory empty baseline |
| `artifacts/dependency-discovery.json`, `dependency-decisions.json` | Recomputed FD candidate metrics and independent decisions bound to discovery hash |
| `artifacts/normalized-model.json` | Derived relations, keys/FKs, proof and normal-form findings, transformed counts, source-to-target lineage |
| `artifacts/physical-model.json`, `artifacts/schema.sql` or `artifacts/migration.sql`, `artifacts/transformed-batch.json` | Expected metadata, DDL and private test batch |
| `artifacts/mysql-verification.json` | Real execution result or blocked/stale result, actual metadata and bound hashes |
| `reviews/phase-N.json`, `approvals/phase-N.json` | Optional imported review and approval for each phase 6–11 |
| `release/` | Private release candidate generated after phase 10 approval; phase 11 approval stays in the originating workspace |

Engineering `gate` emits a computed JSON result to stdout rather than maintaining the source subsystem's `gates/` report directory. Actual artifact names above describe the implemented slice; the specification's proposed decomposed catalogs and richer output folder structure are not all separate files yet. See [engineering usage](engineering.md).

## Gate behavior

### Source gates (1–5)

| Phase | Deterministic checks |
|---|---|
| 1. Collection | Usable discovery body per resource, byte hashes, parser metadata, valid cohorts and repeat scopes, raw-file reconciliation, plan-based coverage |
| 2. Profiling | Recompute the profile; reject differences from the saved artifact |
| 3. Entities | Classification coverage, valid references, supported entity candidate keys |
| 4. Relationships | Participant references, recomputed typed join evidence in both directions |
| 5. Model | Catalog and path coverage, byte-distinct usable holdout tests, explicit dispositions for discrepancies |

Coverage shortfalls or acquisition errors may have explicit plan exceptions; source integrity cannot be waived. Deterministic checks do not prove the semantic truth of the authored catalogs. Phase 1 verifies holdout bytes and parser status without exposing holdout content for hypothesis authors; phase 2–4 profiling/tests and ordinary evidence lookup exclude holdout data. A person with filesystem access can still inspect the bytes. Use an independent custodian for stricter isolation.

### Engineering gates (6–11)

| Phase | Deterministic checks and boundary |
|---|---|
| 6. Integration | Current phase-5 approvals; complete source entity/path disposition sets; valid mapping and explicit projection references; requirement lineage; read-only baseline; exact identity configuration |
| 7. Dependencies | Recompute bounded discovery; require all non-key-implied emitted candidates to receive individual or permitted batch decisions; reject stale/missing dispositions, contradictory approved FDs or invalid non-reliance fixtures |
| 8. Normalization | Recompute 3NF synthesis, projected key sets, losslessness and dependency preservation; BCNF exception reason; fixture reconstruction on approved source cohorts; qualified higher-form reports |
| 9. Physical design | Recompute DDL and batch; verify saved artifacts and script bytes; compatible FKs, supported types, dependency ordering and generated-target fixture references; baseline ownership |
| 10. MySQL verification | Require current actual verification report, exact version/DDL/batch/baseline/code/phase-9 approval bindings, all expected tests passed and matching deployed metadata |
| 11. Delivery | Revalidate package membership and file hashes; confirm SQL, lineage, DOT and reports agree with approved and verified inputs |

Every phase requires a human approval; in LLM-assisted mode all rubric dimensions must also pass with resolving evidence references. Engineering author and dependency reviewer/approver names must differ (case-insensitive). Names are **attestations**, not authenticated identities. Different reviewer names alone cannot guarantee independent judgment.

### Content binding and reapproval

For source gates, the gate subject SHA-256 includes canonical serialized plan, manifests/attempts, applicable artifacts, computed findings, phase/rubric and implementation fingerprint, and previous approval. The final gate fingerprint also includes the imported review or explicit human-only mode.

For engineering gates, `workflow.assess()` revalidates source approvals and integration configuration, rebuilds prior gate results and incorporates baseline, code fingerprint, current artifacts/findings, rule catalog, phase/rubric and prior approval. `approve()` records a digest of the ready gate. Review imports are bound to the exact subject and rubric. Missing, contradictory or changed inputs prevent relying on downstream approval. Phase-10 verification binds the exact DDL and test batch to the current phase-9 approval and version. Phase 11 binds the files in the release candidate to the verified result.

The two command groups use distinct approval and review contracts. A source-phase approval cannot authorize a target change. Saved reports are not accepted in place of recomputation. Raw SHA-256 hashes establish byte consistency against the local manifest, not source authentication; fingerprints are not cryptographic signatures or protection from a malicious workspace owner. Repository documentation files are outside the runtime code fingerprint; code, packaged contracts and rubric files are not.

## Relational and physical design internals

### Dependency discovery and synthesis

The engine first builds typed logical projections from approved observations. The discovery search uses determinant subsets up to a configurable width (default 3), records exact/approximate FDs, and measures the fraction of comparable rows removed to make the FD hold. It reports key-implied, sample-unique, low-support and material review candidates. Approved FDs need zero observed conflict and no excluded comparable evidence. The operator reviews a bounded discovery result, not a proof of complete domain semantics.

From the reviewed FD set, `relational.py` computes closure, minimal canonical cover, candidate keys, and projected dependencies; then synthesizes 3NF relations and verifies FD-based lossless join and dependency preservation. Exact relational proof is bounded at 10 attributes per candidate. Model reconstruction checks original typed mapped facts against the natural join of derived fixture rows (a separate set-based check, not raw-document reconstruction). The engine also rejects a non-reliance counterfactual if it violates known dependencies/keys or the unknown dependency follows from the approved FD closure.

Normal-form reports describe the chosen non-null scalar domains and approved FDs, not universal correctness. 3NF and BCNF are calculated; a BCNF violation requires a reviewed reason. 4NF and 5NF are unverified when BCNF passes, or fail when a prerequisite fails. MVD/JD proof and general BCNF enforcement are outside the slice.

### Integration and transformations

Each logical candidate declares grain, origin, typed columns, proposed keys and projections. Additional application/operational facts require requirement IDs and complete test fixtures when not projected from source. Source mappings must account for each observed path or entity exactly once. Relation projections use direct relative JSON Pointers, context fields, constants or explicit exact lookups; missing/unsupported data is rejected. A lookup uses a single non-null unique existing target column and typed private reference rows. Exact repeated facts can be deduplicated; conflicting facts under the same candidate key block. There is no persistent runtime crosswalk, fuzzy resolver, inferred conflict precedence or generic synchronization engine.

The compiler emits ordered `CREATE TABLE` statements for new relations, using InnoDB, utf8mb4 and `utf8mb4_0900_bin`. It uses explicit primary/unique keys, matching ordered FKs with RESTRICT actions and Boolean checks. Supported domains are BIGINT, BOOLEAN, VARCHAR (up to 1024), DECIMAL (bounded precision/scale), DATE and naive DATETIME(6). Unsupported or nullable relational fact attributes block proof; there is no automatic JSON workaround. The compiler generates constraint-driven indexes only; cyclic dependencies block. Existing baseline objects are read-only, and unrelated legacy violations are not a normalized-schema certificate.

### Verification and delivery

Verification is opt-in and requires a caller-confirmed loopback database named `sfdm_test_*` that the operator has prepared as disposable. It sets strict session options, compares the approved baseline and exact lookup data, executes exact generated DDL, introspects metadata, loads the transformed batch transactionally (insert or confirm identical rows), repeats loading, checks constraint violations and reconciles stored facts. Failed DDL can leave newly created tables; no rollback of a multi-statement build, production migration path or generalized recovery rehearsal is provided.

The report is local evidence of that run, not a remotely signed execution attestation. A calculation of expected metadata alone cannot satisfy the verification gate. Actual verification was not executed during assembly of this release; CI defines greenfield and brownfield jobs but their hosted results are not asserted here.

The exporter uses the **verified metadata snapshot** as input, not a separately inferred diagram. It renders DOT to SVG using Graphviz, produces a local HTML table filter/explorer and writes a hash manifest. References and cardinalities reflect declared database constraints; they do not establish application-only relationship semantics. The current explorer is snapshot-based, not a live monitor or full interactive diagram editor. Phase 11 protects package consistency; later live schema drift requires explicit re-introspection and regeneration.

## Contracts and extensions

All 14 runtime JSON Schema definitions are in [`src/source_first/contracts/`](../src/source_first/contracts/); `sfdm schema NAME` and `sfdm engineer schema NAME` expose their respective supported contracts. The schemas reject unknown properties for specified catalog/manifest structures. JSON structure validation is separate from deterministic semantic/relational checks. Most generated engineering output artifacts are checked by exact recomputation or content bindings rather than by dedicated standalone schemas of their own.

Source acquisition and conceptual modeling remain provider- and target-independent. The physical extension is MySQL 8.4-specific. No generic database dialect or plugin contract is implemented. Source adapters supply authorized original bytes, metadata and scope; see [adapters](adapters.md). An external model reviewer supplies structured assessment JSON; see [evaluations](evaluations.md).

## Current limitations

| Area | Boundary |
|---|---|
| Source acquisition and profiling | Operator handles enumeration, authentication, pagination, sampling, rate limits and semantic adequacy; 32 MiB body bound, in-memory exact profiling, no advanced temporal/overlap analysis or streaming |
| Conceptual modeling | Explicit key/relationship hypotheses and binary tests, not autonomous inference of every entity, n-ary relationship, lifecycle or universally valid identity; holdout procedures are not a statistical or privacy guarantee |
| Integration and normalization | Bounded exact/approximate FD search; non-null scalar domains; proof relative to reviewed FDs; no MVD/JD engine, arbitrary JSON policy, persistent crosswalk or production sync |
| MySQL and delivery | Additive-only MySQL 8.4, limited baseline inspection/rule comparison, no ALTER/backfill/cutover/recovery engine, workload optimizer or automatic drift monitoring; actual database verification still to run |
| Evaluation and assurance | 16 small synthetic semantic cases, no live model scores, authenticated reviewers, independent real-source generalization, production security audit or formal compliance certification |

For the full gap list and verification evidence, see [requirements traceability](requirements-traceability.md), [verification](verification.md) and the [release roadmap](release-checklist.md).
