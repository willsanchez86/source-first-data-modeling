# Verification and test results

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
