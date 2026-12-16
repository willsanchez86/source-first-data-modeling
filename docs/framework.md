# Source-First Data Discovery & Conceptual Modeling Framework

A reusable methodology for understanding unfamiliar data before designing a relational schema.

## 1. Purpose and applicability

Use this framework when onboarding an unfamiliar source or reassessing an existing source. The goal is to discover the concepts, identity, grain (what one occurrence represents), and relationships supported by the source itself. Start here before designing a relational schema. It applies to REST/GraphQL APIs, files, database extracts and event streams. Adapt collection mechanics to the interface; retain the evidence and approval gates.

This framework ends at a validated **source conceptual model**, not a production schema or ingestion contract. It is the first stage of a wider ETL design lifecycle. Logical modeling, normalization and physical design follow separately.

## 2. Governing rules

- **Evidence isolation:** Actual source records are the sole evidence for domain conclusions in this phase. Existing application schemas, product requirements, other providers, prior designs and domain assumptions are excluded. Provider documentation may establish retrieval mechanics, parameters, rate limits and access restrictions; its example records are not empirical samples.
- **No premature design:** No target tables, foreign keys, canonical identifiers, normalization decisions, persistence selection or source-to-target mappings during these five phases. Source parameters and field names may guide investigation but do not establish an entity or relationship.
- **Traceability:** Every observation references an immutable capture ID, source location, record path and applicable request context. Record analysis code/version, denominator, coverage and exceptions for reproducibility.
- **Preserve uncertainty:** Finite observations do not prove allowed business rules. Separate measured facts, supported interpretations, provisional hypotheses and unresolved questions. Never turn missing evidence into a negative conclusion. Distinguish sample uniqueness from guaranteed uniqueness, observed from permitted cardinality, and empty/null/absent/error from each other.
- **Preserve information:** Retain source representation, including nesting, order, repeated values, exact numeric lexemes where relevant, dynamic keys and context outside the payload. Do not silently deduplicate, coerce types, discard fields or overwrite earlier observations. Raw collection is a controlled discovery evidence store, not a decision about production retention. Limit access and retention, respect provider limits and authorization, and redact only separately derived sharing copies. Do not collect secrets unnecessarily.

## 3. Workflow and phase gates

For each phase, follow the activities, produce the required artifacts, and check the acceptance criteria. The [user guide](user-guide.md) shows how to run the toolkit; this specification also covers activities that require human judgment.

| Phase | Activity | Required output | Approval question |
|---|---|---|---|
| 1 | Discovery and collection | Source inventory, capture manifest, sampling matrix, raw evidence | Do we have sufficient actual records and documented gaps? |
| 2 | Structural discovery and profiling | Empirical source data dictionary and profiling results | Have all observed structures been measured without imposing a model? |
| 3 | Entity identification | Evidence-backed entity catalog | Are identity, grain and structure classifications defensible? |
| 4 | Relationship identification | Evidence-backed relationship catalog | Are the associations, scope and observed multiplicities defensible? |
| 5 | Conceptual modeling and validation | Source conceptual ERD, coverage matrix and validation report | Does the model explain independent source samples without unexplained loss? |

Entity discovery and relationship discovery may require iteration between phases 3 and 4. Keep revisions and evidence; do not force an early entity decision to survive contradictory relationship evidence. A blocked gate prevents downstream approval, but exploratory work may be clearly labeled provisional. Use a reviewer other than the model author when practical.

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

## 4. Handoff to relational schema engineering

After approval, introduce application requirements, existing systems and cross-source integration constraints in a separate design stage. The companion [engineering workflow](engineering.md) implements a bounded version of phases 6–11 of the [consolidated specification](framework-specification.md); this source-only methodology remains independent of that extension. Derive the logical model by testing functional, multivalued and join dependencies against domain semantics; document candidate keys, lossless decomposition and dependency preservation. Target 3NF/BCNF and assess higher normal forms where dependencies warrant them. Then select MySQL types, constraints, indexes, load strategies and migrations. Verify integrity, source-to-target coverage and operational behavior separately. Sample-based discovery alone cannot certify normal forms or standards compliance.

## 5. Reusable artifact layout

```text
source-discovery/<source>/<version>/
  01-inventory/       # resource inventory, sampling plan, manifest, evidence
  02-profile/         # dictionary, profiling code and output
  03-entities/        # entity catalog and hypothesis tests
  04-relationships/   # relationship catalog and hypothesis tests
  05-model/           # conceptual ERD, holdout results, coverage and review
```

Suggested status vocabulary: `not started`, `in progress`, `blocked`, `ready for review`, `approved`. Evidence statuses: `observed`, `supported interpretation`, `provisional`, `unresolved`, `contradicted`. Use explicit exceptions rather than treating incomplete discovery as approval.
