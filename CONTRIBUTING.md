# Contributing

Changes should preserve the evidence-first boundary. Open an issue describing the problem, source-independent expected behavior, reproducible synthetic fixture and relevant framework phase. Avoid posting source payloads, proprietary schemas, secrets or private review artifacts. If a reproducible fixture requires real data, obtain explicit redistribution permission or synthesize a separate example.

1. Create a virtual environment; install with `python -m pip install -e .`.
2. Add or update tests that independently establish expected observations. Include counterexamples and negative gate tests where relevant.
3. Run `python -m unittest discover -s tests -v` and both synthetic demos (`examples/run_demo.py`, `examples/run_engineering_demo.py`) in fresh workspaces; affected MySQL behavior requires a disposable-instance test.
4. Update contracts, rubrics, methodology, docs and changelog if behavior changes. Update affected IDs in the [requirements traceability matrix](docs/requirements-traceability.md), including actual test evidence and limitations. Explain compatibility and approval invalidation implications.
5. Submit a pull request using the template. A different reviewer should assess both implementation and evidence semantics before merge.

Do not weaken deterministic gates or silently treat sample observations as universal domain rules. Model evaluation changes require versioned rubrics, independent labels and repeatable tests; do not invent live model results. Do not add a vendor dependency to the core without a clear reason and a source-agnostic interface. Keep raw evidence out of Git.

By submitting contributions, confirm you have the right to contribute them under the project's adopted license. The maintainer must confirm the final license before accepting public contributions.
