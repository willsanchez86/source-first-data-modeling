# Source-First Data Modeling

Discover the entities, identities, and relationships in a data source before designing a database schema.

Source-First Data Modeling (SFDM) is a Python toolkit for data engineers and architects who need to understand unfamiliar data. It combines reproducible data analysis, evidence-backed modeling, and human approval at each stage. It works independently of your application, target database, and choice of language model.

## Why source-first?

A JSON response or CSV export shows how data is delivered, not necessarily how it should be modeled. An ID may only be unique within a particular context. Two fields with matching values may not represent the same thing. Nested objects may be independent entities, attributes, or relationships.

SFDM helps you investigate those questions using actual source records, rather than starting with an existing schema or assumptions about the domain. The result is a conceptual data model with a documented trail of evidence, decisions, and unresolved questions.

## How it works

```mermaid
flowchart TD
    A[1. Collect source data] --> B[2. Profile structures]
    B --> C[3. Identify entities]
    C --> D[4. Test relationships]
    D --> E[5. Validate the conceptual model]
    E -.-> F[Logical and physical schema design]
```

| Phase | Output |
| --- | --- |
| 1. Discovery and collection | Source inventory, raw captures, and provenance |
| 2. Structural profiling | Data dictionary with measured characteristics |
| 3. Entity identification | Entity catalog with grain and candidate identities |
| 4. Relationship identification | Relationship catalog with observed cardinalities |
| 5. Conceptual model validation | Model, holdout checks, and conceptual diagram |

Each phase has automated checks and an explicit human approval. Semantic review can be human-only or assisted by an external LLM. Failed checks and outdated approvals prevent progression. Observations from a sample are never treated as proof of universal business rules.

## Features

- **Source evidence:** preserve original bytes from JSON, NDJSON, CSV, and explicit public HTTPS GET requests, with provenance and SHA-256 integrity checks.
- **Structural profiling:** measure types, missingness, nulls, distinct values, nested structures, array duplicates, and more without assuming a data model.
- **Modeling tests:** evaluate candidate keys, scoped references, and observed cardinalities against source records.
- **Quality gates:** validate artifacts against JSON Schema, recompute measurements, bind reviews and approvals to current evidence, and test against reserved holdout data.
- **LLM-assisted review:** use versioned review prompts, evidence references, and an offline evaluation benchmark without depending on a particular model provider.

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
| [Framework](docs/framework.md) | Methodology, evidence rules, and phase acceptance criteria |
| [Source adapters](docs/adapters.md) | Supported formats and adding new sources |
| [Evaluations](docs/evaluations.md) | LLM review, benchmark scoring, and calibration |
| [Architecture](docs/architecture.md) | Package internals, contracts, gates, and limitations |
| [Verification](docs/verification.md) | Tests performed and what they establish |
| [Roadmap and release checklist](docs/release-checklist.md) | Validation priorities and publication checks |

## Scope and limitations

The toolkit is designed for source discovery and conceptual modeling, not production ETL, SQL schema generation, or database normalization. The current implementation processes local exports and individual public HTTPS GETs; use authorized external collectors for authenticated APIs, pagination, databases, and streams.

The workflow has been tested with synthetic data. Independent validation across real-world domains, live LLM evaluation, performance benchmarking, and production security assessment remain open work. See [verification](docs/verification.md) and [implementation boundaries](docs/architecture.md#current-limitations).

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
