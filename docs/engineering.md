# Schema engineering: phases 6–11

Use the existing five-phase workflow to identify entities and relationships **before** considering target tables or application requirements. The engineering workspace is separate: upstream source approvals are prerequisites, and changes to upstream evidence, code, configuration or approvals invalidate dependent approvals.

The [consolidated specification](framework-specification.md) is the design target. This release implements a bounded subset; it does not certify every normal form or automate production ETL. See [architecture](architecture.md) for actual components/artifacts, [requirements traceability](requirements-traceability.md) for coverage and [verification](verification.md) for test evidence.

## Quick start: run the complete offline example

From an installed repository:

```bash
python examples/run_engineering_demo.py --workspace workspace-engineering-demo
sfdm -w workspace-engineering-demo/integration engineer status
```

This uses invented station and reading data, runs the original five source gates, then approves phases 6–9 with synthetic-only attestations. Open `workspace-engineering-demo/integration/artifacts/schema.sql`. The MySQL verification and finalization phases remain blocked until a real MySQL test runs.

## Use your own source data

### 1. Finish independent source discovery

Run phases 1–5 using the [user guide](user-guide.md), once per source. Reserve holdout samples and do not introduce target schema or application requirements before source phase 5. Keep raw data outside Git.

### 2. Define integration (phase 6)

```bash
sfdm -w workspace-integration engineer init
sfdm -w workspace-integration engineer schema engineering-plan
```

Edit `integration.json`. The example builds a valid manifest programmatically in [run_engineering_demo.py](../examples/run_engineering_demo.py). Relative source workspace paths are resolved from the integration workspace. The plan must identify each approved source and account for every source entity and observed structural path. Map fields, retain raw structures, or exclude them with documented reasons. Unresolved items block.

| Plan section | What to define |
|---|---|
| `target` | Greenfield or additive brownfield, MySQL 8.4 exact patch version |
| `sources`, `mapping` | Approved source workspaces, entity and field dispositions |
| `relations`, `foreign_keys` | Candidate grain, typed columns, proposed keys, explicit FK semantics and executable projections |
| `requirements`, `workload` | Requirements-backed application/operational entities and query scope, separate from source evidence |
| `identity_rules`, `reference_rows` | Exact typed unique-key match to existing tables; private reference evidence; unmatched or ambiguous blocks |
| `dependency_config` | Discovery thresholds, search limits and collection policy |

A projection selects occurrences by the original resource ID and structural path (e.g. `/*`). Fields can use a relative JSON Pointer like `/id`, a context field, a constant, or an explicit lookup rule. Direct pointer mappings must match observed path IDs; nested arrays must be selected as occurrences rather than by fixed indices. Fields mapped to an existing table must be used by an executable exact lookup; existing tables are never written by this slice.

Multi-source projections can feed the same candidate relation. Compatible exact repeated facts are deduplicated; differing facts for the same declared key block instead of guessing precedence. Requirements-only relations can include explicit `test_fixtures` with complete typed attributes. These are test data, not source evidence or production inserts.

For brownfield, use an authorized account with metadata-only permissions to capture the baseline:

```bash
sfdm -w workspace-integration engineer snapshot --database existing_db
```

Only loopback connections are supported. Supply credentials via environment variables `SFDM_MYSQL_USER`, `SFDM_MYSQL_PASSWORD`, `SFDM_MYSQL_HOST` (loopback), and `SFDM_MYSQL_PORT`. Do not save credentials to Git. Snapshot introspects tables, types, keys, indexes, checks and FK metadata, and rejects unsupported views, triggers, routines, events and cross-schema references. Use an authorized, masked disposable clone for verification, not a production database.

```bash
sfdm -w workspace-integration engineer gate 6
sfdm -w workspace-integration engineer approve 6 --reviewer "independent reviewer" --note "Reviewed mapping, identities and requirements"
```

### 3. Discover and resolve dependencies (phase 7)

```bash
sfdm -w workspace-integration engineer discover
sfdm -w workspace-integration engineer schema dependency-decisions
```

Read `artifacts/dependency-discovery.json`. The deterministic algorithm enumerates determinant subsets up to the configured width; it is **not** HyFD or Pyro. Error is the minimum fraction of comparable rows that must be removed to satisfy the FD, using majority RHS values per determinant group. Reports include excluded rows, repeated groups, tested search size and whether the determinant-width search was exhaustive.

Default policy: 1% approximate error, 100 comparable rows, 20 repeated groups, determinant width 3, 20,000 tests and 300 seconds per relation. Relational proof is bounded at 10 attributes per candidate. Repeated observations are counted as occurrences: support is not an independent statistical sample. Search-budget exhaustion blocks. The collection limit defaults (2 rounds and 14 days) are recorded policy; the operator enforces them, not a scheduling service.

Create `dependency-decisions.json` referencing the discovery report's content hash (use `source_first.engineering.workflow.digest` on the parsed JSON). Every non-key-implied emitted candidate must receive an independent disposition. The schema supports:

- `approved`: semantic reason, no observed conflict or missing comparable evidence.
- `rejected`: explicit semantic reason or supplied counterexample fixture; `rejection_basis` is required.
- `non_reliance`: reason plus a complete counterfactual fixture violating the candidate without violating declared keys or approved FDs. The schema must not imply that dependency.
- `unresolved`: blocking; gather more data or use a supported non-reliance design.
- Reviewed batch rules for all remaining `sample_unique` or `low_support` candidates in that category, with exact IDs and reason. Material candidates cannot be blanket-disposed by category.

Requirement-backed semantic FD assertions can supplement bounded discovery; measurable contradictions block. A reason and separate identity for the reviewer are necessary, but software cannot independently prove a person's domain judgment or identity. The example's scripted decisions are never suitable for real data.

```bash
sfdm -w workspace-integration engineer gate 7
sfdm -w workspace-integration engineer approve 7 --reviewer "independent reviewer" --note "Reviewed dependencies and limits"
```

### 4. Normalize and compile (phases 8–9)

```bash
sfdm -w workspace-integration engineer normalize
sfdm -w workspace-integration engineer gate 8
sfdm -w workspace-integration engineer approve 8 --reviewer "independent reviewer" --note "Reviewed proof and mappings"
sfdm -w workspace-integration engineer compile
sfdm -w workspace-integration engineer gate 9
sfdm -w workspace-integration engineer approve 9 --reviewer "independent reviewer" --note "Reviewed DDL and fixture strategy"
```

Normalization computes candidate keys, a canonical cover, dependency closure, projected dependencies and classical 3NF synthesis; verifies losslessness by FD tableau chase and dependency preservation through closure; and tests exact natural-join reconstruction of declared mapped facts. Candidate keys become primary/unique constraints; decomposition creates deterministic table names and resolvable FKs.

The non-null scalar subset supports BIGINT, BOOLEAN, VARCHAR(n), DECIMAL(p,s), DATE and naive DATETIME(6) with strict conversion. The generated model reports 1NF, 2NF, 3NF and BCNF relative to reviewed FDs. A BCNF violation needs an explicit independently reviewed exception; 4NF/5NF also fail when BCNF fails, otherwise remain **unverified**. Neither arbitrary JSON exceptions nor MVD/JD proofs are implemented. Unsupported data, nullable logical attributes, conflicting facts and ambiguous or cyclic decomposition references block. A BCNF exception may contain approved non-key FDs that ordinary SQL keys cannot enforce; the batch check tests the FD but this is not a production enforcement guarantee.

Generated artifacts:

| File in `artifacts/` | Content |
|---|---|
| `dependency-discovery.json` | FD candidates, categorized triage and coverage |
| `normalized-model.json` | Relations, source-to-target lineage, normal-form reports, proof details |
| `physical-model.json` | Expected metadata, baseline findings, exact DDL |
| `schema.sql` or `migration.sql` | Create-only / additive MySQL SQL, ordered by dependencies |
| `transformed-batch.json` | Private typed test rows from captures and authored fixtures; identity decisions |

The compiler creates constraint-driven indexes only. Existing legacy tables are not normalized or replaced; a small structural baseline report flags missing primary keys and non-InnoDB engines. The verification gate requires unchanged baseline metadata, not a legacy normalization certificate.

### 5. Verify in actual MySQL (phase 10)

Install the connector and Graphviz renderer:

```bash
python -m pip install '.[mysql]'
```

Have your database administrator create an empty loopback MySQL 8.4 database named `sfdm_test_<something>` and scoped credentials. For brownfield, initialize a masked clone with the same approved metadata and synthetic or masked reference rows. The version must exactly match the target in the integration manifest. For tests, both creation and migration CI scenarios are provided.

```bash
sfdm -w workspace-integration engineer verify --database sfdm_test_lab --confirm-test-db sfdm_test_lab
sfdm -w workspace-integration engineer gate 10
sfdm -w workspace-integration engineer approve 10 --reviewer "independent reviewer" --note "Reviewed real MySQL tests"
```

**Only run this against a disposable database.** MySQL DDL can commit implicitly; failure can leave created tables. No automated rollback/drop or production deployment is included. Recreate a clean test database using your own authorized process before rerunning. A report is a local trusted-workspace attestation, not a signed remote attestation. The verifier binds actual execution to code, approval, DDL, batch, version and baseline; tests DDL metadata, insert-or-confirm loading, repeat loading, duplicate PK, null, unique, FK and Boolean check failures and exact row reconciliation. Some narrow types or compound constraints can make a negative mutation impossible; this blocks rather than reporting a fictitious check.

For a fresh disposable empty instance, run the synthetic example with `--verify-database sfdm_test_lab`; for the synthetic additive scenario, append `--brownfield`. These options actually create tables in the named database. Never use a non-disposable database.

### 6. Generate the release candidate (phase 11)

```bash
sfdm -w workspace-integration engineer package
sfdm -w workspace-integration engineer gate 11
sfdm -w workspace-integration engineer approve 11 --reviewer "independent reviewer" --note "Reviewed verified delivery"
```

Open `release/schema-explorer.html` to browse tables and filter by name or columns. Expand `physical-erd.svg` for the full diagram. The DOT and SVG are generated from actual verified MySQL metadata, not inferred from the source or conceptual model. The folder also includes creation/migration SQL, deployed metadata, source-to-target mapping, proof and test reports, and a content-hashed manifest. It is a private candidate package; approval is stored in the originating workspace. The ERD is a verification-time snapshot, not automatic live drift monitoring.

### External model review (optional)

Set `review_mode` to `llm-assisted` before Phase 6. Each phase requires a deterministic-ready gate, then:

```bash
sfdm -w workspace-integration engineer review-packet 6 --out review-packet-6.json
sfdm -w workspace-integration engineer schema engineering-review
sfdm -w workspace-integration engineer import-review 6 review-result.json
```

A separate evaluator returns decisions for the listed rubric dimensions with evidence pointers beginning `/details/` into the gate. Missing, failed, uncertain, stale or unresolvable reviews block approval. LLM output never grants approval or overrides deterministic checks. The framework does not send data to a model automatically; authorize and sanitize any external disclosure. Human-only mode remains supported. The synthetic LLM benchmark now includes eight engineering challenges in addition to eight source-discovery cases; the engineering suite provides known-answer deterministic regression tests. Neither establishes measured live LLM performance.

## What remains outside the initial implementation

| Area | Remaining work |
|---|---|
| Larger and dirtier data | Scalable HyFD/Pyro integration, confidence from independent observations, automated collection cycles and approximate FD remediation |
| Integration | Persistent runtime crosswalk decisions, fuzzy/ambiguous matchmaking workflow, precedence policies, updates and sync history execution |
| Normalization | MVD/JD proofs, 4NF/5NF certification, nullable fact semantics, approved JSON/dependent-key strategies and general BCNF enforcement |
| MySQL | Arbitrary ALTER/backfill/cutover migrations, full baseline rule-diff engine, independent rebuild and recovery rehearsal, workload/index optimization |
| Delivery and evaluation | General production loader, additional export formats, live LLM calibration on held-out fixtures, external audit |

The rule registry is in `src/source_first/engineering/rules.json`; enforcement is in the Python gates, not a general plug-in engine. Nothing here certifies an arbitrary schema or authorizes production changes.
