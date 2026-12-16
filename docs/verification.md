# Verification and test results

## Historical source-modeling verification (0.1.0a1)

Verification performed on the supplied archive's implementation in a Linux Python 3.13.5 environment, using already installed Python dependencies. This is not a hosted CI run or an external audit.

| Check | Observed result |
|---|---|
| Build/install from `pyproject.toml` | Successful local wheel build and install into a separate target directory (no dependency download) |
| Installed package CLI/version | `0.1.0a1` |
| Unit and regression suite | 17/17 passed using the installed package |
| Synthetic end-to-end demo | All five current gates approved using scripted synthetic attestations; conceptual DOT created |
| Runtime contracts | Nine schemas passed Draft 2020-12 schema validation |
| Relative documentation links | Verified |
| Domain/private project marker scan | No matching project-specific names or sandbox paths in the repository; no real captures included |

The tests cover byte/hash preservation, typed decimal comparison, parser failures, null/missing/empty distinction, maps, CSV/NDJSON, mocked HTTPS capture, hash tampering, orphan evidence, stale approvals, repeat validity, deterministic profile consistency, required external review/invalid references, holdout isolation, holdout novelty, entity key and path coverage, synthetic full workflow and offline reviewer-scoring behavior.

These results do **not** establish live HTTPS connectivity, model-evaluator reliability, actual human review, statistical sampling adequacy, independent real-domain generalization, production security, or compatibility on other Python versions/operating systems. The GitHub Actions matrix is supplied for maintainers to run; it was not executed on GitHub in this environment. Complete the [release checklist](release-checklist.md) before publication or broader adoption.

## Schema-engineering upgrade (0.2.0)

Observed in a local Linux Python 3.12 environment, not a hosted CI run:

| Check | Result |
|---|---|
| Package wheel build and local installation | Passed; version 0.2.0 |
| Full installed-package regression suite | 24 tests passed |
| Offline engineering demo | Phases 1–9 approved with explicit synthetic-only attestations; SQL and typed fixtures created |
| Phase 10–11 without MySQL | Blocked as designed |
| Actual MySQL deployment, negative constraint tests, real metadata ERD | Not run: no MySQL server or connector available |
| Actual LLM evaluations | Not run; synthetic challenge fixtures and scorer supplied |

Two live-MySQL GitHub Actions jobs are included for a synthetic greenfield build and an additive brownfield build with an existing fixture master table. They must complete successfully before considering the real-database path verified. The 3NF and BCNF results are relative to approved functional dependencies; higher-form proofs and production migration safety are outside the implementation.


## Documentation refresh for 0.2.0

Revalidated the exact source checkout with Linux Python 3.12.16 and existing dependencies. This refresh changes documentation and contribution guidance only; the Python package version, runtime implementation, rule registry, contracts, test fixtures and CI workflows remain unchanged.

| Check | Observed result |
|---|---|
| Full regression suite from the updated checkout | 24/24 offline tests passed |
| Source modeling demo | All five synthetic gates approved; conceptual DOT generated |
| Engineering demo | Phases 1–9 approved on synthetic evidence; SQL generated; phase 10 and 11 not approved without actual MySQL evidence |
| Runtime JSON Schema meta-validation | 14/14 schemas valid under Draft 2020-12 |
| Requirements traceability | 62 unique requirement groups; references cover all 11 implemented engineering rule IDs and all 24 existing named test methods |
| Relative Markdown link and anchor check | Local paths and section fragments verified (external URLs not checked) |
| Runtime changes | No changes to source code, tests or CI execution definitions relative to the previous v0.2.0 archive |

This is a documentation consistency check, not additional functional capability or test breadth. See the [traceability matrix](requirements-traceability.md) for direct offline test coverage, indirect demo evidence, missing dedicated tests, operator responsibilities and planned requirements. Actual MySQL execution, live-backed delivery and live LLM evaluations were not performed in this refresh. Their status is unchanged.
