# Public release checklist and roadmap

Publish once rights and privacy checks pass. Invite feedback on the methodology and executable checks, and describe the current limitations clearly. Broader adoption should follow measured evaluation, not an arbitrary release date.

## Before first public commit

- [ ] Confirm the maintainer owns or has permission to release all code and documentation. Confirm the proposed MIT license, copyright attribution and project/package name availability; check employer/client obligations and any third-party assets. The supplied license is a proposed choice, not a determination of legal ownership.
- [ ] Inspect the entire archive and actual Git staging area for credentials, personal data, private source paths, private records, internal project references and provider terms. Run a secret scanner; `.gitignore` is a guardrail, not a security control. Only synthetic fixtures belong in the repository. Review license/dependency notices and generated materials separately.
- [ ] Run tests, the offline synthetic demo, and a clean install. Enable CI and branch protections in GitHub; verify the workflow on the actual hosted runners. Review and pin action/dependency versions according to the maintainer's supply-chain policy. Review dependency vulnerabilities and package metadata.
- [ ] Configure maintainer contact/security reporting, contribution policy, issue tracking and repository description. Describe current capabilities and limitations; keep real evidence stores private. Do not publish to a package registry before confirming its name and release process.
- [ ] Document known limitations and reproducible commands; do not claim a live LLM evaluation, multi-source generalization, independent review, or production safety unless actually measured.

## Evaluation before recommending stable adoption

| Workstream | Evidence needed |
|---|---|
| Portability | Independently apply the framework to at least two unrelated real domains and distinct acquisition styles (e.g. nested API export and tabular/database export). Use only authorized data; record adapter effort, unhandled structure classes and reusable vs domain-specific logic. |
| Deterministic quality | Build gold fixtures covering nested structures, duplicate/missing/null values, maps, mixed types, composite/scoped identities, repeated observations, ambiguous and n-ary relationships, parser failures, changed/stale approvals and holdout drift. Confirm independently computed expected metrics. Measure memory/time on representative volumes. |
| Semantic quality | Have independent reviewers label entities, relationships, uncertainty and acceptable alternate models. Compare human-only and LLM-assisted workflows on reserved cases; record evidence relevance, completeness, false approvals/blocks, reviewer agreement, review time and model/prompt versions. |
| Security and privacy | Test malicious payload text, malformed inputs, oversized/deep data, path handling, secret leakage and artifact tampering. Review local storage and any model-sharing integration. Threat-model deployment before offering remote execution. |
| Usability and maintenance | Ask independent engineers to complete the workflow from a clean checkout without author assistance. Collect defects, support needs, clarity of docs and quality of generated model handoff. Define maintainer policy and versioned contract migrations. |

Propose measurable acceptance thresholds after baseline measurement and adjudication. Hard integrity and reference checks should remain non-negotiable. Do not advertise a semantic accuracy or performance target as achieved until results are recorded. A small synthetic fixture score does not establish generalization.

## Suggested implementation roadmap

| Milestone | Scope |
|---|---|
| Initial implementation | Framework, generic capture/import, baseline profiler, explicit hypotheses, five gates, external semantic review contracts/rubrics, synthetic demonstration and tests |
| Pilot | Validate on multiple unrelated real sources, improve adapters/profiling metrics, collect independently reviewed modeling/evaluation cases, refine gates |
| Beta | Extend streaming and richer relationship tests, optional model adapters and evaluation runner, stronger isolation and security review, tested compatibility |
| Stable | Calibrated evaluation suite, independent user validation, published compatibility/support policy and maintained releases |

### Publishing commands (after checklist)

Extract the archive to an empty directory. From its root, review files and initialize Git:

```bash
git init -b main
git add .
git diff --cached --stat
git diff --cached
```

Do not commit until the staged content, license and rights are verified. Create an empty GitHub repository under your account, then follow GitHub's instructions to set the actual remote. If rights or privacy questions remain unresolved, resolve them before making the repository public. The framework code can be public while real workspaces, evaluations and proprietary adapters remain private.
