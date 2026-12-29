# Source-First Data Modeling

A methodology and Python toolkit (`sfdm`) for designing a normalized MySQL schema from unfamiliar data, such as an API response or a CSV export. You work out what the data means from its actual records before looking at any application requirement or existing database. The toolkit measures the data, tests each modeling claim you make against it, and blocks progress until the evidence is sound and a named person approves.

**The toolkit does not design the model for you.** You, or an LLM you run yourself, write the entities, relationships and table mappings. The toolkit checks them, then does the mechanical work: normalizing the tables, generating the SQL and testing it in MySQL.

| Part | What it does | Status |
| --- | --- | --- |
| Source modeling (phases 1–5) | Captures and profiles source data, tests your entities and relationships, and validates them on reserved data | Working; tested on synthetic data |
| Schema engineering (phases 6–9) | Checks your table mapping, finds column dependencies, normalizes to third normal form (3NF) and generates MySQL | Working within [stated limits](#what-will-block-you); tested on synthetic data |
| MySQL verification and delivery (phases 10–11) | Runs the generated SQL on a disposable MySQL 8.4 server, tests it, and packages the SQL, diagram and reports | Working; both CI scenarios passed on MySQL 8.4.13 |
| Real-data use | Confirms the workflow on unrelated real sources | **Not done yet** |

The current version is 0.2.0. It has no production loader and never deploys to a live database.

## Contents

Subsections are collapsed. Select a subsection heading to expand it.

- [Get started](#get-started)
  - [Run the offline example](#run-the-offline-example)
  - [Use your own data](#use-your-own-data)
- [1. Framework design](#1-framework-design)
  - [The eleven phases](#the-eleven-phases)
  - [The evidence boundary](#the-evidence-boundary)
  - [Who does what](#who-does-what)
  - [One relationship from file to foreign key](#one-relationship-from-file-to-foreign-key)
  - [Why it was designed this way](#why-it-was-designed-this-way)
- [2. Source modeling](#2-source-modeling)
  - [Collecting and profiling](#collecting-and-profiling)
  - [Testing entities and relationships](#testing-entities-and-relationships)
  - [Validating on reserved data](#validating-on-reserved-data)
- [3. Schema engineering](#3-schema-engineering)
  - [Mapping sources to tables](#mapping-sources-to-tables)
  - [Finding column dependencies](#finding-column-dependencies)
  - [Normalizing to 3NF](#normalizing-to-3nf)
  - [Generating and testing MySQL](#generating-and-testing-mysql)
  - [The delivery package](#the-delivery-package)
  - [Adding to an existing database](#adding-to-an-existing-database)
- [4. Review and approval](#4-review-and-approval)
  - [How a gate works](#how-a-gate-works)
  - [What happens when something changes](#what-happens-when-something-changes)
  - [Using an LLM reviewer](#using-an-llm-reviewer)
- [5. Evidence and limitations](#5-evidence-and-limitations)
  - [What has been tested](#what-has-been-tested)
  - [What will block you](#what-will-block-you)
  - [What is not built](#what-is-not-built)
- [Develop and maintain the repository](#develop-and-maintain-the-repository)
  - [Repository layout](#repository-layout)
  - [Documentation](#documentation)
- [License](#license)

## Get started

<details open>
<summary><h3 id="run-the-offline-example" style="display:inline-block;margin:0">Run the offline example</h3></summary>

You need **Python 3.10 or later**. The example uses invented weather station data and needs no database, API key or LLM. From the repository root:

~~~sh
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install .
python examples/run_engineering_demo.py --workspace workspace-demo
sfdm -w workspace-demo/source status
sfdm -w workspace-demo/integration engineer status
~~~

Phases 1–9 should show `APPROVED (current)`. Phases 10 and 11 show `NOT APPROVED` because they need a real MySQL server. Open `workspace-demo/integration/artifacts/schema.sql` to see the generated tables.

The example runs without input because its entities, mappings and approvals are written into the scripts in [`examples/`](examples/). With your own data, you supply those. Use a new workspace folder for each run.

</details>

<details>
<summary><h3 id="use-your-own-data" style="display:inline-block;margin:0">Use your own data</h3></summary>

Each source gets its own workspace, a private folder that holds the captured data, your modeling files and the approvals.

1. Run `sfdm -w workspace-my-source init`, then edit `plan.json` to list the resources you will collect. [`plan.template.json`](examples/plan.template.json) shows the format.
2. Import original exports with `capture-file`, or fetch a public HTTPS address with `capture-http`.
3. Work through phases 1–5 using the [user guide](docs/user-guide.md).
4. To build a schema, continue with phases 6–11 in the [engineering guide](docs/engineering.md).

Workspaces contain raw data. Keep them out of public Git.

</details>

The following sections explain how the workflow is designed, what happens in each phase and how far to trust the result. Examples use the included station and reading data unless stated otherwise.

[Back to top](#source-first-data-modeling)

## 1. Framework design

<details>
<summary><h3 id="the-eleven-phases" style="display:inline-block;margin:0">The eleven phases</h3></summary>

| Phase | Question it answers | You provide | The toolkit produces |
| --- | --- | --- | --- |
| **1. Collect** | Is there enough evidence? | `plan.json` and original source files | Stored originals with hashes, coverage check |
| **2. Profile** | What is actually in the data? | Review only | `profile.json`: types, nulls, distinct counts, missing fields |
| **3. Entities** | What real things does it describe? | `entities.json` | Results of testing your proposed keys |
| **4. Relationships** | How do those things connect? | `relationships.json` | Match counts in both directions |
| **5. Conceptual model** | Does the model hold on data it has not seen? | `model.json` | Differences found in the reserved data, conceptual diagram |
| **6. Integration** | Which source fields go into which tables? | `integration.json` | Check that every field is accounted for |
| **7. Dependencies** | Which columns determine other columns? | `dependency-decisions.json` | Candidate dependencies with supporting counts |
| **8. Normalization** | Are the tables free of avoidable repetition? | Review only | 3NF tables with proofs |
| **9. Physical design** | What is the exact SQL? | Review only | `schema.sql` or `migration.sql`, and test rows |
| **10. MySQL verification** | Does it work on a real server? | A disposable MySQL 8.4 database | Test results and the actual deployed structure |
| **11. Delivery** | Does the package match what was tested? | Review only | Diagram, schema explorer, SQL, reports and hashes |

Every phase ends at a **gate**: automated checks must pass, and then a named person must approve. You can stop after phase 5 if you only need to understand a source.

</details>

<details>
<summary><h3 id="the-evidence-boundary" style="display:inline-block;margin:0">The evidence boundary</h3></summary>

Phases 1–5 allow only the source's own records as evidence. Existing schemas, product requirements, other providers and assumptions about the subject are excluded. Provider documentation may explain how to retrieve data, but not what the data means.

From phase 6, requirements and an existing database may be introduced. They can add tables and constraints, but they cannot rewrite the approved source model. If new source evidence contradicts that model, you return to the earlier phase and approve it again.

The toolkit enforces the order of phases and withholds reserved data until phase 4 is approved. It cannot detect outside knowledge that an author uses without saying so. Reviewers have to watch for that.

</details>

<details>
<summary><h3 id="who-does-what" style="display:inline-block;margin:0">Who does what</h3></summary>

| Step | You or your LLM | Toolkit |
| --- | --- | --- |
| Measure the data | | ✓ |
| Decide what the entities are and what one record of each represents | ✓ | |
| Test whether proposed keys are unique | | ✓ |
| Decide how entities relate | ✓ | |
| Test whether related values match | | ✓ |
| Choose the starting tables, columns, types and foreign keys | ✓ | |
| Find columns that appear to determine others | | ✓ |
| Decide which of those dependencies are real rules | ✓ | |
| Split tables, generate SQL, test it in MySQL and draw the diagram | | ✓ |
| Approve each phase | ✓ (a person) | |

The toolkit never calls an LLM. Profiling reports facts such as distinct counts, but it does not suggest keys or relationships.

</details>

<details>
<summary><h3 id="one-relationship-from-file-to-foreign-key" style="display:inline-block;margin:0">One relationship from file to foreign key</h3></summary>

The example data has a JSON file of stations and a CSV file of readings. Each reading contains a `station_id`.

```mermaid
flowchart TD
    A["Phase 2: profile<br/>station_id has 6 values, 2 distinct"] --> B["Phase 3: you propose keys<br/>station id and reading_id test as unique"]
    B --> C["Phase 4: you propose the relationship<br/>all 6 readings match one station"]
    C --> D["Phase 5: reserved data<br/>the match still holds"]
    D --> E["Phase 6: you map the tables<br/>and declare the foreign key"]
    E --> F["Phase 9: generated SQL<br/>reading.station_id references station.id"]
    F --> G["Phase 10: MySQL<br/>rejects a reading for an unknown station"]
```

At phase 4, the toolkit reports that each reading matches exactly one station and each station matches one or two readings. It records those as **observed** counts. Whether a station may have no readings stays `unknown`, because a sample cannot settle what the source allows.

</details>

<details>
<summary><h3 id="why-it-was-designed-this-way" style="display:inline-block;margin:0">Why it was designed this way</h3></summary>

| Choice | Instead of | Reason |
| --- | --- | --- |
| Start from source records | Starting from an existing schema or assumptions | The layout of a response shows how data is delivered, not necessarily how it should be modeled. |
| Recalculate results at every gate | Trusting saved reports | A saved report does not prove the current state. |
| Keep observed and permitted rules separate | Treating a sample as a rule | An ID that is unique in the sample may not be unique everywhere. |
| Block on conflicts and unclear matches | Guessing which value wins | A guess would become an unsupported fact in the schema. |
| Draw the final diagram from the tested database | Drawing it from the design | The diagram shows what MySQL actually created. |

</details>

*References: [Source methodology](docs/framework.md), [architecture](docs/architecture.md), [full specification](docs/framework-specification.md).*

[Back to top](#source-first-data-modeling)

## 2. Source modeling

<details>
<summary><h3 id="collecting-and-profiling" style="display:inline-block;margin:0">Collecting and profiling</h3></summary>

The toolkit reads JSON, NDJSON (one JSON record per line) and CSV files, and can make a single request to a public HTTPS address. Each file can be up to 32 MiB. It does not handle logins, paging, databases or streams. Export from those yourself, then import the files.

Original bytes are stored unchanged with a SHA-256 hash. Each capture belongs to one of three groups:

| Group | Purpose |
| --- | --- |
| Discovery | The data you build the model from |
| Repeat | The same request at a later, known time, to show what changes |
| Holdout | Data reserved to test the finished model in phase 5 |

Profiling lists every field path found in the discovery and repeat data. It counts missing, null and empty values separately, and it never treats `1`, `"1"` and `true` as equal. In the example, it finds that `meta` is null in two of four station records and an object in the other two.

</details>

<details>
<summary><h3 id="testing-entities-and-relationships" style="display:inline-block;margin:0">Testing entities and relationships</h3></summary>

An entity entry states what one record represents, which fields identify it, how confident you are and which records support it. Every profiled path must be classified or marked unresolved.

This key test asks whether `id` is unique within each captured file:

```json
{
  "id": "local-key",
  "selector": { "resource": "stations", "pattern": "/*" },
  "fields": ["/id"],
  "scope": ["$capture"]
}
```

Save it as a file and, once phase 2 is approved, run `sfdm -w WORKSPACE test-key FILE`. For the example data, the result is 4 records, 0 missing, 0 duplicates and `observed_unique: true`.

**Scope matters.** The same stations appear in both the discovery and repeat files, so `id` would show duplicates if tested across all files at once.

An entity can be marked `supported` only if at least one proposed key is unique in the data. A relationship can be marked `supported` only if both entities are supported and records match in both directions. Anything weaker can stay in the model as provisional or unresolved.

</details>

<details>
<summary><h3 id="validating-on-reserved-data" style="display:inline-block;margin:0">Validating on reserved data</h3></summary>

Phase 5 repeats the key and relationship tests on the holdout data and compares its structure with what you modeled. It reports:

- new fields or data types, and fields that are newly missing;
- modeled fields that never appear in the holdout data;
- keys that are no longer unique;
- relationships with new unmatched records or different match counts.

You must resolve each difference or record a reason for accepting it. An unexplained difference blocks the gate.

Files must differ from the discovery and repeat data to count as holdout data. The toolkit cannot judge whether the sample is representative, or whether the author has already seen it.

</details>

*References: [User guide](docs/user-guide.md), [source formats](docs/adapters.md), [profiling and tests](src/source_first/analysis.py), [source gates](src/source_first/gates.py).*

[Back to top](#source-first-data-modeling)

## 3. Schema engineering

<details>
<summary><h3 id="mapping-sources-to-tables" style="display:inline-block;margin:0">Mapping sources to tables</h3></summary>

`integration.json` defines the starting tables: what one row represents, the typed columns, the keys, the foreign keys and where each value comes from. It can combine several approved sources.

Every source entity and field needs one of three outcomes: **map** it to a column, **retain** it only in the raw data, or **exclude** it with a reason. An unresolved field blocks the gate, so nothing disappears unnoticed. In the example, station `meta` and `tags` are retained and do not become columns.

Tables that come from a requirement, not the source, must name that requirement and include test rows.

</details>

<details>
<summary><h3 id="finding-column-dependencies" style="display:inline-block;margin:0">Finding column dependencies</h3></summary>

A **functional dependency** means one set of columns determines another: if `station_id` determines `station_label`, every row with the same station ID has the same label. Normalization relies on knowing which dependencies are real.

The toolkit tests combinations of up to three columns by default. It keeps dependencies that hold in at least 99% of rows and sorts them:

| Category | Meaning | Your action |
| --- | --- | --- |
| `key_implied` | Follows from a key you declared | None |
| `sample_unique` | Holds only because no value repeats in the sample | Decide individually or as a reviewed batch |
| `low_support` | Holds, but on fewer than 100 rows or 20 repeated groups | Decide individually or as a reviewed batch |
| `review` | Holds with enough repeated evidence to deserve a closer look | Decide individually |

You approve a dependency as a real rule, reject it with a reason or counterexample, or record that the design does not rely on it. You cannot approve one that the data contradicts, even by a single row.

In the example, `label` appears to determine a station's `id`. The scripted review rejects this as a coincidence, because two stations could share a name.

</details>

<details>
<summary><h3 id="normalizing-to-3nf" style="display:inline-block;margin:0">Normalizing to 3NF</h3></summary>

Third normal form removes facts that depend on something other than the table's key. Suppose the readings also contained the station's name:

| Before: `reading` | After |
| --- | --- |
| `reading_id` (key), `station_id`, `station_label`, `value` | `reading_1`: `station_id` (key), `station_label` |
| | `reading_2`: `reading_id` (key), `station_id`, `value` |

Once `station_id` → `station_label` is approved, the toolkit makes this split and adds a foreign key from `reading_2` to `reading_1`. Generated names are numbered, not descriptive. This is a modified version of the example; the included one does not need a split.

For every result, the toolkit proves that:

- the split tables can be joined back without losing or inventing rows;
- every approved dependency can still be checked within a single table;
- rejoining the test rows reproduces the original mapped facts.

It also reports Boyce–Codd normal form (BCNF), a stricter version of 3NF. A table that meets 3NF but not BCNF needs a written reason. Fourth and fifth normal forms are reported as `unverified`.

> [!IMPORTANT]
> **The proof is only as good as the dependencies you approve.** If you reject a real rule or miss one, the tables can pass as 3NF and still repeat facts.

</details>

<details>
<summary><h3 id="generating-and-testing-mysql" style="display:inline-block;margin:0">Generating and testing MySQL</h3></summary>

Phase 9 writes `CREATE TABLE` statements with primary keys, unique keys, foreign keys and checks on Boolean columns. The same model always produces the same SQL. Phase 10 runs that exact SQL on a database you supply.

~~~sh
python -m pip install '.[mysql]'
export SFDM_MYSQL_USER=... SFDM_MYSQL_PASSWORD=...
sfdm -w workspace-integration engineer verify --database sfdm_test_lab --confirm-test-db sfdm_test_lab
~~~

It checks that:

- the tables MySQL created match the design;
- the mapped rows load, and loading them again changes nothing;
- MySQL rejects duplicate keys, missing values, unknown references and invalid Booleans;
- the stored rows equal the input rows.

> [!WARNING]
> Use only a disposable database. A failed run can leave tables behind, and the toolkit does not remove them. It accepts only local servers and database names that start with `sfdm_test_`.

To see phases 10 and 11 with the example data, install Graphviz, create an empty `sfdm_test_lab` database, set the same variables and run the example in a new workspace with `--verify-database sfdm_test_lab`.

</details>

<details>
<summary><h3 id="the-delivery-package" style="display:inline-block;margin:0">The delivery package</h3></summary>

Phase 11 writes a `release/` folder:

| File | Contents |
| --- | --- |
| `schema.sql` or `migration.sql` | The exact SQL that was tested |
| `physical-erd.svg`, `physical-erd.dot` | Table diagram drawn from the tested database |
| `schema-explorer.html` | Local page for browsing and filtering tables |
| `source-to-target-mapping.json` | Where each source field went |
| `normalization-report.json`, `mysql-verification.json` | Proofs and test results |
| `deployed-schema.json` | The structure MySQL reported |
| `README.md`, `manifest.json` | Package notes and file hashes |

The diagram requires Graphviz. Install it before packaging: if it is missing, packaging stops partway and refuses to run again until you move the `release/` folder.

</details>

<details>
<summary><h3 id="adding-to-an-existing-database" style="display:inline-block;margin:0">Adding to an existing database</h3></summary>

The toolkit can add new tables beside existing ones. It takes a read-only snapshot of the current structure, lets new tables reference existing keys and produces `migration.sql`. It never changes or writes to an existing table.

An identity rule can match a source value to an existing record, such as a station code to a station already in the database. The match must be exact and on a unique column. A value with no match, or more than one, blocks the phase. You supply the existing records to match against, and phase 10 confirms them in the database.

Verification runs on a disposable copy with the same structure, and fails if that structure differs from the snapshot. Databases that contain views, triggers, routines or events are not supported.

</details>

*References: [Engineering guide](docs/engineering.md), [normalization](src/source_first/engineering/relational.py), [SQL generation and tests](src/source_first/engineering/mysql.py), [packaging](src/source_first/engineering/export.py).*

[Back to top](#source-first-data-modeling)

## 4. Review and approval

<details>
<summary><h3 id="how-a-gate-works" style="display:inline-block;margin:0">How a gate works</h3></summary>

```mermaid
flowchart TD
    A["Your files and earlier approvals"] --> B["Recalculate every check"]
    B -->|a check fails| X["Blocked: fix the cause"]
    B -->|all pass| C{"LLM-assisted mode?"}
    C -->|yes| D["Import a review<br/>covering every criterion"]
    C -->|no| E["Named person approves"]
    D -->|fail or uncertain| X
    D -->|all pass| E
    E --> F["Next phase opens"]
    X --> A
```

~~~sh
sfdm -w workspace-my-source gate 1
sfdm -w workspace-my-source approve 1 --reviewer "Name" --note "What was reviewed and accepted"
~~~

A reviewer cannot override a failed check. Some phase 1 coverage gaps, such as a missing repeat capture, can be accepted by recording a reason and the remaining risk in `plan.json`.

From phase 3, the reviewer's name must differ from the author's. Names are typed, not authenticated, so this relies on honest use.

</details>

<details>
<summary><h3 id="what-happens-when-something-changes" style="display:inline-block;margin:0">What happens when something changes</h3></summary>

Each approval is tied to a hash of everything it depended on: the data, your files, the toolkit's own code and the previous approval. If any of these change, that approval and every later one stop being valid.

For example, adding a capture after phase 5 is approved invalidates phases 1–5 and every schema phase built on them. Editing the generated `schema.sql` by hand blocks phase 9 until it is regenerated. Upgrading the toolkit also requires new approvals.

The hashes detect accidental changes. They do not protect against someone who can rewrite both the files and the approvals.

</details>

<details>
<summary><h3 id="using-an-llm-reviewer" style="display:inline-block;margin:0">Using an LLM reviewer</h3></summary>

An LLM can critique work that has passed the automated checks. You export a review packet, run the model yourself and import its answer as JSON. Each criterion is marked `pass`, `fail` or `uncertain`, with a reason and references.

The toolkit confirms that the review covers every criterion, matches the current files and cites evidence that exists. It cannot confirm that the evidence is relevant or the judgment is right. A `fail` or `uncertain` blocks the phase, and a `pass` never replaces human approval.

New source workspaces default to `llm-assisted`, and new schema workspaces default to `human-only`. Set `review_mode` in `plan.json` or `integration.json` to change this. Packets can contain private field names, so check what you are allowed to share.

</details>

*References: [Evaluations](docs/evaluations.md), [review criteria for phases 1–5](src/source_first/prompts/), [schema gates](src/source_first/engineering/workflow.py), [security](SECURITY.md).*

[Back to top](#source-first-data-modeling)

## 5. Evidence and limitations

<details>
<summary><h3 id="what-has-been-tested" style="display:inline-block;margin:0">What has been tested</h3></summary>

| Evidence | What it establishes |
| --- | --- |
| 24 automated tests, passing on Linux and Windows with Python 3.10–3.13 | The tested behaviors work, including blocking altered files, outdated approvals and missing decisions. |
| Both example workflows | Phases 1–9 run from start to finish on a few invented records. |
| [CI run of December 16, 2026](https://github.com/willsanchez86/source-first-data-modeling/actions/runs/49936883235) on MySQL 8.4.13 | All 11 phases pass for one new database and one existing database, using the example data. |

Several documents in `docs/` were written before that run and still describe MySQL verification as not run.

**Not yet established:** results on real data, behavior on large inputs, the accuracy of any LLM reviewer, and security. The repository includes 16 review cases for scoring an LLM, but no model has been scored.

The [traceability matrix](docs/requirements-traceability.md) compares the code with the full specification. Of 62 requirement groups, 24 are implemented, 34 are partial, 3 are planned and 1 is left to the operator.

</details>

<details>
<summary><h3 id="what-will-block-you" style="display:inline-block;margin:0">What will block you</h3></summary>

These are the limits most likely to matter with real data:

| Situation | What happens |
| --- | --- |
| **Empty values** | A mapped field missing from any record blocks phase 7, as does a null in a required column. Declaring the column nullable does not help: nullable columns block phase 8. |
| **Values that change over time** | If a record's mapped value differs between captures, the conflict blocks phase 7, or phase 8 if the difference is in holdout data. |
| **Date, datetime or Boolean key columns** | Phase 10 can fail because the toolkit cannot create test values for these types. One case is a table keyed by station and day that also references `station`. |
| **A foreign key on a column that a split keeps in both tables** | Phase 8 blocks as ambiguous. In the split shown above, declaring `station_id` as a reference to `station` causes this. |
| **Wide tables** | More than 10 columns in a starting table blocks phase 6. |
| **Tables that reference themselves or each other in a loop** | Phase 9 blocks. |
| **Existing keys of other types** | New tables can reference only supported types. `INT`, unsigned and `CHAR` keys do not qualify, and text keys must use the `utf8mb4_0900_bin` collation, which is not MySQL's default. |

Supported column types are `BIGINT`, `BOOLEAN`, `VARCHAR` up to 1024, `DECIMAL`, `DATE` and `DATETIME(6)` without a time zone.

</details>

<details>
<summary><h3 id="what-is-not-built" style="display:inline-block;margin:0">What is not built</h3></summary>

- Suggesting entities, keys, relationships or mappings from the data.
- Loading production data, or keeping a database in sync with its source.
- Changing existing tables, moving existing data or rolling back a migration.
- Choosing indexes for performance. Only those required by keys and foreign keys are created.
- Checking fourth or fifth normal form.
- Databases other than MySQL 8.4.

The [roadmap](docs/release-checklist.md#implementation-roadmap) covers planned work.

</details>

[Back to top](#source-first-data-modeling)

## Develop and maintain the repository

Install in editable mode and run the same offline checks as [CI](.github/workflows/ci.yml):

~~~sh
python -m pip install -e .
python -m unittest discover -s tests -v
python examples/run_demo.py --workspace workspace-check-source
python examples/run_engineering_demo.py --workspace workspace-check-schema
~~~

Expect 24 passing tests. CI also runs phases 10 and 11 against MySQL. Read [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request, and never include real source data.

<details>
<summary><h3 id="repository-layout" style="display:inline-block;margin:0">Repository layout</h3></summary>

| Path | Contents |
| --- | --- |
| [`src/source_first/`](src/source_first/) | Command line, evidence storage, profiling and gates for phases 1–5 |
| [`src/source_first/engineering/`](src/source_first/engineering/) | Mapping, normalization, MySQL and packaging for phases 6–11 |
| [`src/source_first/contracts/`](src/source_first/contracts/) | 14 JSON Schemas that define the file formats |
| [`src/source_first/prompts/`](src/source_first/prompts/) | Review criteria for phases 1–5 |
| [`examples/`](examples/) | Example workflows, invented data and a plan template |
| [`evaluations/`](evaluations/) | Test cases and scorer for LLM reviewers |
| [`tests/`](tests/) | Automated tests |
| [`docs/`](docs/) | Guides and specifications |

To print the format of a file you need to write, run `sfdm schema entities` or `sfdm engineer schema engineering-plan`.

</details>

<details>
<summary><h3 id="documentation" style="display:inline-block;margin:0">Documentation</h3></summary>

| Document | Use it for |
| --- | --- |
| [User guide](docs/user-guide.md) | Completing phases 1–5 |
| [Engineering guide](docs/engineering.md) | Completing phases 6–11 |
| [Source formats](docs/adapters.md) | Importing data, or writing a collector |
| [Source methodology](docs/framework.md) | The rules behind phases 1–5 |
| [Architecture](docs/architecture.md) | How the code and gates are organized |
| [Full specification](docs/framework-specification.md) | The intended design, including parts not built |
| [Requirements traceability](docs/requirements-traceability.md) | What is implemented, requirement by requirement |
| [Evaluations](docs/evaluations.md) | Running and scoring LLM reviews |
| [Verification](docs/verification.md) | Recorded test results |
| [Roadmap and release checklist](docs/release-checklist.md) | Remaining work |

</details>

[Back to top](#source-first-data-modeling)

## License

[MIT](LICENSE)

[Back to top](#source-first-data-modeling)
