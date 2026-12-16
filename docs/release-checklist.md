# Release checklist and implementation roadmap

This document describes the current v0.2.0 implementation and work remaining before broader adoption. The [consolidated specification](framework-specification.md) is the design target, [requirements traceability](requirements-traceability.md) records code and evidence coverage, and [verification](verification.md) records observed results.

Development of this framework can be public while source evidence, target databases, private integration workspaces and model-review packets remain private. Publication is not production readiness, universal normalization certification or authority to run a live migration.

## Current implementation

| Workstream | Delivered capability and verification status |
|---|---|
| Source modeling (1–5) | Baseline profiling, catalog tests, independent holdout gate, approvals and conceptual DOT. Synthetic-only offline testing. |
| Integration and dependencies (6–7) | Multi-source manifest, exhaustive observed path/entity dispositions, requirement-only fixtures, read-only target metadata, exact identity lookup, bounded deterministic FD discovery and review. Synthetic-only offline testing; broader record resolution remains planned. |
| Logical and physical design (8–9) | Bounded 3NF synthesis/proofs, BCNF report, higher-form limitations, typed transformations, additive MySQL DDL and expected metadata. Synthetic-only offline testing. |
| Actual MySQL verification (10) | Disposable-instance execution/inspection and load/constraint tests implemented; real MySQL CI scenarios supplied but not yet run here. |
| Delivery (11) | Metadata-derived DOT/SVG and HTML explorer, SQL and evidence package with content hashes. Complete live-backed packaging not yet run; cannot proceed without phase 10. |

## Before publishing the repository

The maintainer must confirm these items against their actual checkout and GitHub account; a prepared ZIP does not establish completion.

- [ ] Confirm rights to release all code and documentation; confirm license, attribution, project/package name, employer/client obligations and third-party terms. The included MIT license is the proposed choice, not a determination of legal ownership.
- [ ] Review the complete archive and Git staging area for credentials, real records, private paths, proprietary project names and account/target details. Only synthetic fixtures belong in public Git. Run a secret scan and review dependency notices. Ignore rules alone are not a security control.
- [ ] Install cleanly and run the offline tests and both demos; enable repository CI/branch protection. Inspect actual hosted runner results and pin/review action, image and dependency versions according to maintainer policy.
- [ ] Keep README capability/status, architecture, traceability matrix and verification results aligned. Configure issue reporting, security contact, contribution policy and release notes. Do not imply live model evaluation, generalization or production safety.
- [ ] Review the staged changes and decide whether to publish the repository or package. Do not publish to a package registry without a verified release process and name.

## Verification before recommending the MySQL workflow

These are evidence gates for the maintainer, distinct from the application's runtime phase gates.

- [ ] Run the supplied greenfield and additive brownfield real-instance CI scenarios in disposable MySQL 8.4 environments. Review the exact test failures and resulting database state rather than trusting workflow configuration alone.
- [ ] Confirm version-pinned expected vs introspected metadata, actual mapped load and repeat import, negative constraint coverage, unchanged baseline metadata and fact reconciliation for the supported slice. Retain CI logs and environment identity.
- [ ] Confirm phase 11 only opens after actual phase-10 approval and generates the same verified SQL/metadata/lineage and matching manifest. Inspect SVG/explorer readability and package contents manually.
- [ ] Pilot an authorized real source and a masked target clone; record unsupported structures, mapping/identity ambiguity, baseline gaps, operator effort and defects. Keep real artifacts outside public Git.
- [ ] Record results, unresolved limitations and any code/rule changes in [verification](verification.md) and [traceability](requirements-traceability.md). No model-derived or offline-only result is a database certification.

Local reproduction uses the [engineering guide](engineering.md). The real-instance examples create tables; never run them on non-disposable databases. A passing test instance does not authorize deployment to any other database.

## Implementation roadmap

Priority is determined by the next evidence needed, not by assumed calendar estimates or release labels. Each milestone has exit evidence; only the supported portion may be advertised once its evidence exists.

| Milestone | Current state | Remaining work / exit evidence |
|---|---|---|
| A — Source-modeling core | Implemented and synthetic-tested. | Independently complete source phases 1–5 for authorized real inputs; record sampling limits and corroborated interpretations. Broader acquisition/temporal/structural tests remain partial. |
| B — Integration and relational vertical slice | Bounded phases 6–8 implemented and synthetic-tested. | Real single/multi-source composition and target matching; independently reviewed exact/approximate FD decisions, low-support/batch/rejection/non-reliance edge tests; gold proof cases and wider-source assessment. |
| C — Physical implementation and verification | Additive compiler and fixture transforms offline-tested; live verification and release code implemented, **not yet run against MySQL**. | Run both real MySQL CI scenarios, reconcile actual metadata and load/constraint results, inspect verified ERD and package, fix defects and record exact evidence. This is the immediate technical validation priority. |
| D — Broader relational/runtime capabilities | Partial / planned. | Establish supported migration classes and scope-safe synchronization with persistent crosswalk decisions, updates/removals/failure history. Expand baseline finding comparison, nullable/JSON strategies, MVD/JD and higher-form proofs, wider FD algorithms, workload, recovery and deployment safeguards. Add positive/negative and actual-instance tests. |
| E — Generalization and assurance | Planned. | Independently test unrelated real domains and source styles; evaluate human vs LLM reviewers on adjudicated held-out cases; measure latency, accuracy, false approvals/blocks, memory, time and operator effort. Security assessment, install/compatibility testing, document support policy and maintain releases. |

### First real-world pilot

Start source-first, even when the target database already exists.

1. Import authorized original source captures to private workspaces. Verify acquisition metadata, hashes, manifest and sampling gaps. Do not relabel discovery evidence as an independent holdout or temporal repeat.
2. Complete phases 1–5 separately per source; review evidence, actual holdouts and uncovered concepts. Keep application context and target schema excluded until current phase-5 approval.
3. Establish a phase-6 integration against approved read-only target metadata and necessary authorized reference data; record requirement-only entities, identity rules, ambiguity and limitations. Do not modify the target.
4. Run the bounded dependency and normalization gates and physical compiler. Review material FD dispositions and unsupported structures; expand specific proof or transformation support only as demonstrated requirements justify it.
5. Use a disposable version-matched empty database or masked clone for phase 10 and inspect phase-11 package. Preserve results privately, update traceability and revise the spec/implementation where the pilot demonstrates a real issue.

## Evaluation before broader adoption

| Workstream | Evidence needed |
|---|---|
| Portability | Apply the source-first process independently to at least two unrelated source domains and different acquisition styles. Report unsupported cases, acquisition effort and shared/domain-specific logic. |
| Deterministic quality | Expand known-answer positive/negative fixtures for dependency boundaries, candidate triage, non-reliance, proof counterexamples, integration conflicts and baseline drift. Measure memory/time/useful search coverage; validate proof assumptions independently. |
| Semantic quality | Independently adjudicated, unseen cases comparing human-only and LLM-assisted reviews; record evidence relevance, false approvals/blocks, reviewer agreement, model/version, cost, review effort and repeatability. |
| Safety and operations | Malicious payloads, parser/size/path handling, confidential-data leakage, downstream report tampering, dependency review, clone integrity, recovery and failure-mode testing; no remote production control claimed. |
| Maintenance | Independent engineer clean installs and workflow completion; documented compatibility and versioned contract migrations; owner, cadence and release policy. |

Set quantitative thresholds only after measuring baselines. Integrity and non-waivable constraints remain hard checks regardless of benchmark score. The small synthetic suite is not evidence of generalized safety, normalization truth or model reliability.

## Publishing commands

For an existing repository, create a work branch and extract the appropriate update archive into the repository root. Inspect changes before staging. If starting from an empty directory, extract the full repository archive and initialize Git first.

```bash
git status --short
git diff --stat
git diff
```

For a fresh checkout only, use `git init -b main` if not already a repository. After reviewing changes and running the tests, stage only intended files, then inspect the staged diff. Configure the remote and publish using the maintainer's GitHub workflow. Do not commit raw records, private workspaces, credentials or deployment outputs. Do not treat publication as approval to change any database.
