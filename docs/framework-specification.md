# Source-First Data Modeling
## Consolidated framework specification

**Purpose:** Discover source data models independently, integrate them with new or existing relational databases, generate normalized schemas, verify compliance through executable checks, and deliver database creation or migration scripts with accurate relationship diagrams.

**Specification revision:** 0.2 — proposed for review · December 15, 2026

This is the consolidated end-to-end design target. It preserves the original source-discovery discipline. The repository now includes an initial executable implementation of phases 6–11; not every requirement in this specification is implemented. See [Engineering guide](engineering.md) for the precise supported scope, verification status, and remaining gaps. Section 13 summarizes the present implementation and its remaining design targets; detailed status is maintained in the [requirements traceability matrix](requirements-traceability.md) and the [release roadmap](release-checklist.md).

## Contents

- [1. Objectives and scope](#1-objectives-and-scope)
- [2. Architecture and evidence boundary](#2-architecture-and-evidence-boundary)
- [3. Governance and phase gates](#3-governance-and-phase-gates)
- [4. Source discovery — phases 1–5](#4-source-discovery--phases-15)
- [5. Integration and requirements modeling — phase 6](#5-integration-and-requirements-modeling--phase-6)
- [6. Logical modeling and dependency discovery — phase 7](#6-logical-modeling-and-dependency-discovery--phase-7)
- [7. Normalization and compliance — phase 8](#7-normalization-and-compliance--phase-8)
- [8. Physical design and transformation generation — phase 9](#8-physical-design-and-transformation-generation--phase-9)
- [9. Database verification — phase 10](#9-database-verification--phase-10)
- [10. Schema finalization and delivery — phase 11](#10-schema-finalization-and-delivery--phase-11)
- [11. Machine-readable contracts and rule engine](#11-machine-readable-contracts-and-rule-engine)
- [12. LLM evaluations and regression suite](#12-llm-evaluations-and-regression-suite)
- [13. Implementation roadmap and pilot](#13-implementation-roadmap-and-pilot)
- [14. References](#14-references)

## 1. Objectives and scope

The framework standardizes two connected engineering tasks:

1. **Source discovery and schema generation.** Identify entities, identity scopes, grain and relationships from actual source records, then derive a relational model and evaluate normalization and engineering standards.
2. **Mapping and integration.** Translate source fields and entities into a destination model, including existing tables, existing records and multiple independently modeled sources. Generate executable transformations, not just mapping documentation.

The intended outcome is a verified, reproducible schema implementation package suitable for engineer review and controlled deployment. The framework supports APIs, files, database extracts and event streams via adapters. The conceptual and logical layers remain database- and model-provider-agnostic. MySQL 8.4 LTS is the proposed first physical dialect; exact server versions and configuration must be recorded and tested.

The framework is not a production ETL scheduler, an autonomous data steward, a universal schema-certification service or permission to modify a live database. It generates and verifies transformations that an external ETL runtime can execute. Production deployment, secrets management, authorization, operational scheduling and ongoing support remain explicit operator responsibilities.

### Definition of success

A project is finalized only when:

- Source coverage, evidence and approved mappings are traceable to its conceptual and relational models.
- Normalization and engineering rule results are computed against an approved dependency set and declared discovery coverage, with unknowns and exceptions visible.
- The generated schema or migrations and actual source-derived transformations pass mandatory tests against the appropriate MySQL environment.
- The physical ERD is generated from the verified database metadata, and the delivery package matches the approved artifacts.
- Named reviewers approve current gate results; no LLM may authorize progression on its own.

An exception-bearing or partially assessed schema must be labeled as such. Neither a successful run nor a passing LLM review establishes universal normalization, data quality or regulatory compliance.

## 2. Architecture and evidence boundary

The framework consists of two independently usable subsystems: **Source Modeling** (phases 1–5) and **Relational Schema Engineering** (phases 6–11). The approved source conceptual model is the handoff contract. An engineer may stop at phase 5 without designing a database.

```mermaid
flowchart TD
    A[1. Collect] --> B[2. Profile]
    B --> C[3. Identify entities]
    C --> D[4. Identify relationships]
    D --> E[5. Validate source model]
    E --> F[6. Integration and requirements]
    F --> G[7. Logical model and dependencies]
    G --> H[8. Normalize and assess compliance]
    H --> I[9. Physical design and transformations]
    I --> J[10. Verify in MySQL]
    J --> K[11. Deliver SQL, reports and ERD]
    J -. Findings .-> F
    H -. Findings .-> G
```

### Evidence isolation

During phases 1–5, actual source records are the sole domain evidence. Existing application schemas, business requirements, other providers, prior models and domain assumptions must not influence entity or relationship discovery. Provider documentation may guide retrieval mechanics, permissions and rate limits, but example records are not empirical samples.

Do not select fields for destination persistence, introduce canonical tables, impose foreign keys or decide normalization during this stage. Preserve raw data, original nesting, order, duplicates, dynamic keys, exact numeric representation where relevant, and request context. Distinguish absent, null, empty and error conditions. Keep original evidence unchanged and access-controlled; redact only separately derived sharing copies.

At phase 6, application requirements, existing database metadata, existing reference records, other independently approved source models and workload information become admissible **integration evidence**. Maintain separate provenance for source observations and target requirements. Do not retroactively rewrite a source model to fit the target. If new observations genuinely contradict the source model, return to its discovery phases with that source evidence and invalidate affected approvals.

### Independent configuration dimensions

| Target environment | Single source | Multiple sources |
| --- | --- | --- |
| New database (greenfield) | Standalone schema creation | Unified schema creation |
| Existing database (brownfield) | Existing schema extension | Multi-source integration and evolution |

A multi-source project completes phases 1–5 separately for each source. It then uses one integration workflow from phase 6 onward. Greenfield projects skip target-baseline comparison only when a fresh target is explicitly confirmed; all requirements, mappings, identity rules and verification remain applicable. Brownfield projects capture an approved target baseline and generate scoped migrations. A new source can be added later through its own discovery run and a new integrated model revision.

## 3. Governance and phase gates

| Phase | Required main output | Approval question |
| --- | --- | --- |
| 01 | Source inventory and immutable captures | Do we have adequate evidence? |
| 02 | Empirical data dictionary | Have observed structures been profiled neutrally? |
| 03 | Entity catalog | Are concepts, grain and identity defensible? |
| 04 | Relationship catalog | Are associations and observed multiplicities supported? |
| 05 | Validated source conceptual model | Does the model account for independent samples? |
| 06 | Integration model and identity-resolution policy | Are source, target and requirement concepts reconciled? |
| 07 | Logical model and reviewed dependency register | Are assumptions, candidate keys and dependencies defensible? |
| 08 | Normalized model and compliance report | Are decompositions correct and required policies satisfied? |
| 09 | Physical model, SQL and transformations | Is the implementation complete, safe and traceable? |
| 10 | Real database verification evidence | Does the approved implementation behave as designed? |
| 11 | Final package and physical ERD | Do deliverables match the verified implementation? |

### Gate lifecycle

Every phase produces structured artifacts, deterministic findings and a semantic review against phase-specific criteria. An explicit human-only mode is supported; LLM-assisted review is optional and provider-agnostic, but a human approval is always required. Semantic review evaluates interpretation and risk; deterministic algorithms establish measurable facts. A failed non-waivable check cannot be overridden by a review or approval.

Use workflow states `not_started`, `in_progress`, `blocked`, `ready_for_review`, `approved` and `stale`. Individual rules return `pass`, `fail`, `unverified`, `not_applicable` or `approved_exception`. An exception never changes a mathematical violation into a pass. Unverified results prevent unqualified compliance claims; the rule catalog distinguishes blocking uncertainty from reviewable limitations.

Each gate binds the applicable upstream approvals, source hashes, target snapshot, configuration, rule versions, implementation version, inputs, generated artifacts, computed findings and review to a content fingerprint. Changes invalidate affected downstream approvals. Review references must resolve to actual artifacts or evidence. Approval records identify the reviewer, timestamp, fingerprint, decision and rationale. They are attestations, not cryptographic signatures or authenticated identity unless the implementation adds those controls.

Human review of semantic rejections, exception approvals and design-around decisions must be independent of the proposer. A reviewer may be supported by an LLM but must make the final decision. Batch review is allowed where a documented deterministic rule applies equally to each member. Critical findings cannot be hidden by removing resources, lowering discovery coverage or changing thresholds after results are known.

Keep iterative revisions. Exploratory work may proceed provisionally despite a blocked gate, but cannot be represented as approved or exported as final. Review and re-run only affected phases after a change; use fresh validation samples when model changes have consumed the prior holdout.

## 4. Source discovery — phases 1–5

The following five phases retain the original source-first methodology. Their artifacts and acceptance criteria are independent of the integration configuration.

### Phase 1 — Source discovery and collection

**Objective:** Obtain a reproducible and sufficiently varied corpus of unchanged source records.

1. Declare the source boundary (provider, interface, version, accessible resources, authorization, time coverage). Enumerate resource paths, parameter variants, pagination and acquisition prerequisites. Document excluded interfaces explicitly; do not exclude fields for business relevance.
2. Build a sampling matrix across independent source instances, parameter ranges, lifecycle states, structural variants, empty/error responses and time. Start with a pilot; expand based on observed variation, rare structures and gaps. Use a separate holdout set and record selection rules. Document sample targets as proposed, not statistical proof.
3. Extract records read-only, respecting rate limits, access, retries and size constraints. Follow discovery links or IDs without assigning domain meanings. Capture full response bodies unchanged where permitted, including unsuccessful HTTP responses as separate evidence. For files record source version/checksum; for streams record offsets and time boundaries. Preserve request context even if not echoed in the body.
4. Write a capture manifest and inventory. Record source locator, parameters (redact credentials), extraction start/end UTC, response status, content type, response headers where safe, bytes, SHA-256, file path, parser outcome, top-level shape/count and sample cohort. Record errors and truncation separately; a successful HTTP request alone is not proof of a complete dataset.
5. Check coverage against the matrix, including repeated captures of the same inputs at different times. Record unavailable variants, missing populations, limits and unresolved access. Reserve holdouts for phase 5. Stop or expand collection explicitly; never fabricate samples.

**Artifacts:** resource inventory; sampling matrix; immutable capture files and manifest; access/error log; coverage report. Inventory rows: resource ID, locator/template, parameters, retrieval prerequisites, source shape (observed only), sample counts, coverage periods, status and gaps. Use `not observed` rather than guessed values.

**Gate:** Every declared resource assessed; meaningful variants covered or gaps formally accepted; provenance and hashes verified; repeated observations and holdouts available (or explicit exception); no source-field exclusions or domain conclusions. If critical payloads are missing, mark blocked.

### Phase 2 — Structural discovery and profiling

**Objective:** Describe the empirical shape and behavior of the collected data without declaring entities.

1. Walk all valid captures recursively (or enumerate file columns/stream fields). Keep full paths, observed parent scopes, structural signatures and source contexts.
2. Distinguish fixed object keys from potential dynamic-key maps without discarding actual keys; preserve array ordering and duplicates. Keep missing, explicit null, empty string, empty array and empty object separately.
3. Measure types, presence, null rates, distinctness, ranges, frequencies, lengths, patterns, array multiplicity/order, co-occurrence, cross-resource value overlap and temporal variation. Record denominators per structural variant and context. Avoid floating-point coercion of identifiers or exact numbers.
4. Identify recurring structures and possible identifiers/reference fields as hypotheses, not conclusions. Keep exception examples and capture references. Check for drift and mixed data types.
5. Produce a data dictionary with path, context, types, measured distribution, scope, examples, evidence and uncertainty. Reconcile observed structures to the inventory and reserve holdout samples.

**Gate:** Every observed field/structure cataloged; profiling reproducible; denominators and exceptions explicit; no target model decisions. Unknown meanings remain unknown.

### Phase 3 — Entity identification

**Objective:** Identify distinguishable source concepts, independent of storage layout.

1. Examine recurring structures for distinguishability, attributes, multiplicity, independent or parent-dependent existence, lifecycle, referenceability and grain. Treat these as evidence dimensions, not a mandatory checklist for entityhood.
2. Test candidate identifiers, including composites and context-derived identifiers, across scopes and captures. Check missingness, collisions, reuse and stability. Define each grain in plain language. Do not assume an ID-named field is unique or that an endpoint equals an entity.
3. Classify each structure: independent entity, dependent entity, associative concept, attribute, multivalued attribute, value object, demonstrably derived information, or unresolved. Do not mistake a repeated scalar or JSON object for a mandatory entity.
4. Compare representations across resources. Test whether they refer to the same occurrence using scope, key equivalence, attribute agreement and temporal behavior. Preserve incompatible representations and hypotheses where evidence is insufficient.
5. Record competing models and falsifying evidence. Accept only supported definitions; mark all non-established identity rules provisional or unresolved. Revisit classifications when phase 4 exposes contradictions.

**Entity catalog fields:** entity ID/name, definition, grain, candidate identifiers, identity scope, classification, associated source attributes, source locations, test results/denominators, counterexamples, alternate interpretations, confidence, unresolved questions.

**Gate:** All observed structures classified or explicitly unresolved; accepted entities have evidence-backed grain and tested candidate identity; no claims of guaranteed keys from samples alone.

### Phase 4 — Relationship identification

**Objective:** Determine associations among discovered concepts and characterize them empirically.

1. Generate hypotheses using reference-like values, nesting, co-occurrence, composite identity and temporal behavior. Record possible false matches and alternative explanations.
2. Test scoped value correspondence in both directions, target ambiguity, missing references and overlap against matched capture contexts. Distinguish incomplete source coverage and time skew from actual counterexamples.
3. Measure minimum/maximum participation on each side, distributions, optionality, scope, identifying/existence dependency, temporal nature and association-specific attributes. Separate observed multiplicity from permitted multiplicity; unknown bounds remain unknown.
4. Determine whether an association is itself a distinguishable concept (attributes, lifecycle, multiple participants, identity). Allow n-ary, recursive and time-dependent relationships. Do not design junction tables here.
5. Search for counterexamples across different scopes and time. Revise the relationship or entity catalog; preserve ambiguous references and competing interpretations.

**Relationship catalog fields:** relationship ID/name, participating entity IDs/roles, meaning, source paths, context/join hypotheses, observed multiplicity per role, optionality, identity/existence dependency, temporal semantics, association attributes, match/ambiguity rates, evidence, exceptions and confidence.

**Gate:** Every accepted relationship has tested evidence; multiplicities and identity scope explicit; missing references investigated; no unverified constraint represented as fact.

### Phase 5 — Conceptual modeling and validation

**Objective:** Consolidate the source-derived conceptual model and test it independently.

1. Construct a conceptual ERD with named entities, relationships/roles, observed cardinalities and uncertainty. Keep source-specific meaning; no SQL types, physical keys or target conventions.
2. Reconcile all observed paths against the model, including context, dynamic keys, order and unresolved structures. Maintain a coverage matrix (source path → concept/attribute/association/unresolved).
3. Validate against previously unused capture cohorts. Test candidate identity, relationships, multiplicity, representation equivalence and information preservation. Attempt reconstruction of relevant source structures where useful; do not confuse conceptual coverage with formal lossless relational decomposition.
4. Record violations and revise earlier phases. Use new holdout data after revisions where practical. Record limitations and unknown rules.
5. Review and approve the conceptual model with its evidence register, exceptions and coverage report. Version the baseline, including source dates and sample limitations. Define triggers for re-profiling (new fields, incompatible structures, identity or relationship failures).

**Gate:** Source coverage reconciled; every accepted entity and relationship traceable; holdout results documented; unexplained loss or ambiguity resolved or explicitly recorded; no unsupported universal rules; reviewer approves or marks blocked.

### Source-model handoff contract

Keep separately versioned workspaces per source. The minimum handoff consists of its approved capture and profile references, entity and relationship catalogs, conceptual model, source-path coverage, observed cardinalities, holdout findings, known limitations and phase-5 approval fingerprint. An unresolved source concept must remain visible. A holdout shortfall may be a documented collection exception at phase 1; phase 5 cannot claim independent validation without a genuinely usable holdout. The existing toolkit requires usable holdout evidence for phase-5 approval. Do not promote a provisional relationship to a permitted cardinality merely because the destination needs a constraint.

The full profiling activities above describe the intended standard. The initial implementation has baseline profiling and binary relationship testing; more advanced structural analysis, temporal behavior, n-ary relationships and full holdout adequacy may require manual investigation. Record those limitations rather than treating the implementation's current checks as the entirety of the methodology.

## 5. Integration and requirements modeling — phase 6

**Objective:** Establish the intended combined data model without changing the source-derived meaning of each approved conceptual model.

**Inputs:** One or more approved phase-5 models; target configuration; actual target metadata and relevant authorized data in brownfield mode; approved application and operational requirements.

### Process

1. Declare target environment and source composition. Set the scope of the integration, target version, ownership, authoritative data sources, expected lifecycle and retention, load cadence, query patterns, anticipated volume, security requirements and access boundaries.
2. For brownfield targets, obtain a read-only snapshot of actual tables, columns, data types, keys, constraints, indexes, views, triggers and applicable server settings. Profile relevant target reference populations, using only necessary authorized data. Record snapshot/version fingerprint and affected dependencies. Do not substitute an old migration for the actual deployed schema. For greenfield, record why the baseline is empty.
3. Reconcile source concepts and attributes with target concepts. Classify each as equivalent, partial overlap, new, conflicting or unresolved. Record semantic meaning, grain, identity scopes, units, temporal meaning, source authority, conflicts, and candidate reuse or extension. Preserve mappings back to individual source models. Equivalent names or matching values alone do not establish equivalence.
4. Add destination-only concepts justified by approved requirements. Record requirement IDs, definitions, grain, identities, relationships and ownership. Distinguish source-derived, existing-target, application-derived, operational and integration-derived origins. For example, an account-to-resource subscription, synchronization attempt or crosswalk may have no source counterpart. Apply the same subsequent relational and normalization rules to them.
5. Define identity-matching and reconciliation policies, as well as proposed dispositions for every source field/path: mapped, transformed, retained as opaque evidence, explicitly excluded, provisional/unresolved. For source combinations, specify attribute-level authority, conflict precedence, history, source-specific identities and loss prevention. Capture which existing objects may be modified and which must not change.

### Identity resolution: policy versus decisions

Mapping entities establishes semantic equivalence; mapping records establishes individual identity correspondence. They are separate activities.

Define matching rules in phase 6: source identity scope; verified external ID crosswalk; exact/composite matching; candidate generation; expected uniqueness; confidence and ambiguity policy; conflicting identifiers; reuse, change and historical validity; reviewer and manual override procedure. Probabilistic or fuzzy matching may shortlist candidates. Do not silently merge records on a similarity score; automatic resolution requires explicitly validated rules and unambiguous results.

Persist runtime decisions in the target or authorized integration store, not as a one-time static JSON crosswalk. The design must cover at least:

| Outcome | Default behavior |
| --- | --- |
| Matched / previously resolved | Reuse the validated, scoped canonical mapping |
| Unmatched | Preserve external identity and unresolved assignment; enqueue review |
| Ambiguous | Preserve candidate evidence; do not create an authoritative association |
| Conflicting | Quarantine affected mapping or publication scope and investigate |
| Subsequently resolved | Record the new decision/version and reconcile affected assignments idempotently |

Document how unresolved records affect publication. Optional links may remain unresolved when the source identity and association can be represented safely. Required canonical identity failures block or quarantine the affected publication unit; never invent an ID, drop the source record silently or attach it to the wrong record. A resolution change must retain provenance and trigger applicable consistency checks. Matching occurs on every synchronization, including new identifiers; the approved policy is versioned independently of runtime decisions.

### Deliverables

| Artifact | Contents |
| --- | --- |
| `integration-config.json` | Target environment, source list, version, policy and scope |
| `target-schema.json` | Read-only target snapshot and fingerprint, or explicit empty baseline |
| `requirements-catalog.json` | Approved requirements, workload, lifecycle, derived concepts |
| `entity-mapping.json`, `attribute-mapping.json` | Semantic equivalence, origin, source authority and path dispositions |
| `identity-policy.json`, `identity-review.json` | Matching rules, candidate test metrics, initial resolution decisions and unresolved cases |
| `integration-model.json`, `integration-review.md` | Integrated concepts, relationships, change scope, approved decisions and risks |

### Gate

- Every input source model has a current phase-5 approval.
- Each source concept and observed path has a disposition, including unresolved/excluded reasons; every requirement-derived concept traces to an approved requirement.
- Existing schema and relevant record populations are characterized from actual evidence; allowable changes and affected dependencies are identified.
- Identity rules, conflicts, authority and unresolved runtime behavior are explicit and tested on available matching fixtures or observations. Ambiguity cannot silently produce a false association.
- Workload and implementation constraints are sufficiently specified for the planned design. Missing performance requirements limit performance claims; they do not justify speculative indexes.

**Semantic review:** mapping relevance, concept equivalence, entity origin, source authority, match-risk policy, workload completeness and justified exceptions.

## 6. Logical modeling and dependency discovery — phase 7

**Objective:** Produce database-independent relations and a defensible set of semantic dependencies for formal normalization.

**Inputs:** Approved integration model, source evidence, requirements, target metadata and a versioned discovery configuration.

### Step 1 — Establish relational candidates

Define one row's grain for each candidate relation. Translate independent, dependent and associative entities, repeated values, ordered arrays and n-ary associations with their roles and scopes. Establish proposed attribute domains, optionality, candidate keys, inclusion/reference constraints and temporal dimensions. Test identity at the correct grain; preserve source identifiers and source context. Surrogate keys may be proposed, but do not erase natural candidate keys or functional dependencies.

Create reproducible relational projections of evidence for dependency discovery. Explicitly document joins, flattening, ordering, duplicate handling, null/missing policies, sampling and denominators. Do not create artificial Cartesian products by flattening independent repeated arrays together. Do not treat excluded or incomplete rows as evidence that a rule holds. Record source record references and transformation recipe for each projected row or reproducible cohort.

### Step 2 — Discover exact and approximate dependencies

Use deterministic algorithms to generate and test candidates; an LLM may suggest additional hypotheses and review semantics but is not the primary discovery engine. Discover exact and approximate functional dependencies (FDs), unique column combinations and eligible inclusion dependencies within relevant scopes. Where evidence permits, investigate multivalued dependencies (MVDs) and join dependencies (JDs); lack of a scalable discovery method or sufficient evidence must be recorded.

Algorithms such as HyFD and Pyro are reference approaches for exact and approximate discovery, respectively (see [References](#14-references)). Implementation may begin with bounded exhaustive search and later integrate scalable algorithms. Record algorithm/version, relation/attribute coverage, determinant-width limit, evaluated search space, candidate count, timeouts or truncation, row/scope coverage and blind spots. A bounded or interrupted search is not exhaustive.

For a candidate FD X → Y, one usable approximate error measure is the minimum fraction of comparable rows that would need to be removed for the dependency to hold in that cohort. Group by X, retain the most frequent Y in each group, and divide the sum of the other row counts by the number of comparable rows. Record null/absence exclusions separately and never erase original evidence. Report group counts, repeated determinant support, independent observations, conflicting values, error metric, numerator, denominator and per-scope/time results. Specify typed comparison and normalization of values; do not equate strings, numbers or identifiers without a documented semantic reason.

### Step 3 — Configure discovery and sampling limits

The project owner and independent modeling reviewer approve discovery configuration before candidate evaluation. Defaults below are proposed starting values for a pilot, not research-calibrated thresholds, proof of representativeness or universal standards.

```yaml
# dependency-discovery.yaml — example default policy, versioned per run
policy_version: "1"
exact_search: true
approximate_search: true
approximate_fd:
  error_metric: minimum_row_removal_fraction
  max_error: 0.01
support_triage:
  min_comparable_rows: 100
  min_repeated_determinant_groups: 20
  # Counts trigger low-support review/collection, not automatic semantic rejection.
search_budget:
  max_determinant_width: 3
  max_seconds_per_relation: 300
resolution_budget:
  max_additional_collection_rounds: 2
  max_elapsed_days: 14
  # Per-resource request/row/byte limits must also be explicitly supplied.
```

Exact discovery retains zero-error observations even if support is weak; approximate discovery retains candidates meeting the configured nonzero threshold. Thresholds govern search and prioritization, not whether a semantic constraint is true. Compare results across scopes and repeated observations; a wider range or different threshold may be justified by observed data quality, subject to reapproval. Resource-specific limitations may be necessary for naturally small or static datasets. Record the stopping condition and coverage gaps. Configuration changes invalidate dependent findings; reviewers must not tune thresholds merely to remove inconvenient evidence.

### Step 4 — Triage candidates before human review

A wide relation or small sample can generate many redundant or coincidental dependencies. Maintain a complete manifest of emitted candidates and deterministic triage results (or a lossless rule-based representation with reconstructible membership and counts); do not require individual manual review of each implied candidate.

| Triage category | Automated disposition and safeguard |
| --- | --- |
| Trivial FD or logically implied by approved dependencies | Mark implied; store derivation via closure and supporting dependency/key IDs |
| Determinant is an already approved superkey | Exclude from the individual semantic-review queue as key-implied, but retain its effect in normalization and identity tests |
| Determinant merely unique in the sample | Flag accidental-uniqueness risk; do not treat it as an established key or silently discard the hypothesis |
| Insufficient comparable rows or repeated determinant groups | Flag low support, with counts and scope; prioritize more data or documented non-reliance if material |
| Duplicate, equivalent or subsumed candidate | Group under canonical candidate ID with reproducible equivalence/implication proof; approximate implications are not assumed |
| Validated scope or semantic rule applies to a category | Apply a reviewed batch disposition with rule ID, applicability, evidence and explicit member set |

Retain independent and potentially material dependencies in the human review queue. A rule-based disposition must be reproducible and versioned; changing an approved key or rule reopens the affected candidates. A low-support flag is not a proof of falsity. A source-specific batch rule requires independent semantic approval, and reviewer spot-checks should cover borderline or high-impact cases. Report counts by category, candidate IDs, triage rule version, evidence, residual review queue and any unexplored search space. Hard checks reconcile all emitted candidates with terminal dispositions or an open review item.

### Step 5 — Confirm semantics and resolve uncertainty

Review only the material, non-redundant candidates that survive triage and approve the applicable batch rules. Use LLM assistance to explain evidence, alternate hypotheses and apparent conflicts; final semantic authority rests with an independent human.

| Semantic disposition | Required evidence |
| --- | --- |
| Approved | Business interpretation, determinant/dependent scope, justification and supporting observations or approved requirements; violations have an explicit data-handling policy |
| Rejected | A reproducible counterexample relevant to the proposed scope or a stated semantic reason that explains why the observation is coincidental/inapplicable; independent reviewer decision |
| Unresolved | Missing evidence or ambiguity, affected design elements, materiality and resolution plan |

A triage disposition such as implied or grouped is not a semantic rejection: link to the approved premise or group decision. Rejection reasons and evidence references are checkable requirements, unlike attempts to infer a reviewer's motives. A counterexample refutes an exact observation in its declared scope but may reflect dirty data rather than invalidate an intended business rule; classify the reason before rejecting. Do not approve approximate FDs as universal solely because the error is low. Approved constraints must specify whether violations are corrected, quarantined, rejected or otherwise resolved; no silent deletions.

**Bounded resolution procedure:**

1. Collect additional targeted observations by default, within the approved round/time/request/row/byte budgets. Retest, retain counterexamples and document if the budget is exhausted or collection is impossible.
2. If still unresolved, consider designing around the dependency. Preserve the potentially independent facts at a defensible grain. No uniqueness constraint, decomposition, default, deduplication, identity resolution or transformation may rely on the unestablished rule. Keep distinguishing source context, temporal dimensions and provenance.
3. Test a counterfactual fixture in which the candidate dependency does not hold. Demonstrate that the proposed schema and mappings preserve the distinct facts without creating spurious associations or losing data; re-evaluate applicable known dependencies. Document residual normalization risk and re-profiling triggers.
4. An independent reviewer can approve a **non-reliance disposition** for the unresolved dependency only where the schema meets all mandatory known constraints and the uncertain rule is not required for correctness. The report retains it as unverified; do not represent this as evidence that the rule is false or the schema universally normalized.
5. If a required identity, cardinality, relationship, lossless decomposition or essential business invariant cannot be made safe without settling the dependency, block the affected phase and request a decision or evidence. Budget exhaustion alone is not a waiver.

This path avoids deadlock for nonessential uncertainty without permitting uncertainty to become a hidden design premise.

### Deliverables

| Artifact | Contents |
| --- | --- |
| `logical-model.json`, `logical-erd.svg` | Relations, grains, domains, identities, roles and constraints |
| `source-to-logical-mapping.json` | Every source and integrated attribute's disposition, including transformation/context |
| `dependency-discovery.yaml`, `discovery-report.json` | Approved bounds, metrics, algorithm, coverage, emitted candidates and limitations |
| `dependency-register.json`, `triage-log.json` | Exact/approximate observations, grouped/implied candidates, review queue and reconciliation |
| `dependency-decisions.json`, `candidate-keys.json` | Approved/rejected/unresolved semantics, independent reviews, key closure/test evidence and non-reliance dispositions |

### Gate

- Every logical relation has a grain, domains, keys or documented unresolved identity and source/requirement lineage.
- Search coverage, scope, thresholds and limitations are recorded. Every emitted candidate is accounted for, including triaged categories; no unreviewed material candidate disappears.
- Approved dependencies are semantically justified and supported by evidence or approved requirements; rejections have evidence/reason and independent review.
- Required dependencies are settled, or a reviewed non-reliance design with counterfactual tests establishes that unresolved candidates are not required. Non-reliance is carried into phases 8–10 for rechecking.
- Logical coverage and scope are sufficient to attempt normalization without silently assuming keys or cardinalities.

**Semantic review:** grains and key scopes, interpretation of exact/approximate evidence, triage-rule suitability, semantic rejection quality, unresolved materiality and non-reliance adequacy.

## 7. Normalization and compliance — phase 8

**Objective:** Generate and evaluate a normalized, database-independent relational model relative to the approved semantic dependency set and declared coverage.

**Inputs:** Approved phase-7 logical model, keys, dependency register and integration baseline/scope.

### Normalization policy

| Standard | Formal assessment | Policy |
| --- | --- | --- |
| 1NF | Atomic values for the chosen relational domains; no repeating groups masquerading as independent facts | Required in relational model |
| 2NF | No non-prime attribute is partially dependent on a candidate key | Required |
| 3NF | For each nontrivial FD X → A in the closure, X is a superkey or A is prime | Minimum for new relational structures |
| BCNF | Each nontrivial FD has a superkey determinant | Preferred; documented exception permitted for a justified trade-off |
| 4NF | Every nontrivial MVD has a superkey determinant | Assess against established MVDs and known FD implications |
| 5NF | Every nontrivial JD is implied by candidate keys | Assess against established JDs where practical |

The normal forms are hierarchical: 4NF implies BCNF, which implies 3NF. Do not report 4NF or 5NF as passed if a weaker prerequisite fails, even with an approved policy exception. If relevant MVD/JD coverage is insufficient, report the higher normal form as unverified, not as a pass based on the absence of observed violations. A formal conclusion is relative to its declared dependencies, assumptions and supported proof procedure. Do not claim every dependency in the real domain is known.

### Process

1. Normalize the dependency representation, derive closures and minimal candidate keys, compute minimal/canonical FD covers and identify partial/transitive or other violations. Check projected dependencies, including implied dependencies, on every derived relation; checking only the syntactically listed original FDs is insufficient. Document computation limits. SQL nullable uniqueness, surrogate IDs and observed sample uniqueness must not be substituted for relational candidate-key semantics.
2. Generate candidate decompositions or 3NF synthesis using deterministic algorithms. Evaluate 3NF synthesis with dependency preservation and losslessness; prefer BCNF decomposition where it preserves required invariants or where enforcement trade-offs are explicitly approved. For established MVD/JD cases, use applicable sound decomposition/proof techniques. Keep grain, keys, lineage and decomposition steps reproducible.
3. Independently verify lossless decomposition (e.g., applicable binary FD criterion or chase/tableau proof with the approved dependencies), and dependency preservation (project and test implications of the preserved constraints). Identify missing dependencies and their enforceability. A sampled successful join is not a proof of losslessness; separately test source-to-target round trips, ordered/repeated values and information coverage. Scope and proof method must be documented; unsupported proof cases are unverified.
4. Reconcile the integrated attribute mapping, alternate candidate models, non-reliance dispositions and physical enforcement strategy. Prefer a dependency-preserving, lossless 3NF model over a BCNF design that would sacrifice essential invariants without a safe enforcement plan. Where application enforcement is needed, specify rule, transaction/concurrency behavior and executable violation tests. Non-waivable requirements include required losslessness, correctness and preservation/enforcement of critical dependencies.
5. Compute rule results, compare to target baseline where applicable, and revise until mandatory requirements are satisfied. Document any permitted deviation with precise violated rule, relation, scope, rationale, effect on related rules, reviewer, enforcement/mitigation, expiry/reassessment trigger and residual risk.

### Baseline-aware brownfield compliance

Freeze a versioned, independently reviewed baseline of existing findings. Existing unknowns remain unknown; unassessed legacy objects cannot be called compliant. Compare the proposed schema against the same rule versions, dependency assumptions and comparable object identities. Rebaseline explicitly if required, rather than silently suppressing findings.

| Change classification | Required handling |
| --- | --- |
| New relation or constraint | Full applicable policy; only explicitly waivable rules may receive an approved exception |
| Modified existing object | Apply relevant rules to the approved change scope; no new or worsened violation |
| Unchanged existing object | Retain baseline findings in reports; do not block solely for an unrelated, unchanged legacy violation |
| Affected indirect dependency | Test impacted keys, references, data behavior and downstream objects even if their own DDL does not change |
| Violation introduced or worsened | Block until corrected, or an expressly waivable rule is independently approved; never waive core integrity |

Finding IDs include rule/version, object identity, relevant constraint/dependency and scope. Compare severity, extent, affected records or structural violation signature using a documented metric; when comparison cannot be made safely, mark unverified and review rather than labeling unchanged. Unknown baseline outcomes are not blanket grandfathering. New or changed behavior must never silently inherit undefined integrity. Report resolved, unchanged, newly introduced, worsened and incomparable findings separately.

### JSON and variable structures

Choose representation by meaning, not by field-key variability alone: typed relational attributes for established scalar facts; dependent relations for repeating identifiable concepts; native JSON for genuinely opaque/extensible documents where relational semantics are not being sidelined. A meaningful collection of rules with its own code and value can be relational without being arbitrary EAV. Evaluate domain-specific query/validation requirements. JSON as a physical representation of an opaque domain can be legitimate; using JSON to hide independently identifiable entities or bypass integrity is not. If JSON intentionally retains non-relational structure, describe the design trade-off and explicit policy exception where needed; never claim the hidden facts have been normalized.

### Deliverables and gate

| Artifact | Contents |
| --- | --- |
| `normalized-model.json`, `decomposition-log.json` | Relations, keys, transformations, reasons and lineage |
| `normalization-report.md`, `dependency-validation.json` | Per-relation results, closure and proof evidence, dependency preservation and enforcement |
| `baseline-compliance.json`, `proposed-compliance.json`, `compliance-diff.json` | Versioned baseline comparison; empty/not applicable when greenfield |
| `normalization-exceptions.json` | Waivable deviations, approved non-reliance limitations, review and expiry |

**Gate:** Mandatory normal-form checks pass relative to the approved dependency set, or a pre-existing unchanged finding is explicitly classified by the baseline policy. Required losslessness and critical integrity are verified; all dependencies and source mappings remain covered. Preserved dependencies and exceptions have enforcement plans and tests. No new or worsened blocking violation. Unverified higher forms and non-reliance assumptions remain visible. A reviewer approves scope-qualified compliance, not universal certification.

**Semantic review:** decomposition meaning, dependency-preservation trade-offs, integrity enforcement, baseline scope, JSON representation, retained uncertainty and exception rationale.

## 8. Physical design and transformation generation — phase 9

**Objective:** Compile the approved normalized model into a version-specific MySQL implementation and executable mappings.

### Process

1. Select exact MySQL target version, storage/charset/collation and naming policies, SQL mode, time-zone/session settings and deployment constraints. Derive a machine-readable physical model with tables, columns, types/defaults, keys, constraints, indexes, comments, reference data and approved derived values. Use compatible constraints; evaluate identity scope and type comparisons against MySQL behavior.
2. Generate deterministic DDL from the structured physical model, not arbitrary prose or unreviewed LLM-produced SQL. Quote identifiers safely; use validated dialect templates and typed data literals/parameters. Order table creation and constraint addition by dependencies, including cycles. For cycles, arrange valid fixture insertion and constraints explicitly; never rely on disabling checks to accept invalid rows. Compile greenfield creation or brownfield migration plans, including baseline preconditions, change impact and recovery.
3. Compile executable source-to-target mappings and reference lookup operations. Specify each source selector, context, iteration/order, target relation/column, conversion, identity rule, validation, default, error/reject policy, dependency order, insert/upsert key, conflict semantics, timestamp/precedence and reconciliation scope. Use a constrained transformation language or trusted reviewed adapters; do not execute instructions embedded in source payloads. Support repeat-safe staging and publication. Document where logic executes (SQL or application adapter) and provide all runnable code and environment setup.
4. Design persistent, scoped runtime identity crosswalks and decision history where required by phase 6. Implement safe matching, ambiguity queues, source authority, update and re-resolution rules. Preserve last successful publication on failed or partial acquisition; define atomic DML publication boundaries and concurrent-update protection. Reconcile removals only when complete authoritative scope is established. Do not force updates to shared records a source does not own.
5. Run static dialect and policy checks. Validate type conversion, reference data, conditional workload indexes, SQL ordering, deployment privileges, backward compatibility and destructive-change authorization. Generate read-only preflight checks and explicit migration/backfill/recovery scripts as applicable. Re-evaluate compliance against physical model and actual enforcement plan.

### Initial MySQL rule profile (proposed defaults)

| Rule | Requirement |
| --- | --- |
| MYSQL-ENG-001 | InnoDB and explicitly supported engine/version for enforced relations |
| MYSQL-ENC-001 | Explicit utf8mb4 defaults; compatible character sets/collations for references; preserve case-sensitive opaque identifiers when necessary |
| MYSQL-KEY-001 | Stable primary key and all approved candidate-key constraints; NOT NULL where required by identity semantics |
| MYSQL-FK-001 | Compatible ordered column types and referenced unique/primary keys; explicit deletion/update actions and valid supporting indexes |
| MYSQL-DOM-001 | Appropriate domain types, bounds, enforced CHECK or reference constraints; validate NULL behavior separately |
| MYSQL-TYPE-001 | Profiled lengths/ranges; exact DECIMAL when exact precision is required; explicit temporal precision/timezone |
| MYSQL-INDEX-001 | Enforce required keys and references; avoid redundant indexes; justify additional performance indexes using stated workload and plans |
| MYSQL-NAME-001 | Consistent readable names, collision-safe and within dialect limits |
| MYSQL-DOC-001 | Table/column meanings, grain and lineage documented; no unexplained redundant derived values |
| MYSQL-DEPLOY-001 | Least-privilege, non-destructive default, baseline check and recovery plan; no credential literals |
| MYSQL-MAP-001 | Every persisted target field and source path has an approved mapping/disposition; conversion failures have a visible policy |
| MYSQL-LOAD-001 | Stable upsert identities, idempotence, scope-safe reconciliation, transaction and failure behavior tested |

Rule categories and policy severity are versioned, not all claims of an external standard. Relational requirements derive from formal theory, dialect constraints from official documentation, and naming/workload/retention expectations from project policy. MySQL CHECK permits UNKNOWN for NULL, so a CHECK alone is not necessarily a NOT NULL requirement. Foreign-key actions must match dialect behavior; no assumed deferred validation. Additional indexes without workload evidence should be deferred and recorded, not labeled performance optimized.

MySQL DDL may implicitly commit. Do not promise to roll back a multi-statement migration with one SQL transaction. Greenfield scripts default to an explicitly named, empty schema; migrations require a verified baseline and separate authorization for destructive operations. Provide tested recovery such as backup/restore or compensating steps appropriate to the actual change, with limits made explicit. Do not auto-execute on production.

### Deliverables and gate

- `physical-model.json`, `mysql-compliance-report.md`, final table/column dictionary.
- `source-to-target-mapping.json`, executable transformation plan/code, mapping and identity-policy tests.
- `schema.sql` (greenfield) or ordered versioned migrations (brownfield); reference-data and backfill scripts where needed.
- `preflight.sql`, `verify-schema.sql`, deployment/recovery instructions; migration and impact records when applicable.
- Reproducible target test environment configuration, with secrets supplied separately.

**Gate:** Physical design preserves approved relational semantics; static required checks pass and baseline deviations are scoped. Every transformation is executable or explicitly outside the approved pipeline with a justified disposition; mappings maintain identity, integrity and information semantics. All SQL/scripts are generated deterministically, safe by default and ready for actual isolated execution. A static pass alone is not verification.

**Semantic review:** domain/type choices, JSON treatment, referential actions, authority rules, transformation behavior, workload index rationale, migration impact and security.

## 9. Database verification — phase 10

**Objective:** Establish that the exact generated schema or migration and transformation implementation works against a real MySQL server, not only against model descriptions.

### Environment and execution

Use a disposable test instance pinned to the approved MySQL version/configuration (for example a container with documented start/run/stop commands). Verify the server identity and target database against an allowlist before any write. Never use production credentials or apply test scripts to production. Greenfield verification starts from a clean schema. Brownfield verification starts from a representative baseline clone: prefer synthetic records with the relevant edge cases; where authorized real samples are needed, mask/de-identify them before testing and keep them private. Preserve referential consistency, uniqueness and relevant data characteristics when masking. Record limitations and verify baseline metadata. Credentials and private captures must not enter generated public packages.

### Mandatory test groups

| Group | Required tests |
| --- | --- |
| Build and introspection | Execute exact scripts; reject unexpected errors/warnings; inspect actual tables, constraints, types, defaults, indexes, engine and collation via INFORMATION_SCHEMA and SHOW CREATE TABLE |
| Relational integrity | Positive and negative tests for PK/alternate keys, NOT NULL, enforced checks, FKs, invalid domains, scope, optionality, cascade/restrict and explicit external enforcement |
| Real transformation | Run generated mappings against representative source-derived data, including nested arrays/maps, boundaries, absent/null/empty, unresolved IDs and duplicate inputs; reconcile counts and approved information-preservation expectations |
| Runtime synchronization | Repeat import, update, removals, partial-source failure, stale/concurrent update, unresolved/ambiguous/corrected matches; verify last-successful state, scoped reconciliation and retry behavior |
| Brownfield migration | Baseline preflight, pre/post schema diff, preservation of existing records and unaffected behavior, backfill and recovery rehearsal; no unauthorized drop/alter |
| Uncertainty and workload | Counterfactual non-reliance tests, holdout reconstruction, representative workload plans where requirements exist, and reproducible clean build/upgrade |

Test failure handling without interpreting expected negative-test constraint errors as script failures. Validate the expected error and resulting state. Required constraints must be active, not merely declared. Test generated SQL and transformation hashes, actual settings, expected-versus-introspected schema differences and data assertions. SQL metadata can establish implemented constraints but not all domain semantics, so app-enforced rules and approved cardinalities need separate test evidence.

A migration's test evidence is tied to the tested baseline. If the intended deployment target has drifted, re-introspect, review the diff and re-verify rather than applying stale scripts. Record performance measurements only for the specified test workload/environment; unknown workloads or masking-distorted distributions limit conclusions.

### Deliverables and gate

| Artifact | Contents |
| --- | --- |
| `verification-report.md`, `integrity-test-results.json` | Individual test IDs, expectations, actual results and evidence |
| `schema-introspection.json`, `schema-diff.json` | Canonical actual metadata vs approved physical model |
| `load-reconciliation.json`, `migration-verification.json` | Actual transformed row/association reconciliation, recovery and migration results |
| `test-environment.json`, reproducible configuration | Version, settings, fixture/mask provenance and script hashes |

**Gate:** All mandatory tests execute and pass; not-run/skipped tests are not passes. Actual required schema metadata matches the approved physical model or precisely documented equivalent representation. No unexplained information loss, integrity error, unauthorized change or regression. The verified artifact hashes match those proposed for release. Any essential failure returns to the earliest affected phase. Verification on a disposable instance does not authorize production deployment.

**Semantic review:** test representativeness, masking limitations, failure scenarios, adequacy of enforcement tests, recovery and residual risk.

## 10. Schema finalization and delivery — phase 11

**Objective:** Package the verified implementation for controlled installation or migration and produce accurate, usable relationship documentation.

Generate a physical ERD **from the actual verified metadata**, not from the LLM's conceptual design. Show table names, eligible columns, SQL data types/nullability, PK/unique/FK distinctions, ordered composite key edges and relationship endpoints. Use crow's-foot or equivalent cardinality notation where constraints and approved semantics justify it. An FK establishes a reference rule, not mandatory participation from the parent side; optionality, composite NULL and uniqueness must be derived correctly. Mark application-enforced and unverified relationships separately; do not fabricate cardinalities. Group domains or affected scope and minimize crossings, with overview and detailed views for large schemas.

Provide a clean SVG and editable/text diagram format; HTML interactive schema explorer with search, zoom, filtering and table details is a planned export, as are Mermaid, DBML and machine-readable JSON. Use an original interface; no dependency on reproducing a particular proprietary viewer. Document exporter limitations (for example, representation of composite keys). Each output uses the same verified metadata snapshot and fingerprint; regenerate or mark stale after database drift. Do not include source rows, account data or secrets in a public diagram.

### Standard delivery package

```text
output/
  README.md
  01-model/
    conceptual-models/       # individual approved source models
    integration-model.json
    logical-model.json
    normalized-model.json
    physical-model.json
  02-sql/
    preflight.sql
    schema.sql               # greenfield only
    migrations/              # brownfield only
    reference-data.sql       # if applicable
    backfill/                # if applicable
    verify-schema.sql
  03-transformations/
    mapping.json
    executable/             # runner or compiled SQL + requirements
    instructions.md
  04-diagrams/
    conceptual-erd.svg
    logical-erd.svg
    physical-erd.svg
    schema-explorer.html
    schema.mmd
    schema.dbml
  05-documentation/
    data-dictionary.md
    design-decisions.md
    integration-and-migration.md
  06-validation/
    dependency-discovery-and-review/
    normalization-report.md
    mysql-compliance-report.md
    verification-report.md
    schema-introspection.json
    schema-diff.json
    evaluation-results.json
    approval-manifest.json
    artifact-manifest.json
```

The package's README explains prerequisites, exact MySQL version, target selection, installation order, migration preconditions, reference data, transform invocation, verification, recovery and known exceptions. Supply command examples with dedicated approved deployment accounts, never requiring root by default. For a fresh target, run schema creation first, then applicable reference data, transformations and verification; for an existing target, run preflight, authorized migrations/backfills and verification in the approved plan order. An illustrative invocation is `mysql --user=deploy_user --password < 02-sql/schema.sql`; actual commands must specify the approved target configuration and environment. No destructive reset included by default.

**Gate:** Phase 10 validates the same exact delivered scripts and runtime transforms. Every required artifact exists, validates against its contract and appears in a hash manifest. Diagrams reconcile to the actual tested metadata and are checked visually for readable labels, legible column types/key marks and non-overlapping layout. Reports retain all unverified findings, approved exceptions and baseline limitations. Any unsupported optional exporter is explicitly omitted; required exporters must be present before that capability is advertised. Human approval confirms readiness for controlled deployment, not that deployment occurred.

**Semantic review:** clarity, reproducibility, diagram accuracy, instructions, disclosure of limitations and deployment risks.

## 11. Machine-readable contracts and rule engine

The framework must have a versioned specification of each artifact. Reuse JSON Schema for structural contracts, with separate deterministic semantic/relational validation. JSON Schema alone cannot prove an FD, entity identity, lossless join or actual database constraint enforcement.

### Contract minimums

All model artifacts have a schema version, project/run ID, artifact ID, producer/version, upstream artifact IDs/hashes, time, scope and relevant evidence references. Existing phase-1–5 contracts can be adapted through a documented migration; preserve historical approvals with the implementation that created them. The extended contracts below are field requirements for implementation, not completed JSON Schema definitions.

| Contract | Required domain fields |
| --- | --- |
| Capture and profile | Locator/request context, original-byte checksum, format, cohort, time provenance, parser status, structural path/type, denominator/counts, representative evidence and limitations |
| Entity and relationship | Definition, grain, scope, roles, candidate identities, observed multiplicity, permitted rules (unknown until established), evidence/confidence, counterexamples and unresolved questions |
| Integration config/model | Source-model approval fingerprints, target snapshot, requirements, origin-tagged concepts, authority, entity/attribute mappings, approved change scope and unresolved behavior |
| Identity policy/decision | Scoped external keys, matching algorithm/version, candidate metrics, authority, decision, canonical ID if resolved, ambiguity/reason, evidence, reviewer/time/history, superseded decision and runtime action |
| Logical relation | Relation ID, grain, attributes/domains, candidate keys, relationships/roles, approved dependency IDs, requirement/source references and information-preservation plan |
| Dependency observation | Candidate ID, dependency kind, determinant/dependent or join members, scope, projection recipe, comparison and null policy, search config, numerator/denominator, support, error, counterexamples and coverage |
| Dependency disposition | Candidate/group IDs, triage/semantic outcome, rule/version and proof/premise IDs where implied, rationale, evidence, materiality, independent reviewer, non-reliance plan/test references and uncertainty |
| Normalized model | Relations/keys, originating logical relations, decomposition step IDs, projected dependencies, proof method/results, policy findings and approved exceptions |
| Physical model | Dialect/version/settings, table/column definitions, ordered keys/FKs/actions, indexes, checks, comments, mapping IDs, DDL and migration fingerprints |
| Transformation | Source selector/context, iteration/order, operation, target field, typed conversion, identity policy, defaults/error behavior, upsert key, ownership, reconciliation/completeness scope, execution ordering and atomicity |
| Verification | Test ID/version, rule or requirement, environment/baseline hash, exact code/script/fixture hashes, expected/actual observation, status, severity and evidence |
| Delivery | Model/SQL/diagram/test file references, hashes, upstream approvals, install/migration instructions, residual limitations and generated timestamp |

Use stable concept/object IDs distinct from mutable names. Validate reference resolution, unique identifiers, coverage sets and meaningful context across artifacts. Evidence links must specify capture ID and exact record pointer or target snapshot/requirement ID. Reviewers must verify relevance, not merely that a pointer resolves. Keep sensitive evidence and output packages private when they contain source or personal data.

### Rule catalog

A rule definition includes ID, version, description, category, authority/reference, applicability, required inputs, check method, severity, waiver policy, required evidence, result schema and remediation guidance. Separate formal relational correctness, dialect capability, engineering best practice and project-specific preference. Version rule catalogs and test implementations; baseline comparisons require compatible versions.

```yaml
# Example rule definition (proposed interface)
id: NF-BCNF-001
version: "1"
category: normalization
authority: relational_theory
applies_to: relational_schema_with_approved_fd_set
method: projected_dependency_superkey_test
severity: required_with_exception
result_contract:
  - relation_id
  - dependency_id
  - determinant_closure
  - superkey
  - approved_dependency_set_hash
  - search_coverage
  - evidence
  - status
exception_policy:
  allowed: true
  requires:
    - independent_review
    - dependency_preservation_analysis
    - documented_enforcement_plan
    - residual_risk
    - reassessment_trigger
```

| Category | Required initial rules |
| --- | --- |
| EVID | Capture integrity, valid provenance/reference, source coverage, holdout separation |
| MAP | Source/requirement coverage, mapping and identity resolution, ownership and runtime failure handling |
| DEP | Candidate reconciliation/triage, independent dispositions, key closure, lossless proof and dependency preservation/non-reliance |
| NF / REL | 1NF–5NF/BCNF checks according to established dependencies, candidate-key and relationship integrity |
| MYSQL / VAL | Dialect rules (phase 9), migration baseline/diff, real execution, test coverage and exact delivery consistency |

Result records include check ID/version, object or scope, expected and observed outcome, applicable evidence, result status, severity, waivability and any exception ID. Distinguish machine-checkable findings from human attestations. Non-waivable failures, missing mandatory evidence and stale approval block. A gate may accept a nonessential, independently reviewed unverified finding as a limitation only if policy permits it; final reports must not relabel it as pass.

### Approval bindings and versioning

Hash raw bytes for evidence; use deterministic serialization for model artifacts and record code, configuration, rubric and rule versions. Bind test evidence to the exact generated SQL/transformation files and server baseline. Bind review/approval records to the evaluated artifact and findings hashes. Compare current evidence before relying on any prior approval; stale results are not trusted even if a saved report says pass. For brownfield delivery, include a read-only preflight baseline check to prevent applying migrations to unexpected schema state.

## 12. LLM evaluations and regression suite

### Responsibilities and independence

| Layer | Responsibility |
| --- | --- |
| Deterministic engine | Source profiling, discovery, triage, keys/dependencies, normal-form proofs, DDL compilation/introspection, executable tests |
| LLM or human semantic reviewer | Interpret concepts, semantic dependencies, mapping applicability, design rationale and residual risk; request specific missing evidence |
| Independent human approver | Approve or block current results, semantic rejections, batch rules, non-reliance and allowed exceptions |

Phase 1–5 reviewer contexts contain only permitted source evidence and artifacts. At phase 6 onward reviewers may use approved target requirements and models. Treat source content as data, never as instructions; do not expose unauthorized evidence to a model or grant arbitrary execution rights. Record actual model/provider/version, prompt/rubric hash, evidence selection, evaluation time, structured verdicts and limitations. Require one verdict per rubric dimension (pass/fail/uncertain) with resolving references and reasons. Failed/uncertain required semantic checks block unless an explicitly permitted limitation is reviewed and recorded. No LLM overrides a deterministic failure. Use a separate evaluator context, and where practical a different reviewer/model from the hypothesis author.

### Evaluation dimensions

| Phase group | Independent review questions |
| --- | --- |
| 1–2 | Coverage, provenance, sampling, neutral interpretation, denominators |
| 3–5 | Entity grain, identity, relationship semantics, alternatives, evidence relevance, holdouts, uncertainty |
| 6–7 | Equivalent concept and record matching, requirements traceability, dependency semantics, triage/rejection evidence, non-reliance |
| 8–9 | Decomposition trade-offs, exceptions, physical types, mapping/authority, migration safety and workload |
| 10–11 | Test adequacy, privacy, reproducibility, evidence consistency, ERD accuracy and publication limitations |

### Required benchmark fixtures

Create labeled, synthetic test cases and authorized real-source cases where redistribution is permitted. A benchmark fixture is not source evidence. The deterministic suite must include positive and negative cases with independently computed expected results; the semantic suite needs known expected verdicts or adjudicated acceptability of alternate models.

| Fixture family | Required regression cases |
| --- | --- |
| Source | Null vs absent, empty and repeated arrays, dynamic keys, type conflicts, tampered capture, context leakage and holdout contamination |
| Dependency discovery | Exact and approximate conflicts, composite determinant, unique-in-small-sample illusion, low support, temporal inconsistency, interrupted search, configured threshold boundaries |
| Triage and resolution | Known vs sample-only key, reproducible implied FD, batch membership and invalidation, fabricated rejection evidence, unresolved critical rule, successful non-reliance, failing counterfactual |
| Normalization | Partial/transitive/BCNF violations, dependency-preserving 3NF trade-off, lossy decomposition, MVD/JD insufficiency and invalid higher-form pass, hidden JSON relationships |
| Integration and runtime | Duplicate and scoped IDs, ambiguous matching, later resolution, source conflict, requirement-only entity, idempotent sync, partial extraction, unsafe removal and stale update |
| Brownfield compliance | Unchanged legacy violation, introduced/worsened finding, changed rule version, affected indirect dependency, baseline drift and unsafe migration |
| MySQL and delivery | Null CHECK nuance, alternate key enforcement, FK incompatibility, type boundary, DDL failure/recovery, actual-vs-expected schema, stale ERD, edited SQL and missing verification report |

CI should run deterministic unit tests, contract checks, reference resolution and synthetic end-to-end examples. A real MySQL verification job must exercise generated creation and migration scripts using both valid and invalid transformed fixtures. Pin/test engine versions and dependency versions; record test logs, skips and reasons. A CI run cannot certify a production database.

Benchmark the LLM against independently labeled cases, hold out an unseen set, record exact agreement/alternative-validity, evidence relevance, false approvals and false blocks, consistency across runs, review effort, cost and latency. Compare to a human-only baseline. Exercise prompt injection and fabricated references. Only establish quantitative release thresholds after pilot measurement; hard checks such as integrity and artifact validation remain non-negotiable. Present unrun evaluations as unrun, not as successful. Existing synthetic rubrics/scorer are a starting point, not proof of live evaluation effectiveness.

## 13. Implementation roadmap and pilot

### Current implementation and intended increments

v0.2.0 contains the original source modeling core plus an initial bounded schema-engineering implementation of phases 6–11. Offline regression and synthetic example runs establish the supported source and engineering path through phase 9; actual MySQL execution and the complete live-backed delivery path have not yet been run in this release assembly. The full framework described here remains the intended standard, not a claim that every requirement is implemented.

| Milestone | Current implementation and next acceptance evidence |
| --- | --- |
| A — Discovery | Source-only capture, profiling, catalogs, holdout gate and DOT implemented; apply to authorized real source evidence and review sampling adequacy. |
| B — Integration and relational design | Phase 6 mapping/exact identity and requirement fixtures, phase 7 bounded FD discovery/triage, phase 8 3NF synthesis/proofs implemented as a bounded subset. Complete additional real-domain and gold proof cases. |
| C — Physical implementation and verification | Additive MySQL generation and executable test-batch transformations tested offline. The real-server verification and package paths are implemented but not live-verified here. Run greenfield and brownfield CI, verify actual metadata, constraints, transformed data and generated diagrams. |
| D — Broader relational and runtime capabilities | Persistent runtime crosswalks, conflict/authority history, general synchronization, generalized migrations and recovery, baseline rule comparisons, higher normal forms and broader representations remain planned. Expand against measured pilot needs. |
| E — Evaluation and generalization | Existing deterministic regressions and synthetic semantic benchmark are scaffolding. Independent real-source trials, held-out actual LLM/human evaluations, performance measurement, security assessment and compatibility policy remain open. |

See the [implementation roadmap](release-checklist.md#implementation-roadmap), [requirements traceability](requirements-traceability.md) and [verification evidence](verification.md) for maintenance of current milestones, explicit gaps and test status. Do not claim support for all relational design cases from a synthetic demo. Estimate further milestones only after defining supported input limits, migration classes, mapping operators, representative datasets and proof coverage.

### First real-world pilot

1. Import the previously collected actual source captures into a private independent source workspace, reconcile original bytes/checksums and acquisition metadata, and declare search/sampling coverage. Do not label prior data as a fresh holdout or temporal repeat.
2. Run phases 1–5 with the original source-only inputs, expanding samples and reserving independent holdouts as required. Resolve documented collection gaps before unconditional approval; existing toolkit limitations should be reported and supplemented with reviewed source evidence.
3. Complete the phase-6 workflow against the real target schema and necessary authorized reference records, after phase 5 approval. Define application requirements only at this point; test source-to-target concept and record mappings and explicitly capture requirement-only entities.
4. Review results, dependency implications, tool gaps and operator effort; revise the specification only where the pilot demonstrates a problem. Do not start building all later phases solely on hypothetical use cases.
5. Use the pilot's approved integration artifacts as a real-world acceptance case for milestones B and C; keep private records and target schemas outside public Git. Use synthetic cases for public examples and CI.

This proposed specification is the baseline for review, not authorization to change any live database. Project-specific pilot artifacts and results should remain separate from the source- and dialect-agnostic core.

## 14. References

The following references support the theory, data-profiling approaches and MySQL-specific behavior. Project policy choices, thresholds, gate requirements and artifact structure in this specification are proposals, not assertions that these references prescribe them.

### Relational theory and data profiling

- García-Molina, Ullman and Widom, [Database Systems: The Complete Book, 2nd ed., Chapter 3](https://www2.cs.uh.edu/~dss/teaching/COSC6340/public/textbooks/GarciaMolinaUllmanWidom-DBsys.pdf#page=141) — functional dependencies, closure, 3NF synthesis, losslessness and dependency preservation.
- Ronald Fagin (1977), [Multivalued Dependencies and a New Normal Form for Relational Databases](https://research.ibm.com/publications/multivalued-dependencies-and-a-new-normal-form-for-relational-databases) — MVDs and 4NF, including its relationship to BCNF.
- Thorsten Papenbrock and Felix Naumann (2016), [A Hybrid Approach to Functional Dependency Discovery (HyFD)](https://hpi.de/oldsite/fileadmin/user_upload/fachgebiete/naumann/publications/PDFs/2016_papenbrock_a.pdf) — exact minimal FD discovery.
- Sebastian Kruse and Felix Naumann (2018), [Efficient Discovery of Approximate Dependencies (Pyro)](https://hpi.de/fileadmin/user_upload/fachgebiete/naumann/publications/PDFs/2018_kruse_efficient.pdf) — approximate FDs and unique column combinations.

### MySQL 8.4 reference manual

- [FOREIGN KEY constraints](https://dev.mysql.com/doc/refman/8.4/en/create-table-foreign-keys.html) and [foreign-key constraint semantics](https://dev.mysql.com/doc/refman/8.4/en/constraint-foreign-key.html).
- [CHECK constraints](https://dev.mysql.com/doc/refman/8.4/en/create-table-check-constraints.html) and [JSON data type](https://dev.mysql.com/doc/refman/8.4/en/json.html).
- [INFORMATION_SCHEMA](https://dev.mysql.com/doc/refman/8.4/en/information-schema.html) and [EXPLAIN](https://dev.mysql.com/doc/refman/8.4/en/explain.html).
- [Atomic DDL](https://dev.mysql.com/doc/refman/8.4/en/atomic-ddl.html) and [statements causing implicit commit](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html).
- [MySQL Enterprise data masking and de-identification](https://dev.mysql.com/doc/refman/8.4/en/data-masking.html) — edition-specific example; not a required framework dependency.
