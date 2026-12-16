# Source-First Data Modeling

Discover source entities and relationships, design normalized relational schemas, and verify MySQL creation or additive migration scripts before delivery.

Source-First Data Modeling (SFDM) is a Python toolkit for data engineers and architects who need to understand unfamiliar data. It combines reproducible data analysis, evidence-backed modeling, and human approval at each stage. Source discovery is independent of your application, target database, and choice of language model. The optional schema-engineering workflow currently targets MySQL 8.4.

## Why source-first?

A JSON response or CSV export shows how data is delivered, not necessarily how it should be modeled. An ID may only be unique within a particular context. Two fields with matching values may not represent the same thing. Nested objects may be independent entities, attributes, or relationships.

SFDM helps you investigate those questions using actual source records, rather than starting with an existing schema or assumptions about the domain. The result is an evidence-backed conceptual model that can feed a gated integration, normalization and MySQL verification workflow.

## How it works

```mermaid
flowchart TD
    A[1. Collect source data] --> B[2. Profile structures]
    B --> C[3. Identify entities]
    C --> D[4. Test relationships]
    D --> E[5. Validate the conceptual model]
    E --> F[6. Integrate source models]
    F --> G[7. Discover dependencies]
    G --> H[8. Normalize relations]
    H --> I[9. Compile MySQL and transforms]
    I --> J[10. Verify in MySQL]
    J --> K[11. Generate verified ERD and delivery package]
```

| Phase | Output |
| --- | --- |
| 1. Discovery and collection | Source inventory, raw captures, and provenance |
| 2. Structural profiling | Data dictionary with measured characteristics |
| 3. Entity identification | Entity catalog with grain and candidate identities |
| 4. Relationship identification | Relationship catalog with observed cardinalities |
| 5. Conceptual model validation | Model, holdout checks, and conceptual diagram |
| 6. Integration | Source-to-logical mapping, requirements and exact identity rules |
| 7. Dependency discovery | Deterministic exact/approximate candidates and dispositions |
| 8. Normalization | Bounded 3NF synthesis, BCNF report, losslessness and dependency preservation |
| 9. Physical design | MySQL DDL, executable test transforms and expected metadata |
| 10. MySQL verification | Real disposable-instance tests, metadata and test reports |
| 11. Delivery | Verified physical ERD, schema explorer and SQL package |

The phase gates have automated checks and require explicit human approval. Semantic review can be human-only or assisted by an external LLM. Failed checks and outdated approvals prevent progression. Observations from a sample are never treated as proof of universal business rules.

## Implementation and verification status

| Phases | Capability | Current evidence |
| --- | --- | --- |
| 1–5 | Source modeling | Implemented; offline synthetic tests passed |
| 6–7 | Source/target integration and bounded FD discovery | Implemented for supported exact mappings and candidate review; offline tested |
| 8–9 | 3NF synthesis, physical MySQL DDL and fixture transforms | Implemented within documented proof/type and additive migration limits; offline tested |
| 10 | Actual MySQL execution and constraint verification | Implemented; real-instance CI scenarios supplied, not yet run here |
| 11 | Metadata-derived ERD, HTML explorer and release candidate | Implemented; complete live-backed package awaits phase 10 |

The current release passed 24 offline tests and validates 14 JSON Schema contracts. The synthetic workflow reaches phase 9; phases 10–11 correctly block without a current actual MySQL verification result. No live LLM review, real-domain generalization or production-safety claim is made.

See [verification results](docs/verification.md) and [requirements traceability](docs/requirements-traceability.md) for the boundary between the full specification, executable code and demonstrated evidence.

## Features

- **Source evidence:** preserve original bytes from JSON, NDJSON, CSV, and explicit public HTTPS GET requests, with provenance and SHA-256 integrity checks.
- **Profiling and modeling tests:** measure types, missingness, nulls, distinct values, nested structures and array duplicates; evaluate candidate keys, scoped references and observed cardinalities against source records.
- **Quality gates:** validate artifacts against JSON Schema, recompute measurements, bind reviews and approvals to current evidence, and test against reserved holdout data.
- **LLM-assisted review:** use versioned review prompts, evidence references, and an offline evaluation benchmark without depending on a particular model provider.
- **Relational engineering:** build explicit multi-source mappings, review deterministic FD candidates, synthesize bounded 3NF relations, compile additive MySQL DDL and transform test fixtures; verify and package on a disposable server.

## Quick start

**Requirements:** Python 3.10 or later. No API key, database, or LLM account is needed to run the example. Installation may require access to Python package dependencies.

From the repository root, create a virtual environment and install the package:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install .
```

On Windows PowerShell, activate the environment with `.venv\Scripts\Activate.ps1` instead.

Run the included example:

```bash
python examples/run_demo.py --workspace workspace-demo
sfdm -w workspace-demo status
```

Expected result:

```text
Phase 1: APPROVED (current)
Phase 2: APPROVED (current)
Phase 3: APPROVED (current)
Phase 4: APPROVED (current)
Phase 5: APPROVED (current)
```

The demo uses synthetic JSON and CSV data and scripted review attestations. It runs all five gates without calling an LLM or performing an actual human review. Explore the resulting JSON artifacts and `workspace-demo/artifacts/conceptual.dot`. To render the diagram, install Graphviz and run:

```bash
dot -Tsvg workspace-demo/artifacts/conceptual.dot -o conceptual.svg
```

Use a fresh workspace for each demo run.

## Generate a normalized MySQL schema

After installation, run the synthetic engineering demo:

```bash
python examples/run_engineering_demo.py --workspace workspace-engineering-demo
sfdm -w workspace-engineering-demo/integration engineer status
```

The offline demo generates `workspace-engineering-demo/integration/artifacts/schema.sql` and passes the first nine gates on synthetic evidence. Phases 10–11 require real MySQL execution. To run those, install the optional MySQL connector with `python -m pip install '.[mysql]'`, install Graphviz, and follow the [engineering guide](docs/engineering.md). Use a disposable test database; no production deployment is automated.

## Use your own data

Create a workspace and declare the source resources, sampling targets, and review mode in its `plan.json`. Start with the [example plan](examples/plan.template.json).

```bash
sfdm -w workspace-my-source init
```

After declaring a resource named `records`, import an authorized original export:

```bash
sfdm -w workspace-my-source capture-file export.json --resource records --locator "records export"
```

Collect representative samples, repeat observations, and separate holdouts before running the first gate:

```bash
sfdm -w workspace-my-source gate 1
```

Follow the [user guide](docs/user-guide.md) to complete reviews and approvals, generate a profile, identify entities, test relationships, and validate the model. The framework does not infer a complete model automatically; you or an external modeling assistant author and review the catalogs.

## Documentation

| Guide | What it covers |
| --- | --- |
| [User guide](docs/user-guide.md) | Installation, commands, and the full five-phase workflow |
| [Framework](docs/framework.md) | Source-only methodology, evidence rules, and phase 1–5 acceptance criteria |
| [Engineering guide](docs/engineering.md) | Executable phases 6–11, configuration, MySQL and boundaries |
| [Consolidated specification](docs/framework-specification.md) | End-to-end design target and requirements not yet fully implemented |
| [Source adapters](docs/adapters.md) | Supported formats and adding new sources |
| [Evaluations](docs/evaluations.md) | LLM review, benchmark scoring, and calibration |
| [Architecture](docs/architecture.md) | Both workflow subsystems, module responsibilities, contracts, gates and limitations |
| [Requirements traceability](docs/requirements-traceability.md) | Requirement-to-code/rule/test coverage and explicit remaining gaps |
| [Verification](docs/verification.md) | Tests performed and what they establish |
| [Roadmap and release checklist](docs/release-checklist.md) | Validation priorities and publication checks |

## Scope and limitations

The toolkit includes source discovery and an initial bounded relational schema-engineering implementation. It generates 3NF relations relative to reviewed functional dependencies, with a BCNF report and unverified 4NF/5NF status. It supports additive brownfield changes, exact identity lookups and multiple source models; it is not a production synchronization engine or universal normalization certificate. The current acquisition implementation processes local exports and individual public HTTPS GETs; use authorized external collectors for authenticated APIs, pagination, databases, and streams.

The offline workflow has been tested with synthetic data. Actual MySQL verification is implemented but was not run during assembly of this release; CI includes greenfield and additive brownfield jobs to execute it. Independent real-world validation, live LLM evaluation, performance benchmarking, and production security assessment remain open work. See [verification](docs/verification.md), [implementation boundaries](docs/architecture.md#current-limitations) and the [roadmap](docs/release-checklist.md).

Keep raw records, credentials, private workspaces, and review packets outside public Git. See [security and responsible use](SECURITY.md).

## Contributing

Issues, reproducible synthetic examples, and pull requests are welcome. For questions or bugs, open a GitHub issue in this repository without including private source data. See [CONTRIBUTING.md](CONTRIBUTING.md) for the development workflow and [community conduct](CODE_OF_CONDUCT.md) for participation guidelines.

To run the regression suite locally:

```bash
python -m pip install -e .
python -m unittest discover -s tests -v
```

## License

See [LICENSE](LICENSE) for the included MIT license text.
