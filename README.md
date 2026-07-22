## Migrator To Frappe

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch main
bench install-app migrator_to_frappe
```

### Migration pattern

Every migration uses the same bounded ETL lifecycle:

1. **Extract** with `SimpleExtractor` or `Extractor`. Large sources support an
   explicit `ExtractionChunk` or validated `PrimaryKeySelection` and always use
   deterministic primary-key ordering.
2. **Transform** with `Transform.transform()`, which enforces
   `clean_data → map_data → validate_data`.
3. **Load** with `Loader.load()`. The helper owns DataFrame iteration, import
   mode, one savepoint per row, failure isolation, and counters. A concrete
   loader only implements document identity and `_upsert()`, returning one
   `LoadAction`.
4. **Commit** once per bounded batch. Cross-DocType dependencies belong in the
   orchestration DAG, not inside extractors or transformers.

Keep each source dataset as one migration unit so the project scales without a
single flat ETL directory:

```text
migrator/
├── dataflow.py
├── run.py
└── <source_dataset>/
    ├── extract_<source_dataset>.py
    ├── transform_<source_dataset>.py
    ├── load_<target_doctype>.py
    └── __init__.py
```

Extractors must be read-only, transforms deterministic, and loaders idempotent.
Pass migration settings explicitly instead of keeping DocType-specific state in
module globals. Do not silently discard invalid source rows; preserve them for
loader-level `skipped`/`failed` reporting when possible.
