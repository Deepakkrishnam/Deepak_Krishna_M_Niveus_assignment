
### NFR-1: Scale & Performance

The repository provides a single-threaded local batch pipeline script as simulating as gcs, alongside a Streamlit operational interface (`app.py`) for web UI. High-throughput capabilities—such as processing 200,000 to 400,000 JSON files per day—and sub-15-minute end-to-end latencies (NFR-1.1, NFR-1.2) are handled on a single machine via file system iteration using `pathlib` and SQLite as relational database. Horizontal scalability (NFR-1.3) can be achieved by decoupling the current pipeline logic into cloud workers or serverless execution units (e.g., GCP Cloud Functions) feeding into a cloud data warehouse, as the underlying Python functions execute isolated transformations per file or JSON payload.

### NFR-2: Clinic Onboarding

Zero-code onboarding (NFR-2.1) is supported through top-level Python configuration dictionaries (`schema_config`, `test_name_config`, and `unit_config`) that decouple data mapping logic from execution. New clinics or schema format variations can be integrated without modifying pipeline functions by extending these configuration structures with clinic-specific key-value pairs, field aliases, and unit conversion multipliers. Rapid onboarding within one business day (NFR-2.2) and schema versioning support (NFR-2.3) can be managed by abstracting these configuration dictionaries into external JSON or YAML files loaded dynamically at runtime.

### NFR-3: Reliability & Resilience

Fault tolerance (NFR-3.1) is built into the ingestion layer via explicit `try-except` blocks. Unparseable JSON payloads or unknown schema classifiers do not disrupt pipeline execution; instead, error details are captured in an `error_logs` list and persisted to an `error_logs` SQLite table functioning as a dead-letter queue. Pipeline idempotency (NFR-3.2) is implemented for clinical fields using `drop_duplicates` across defined key criteria prior to database persistence. High availability (NFR-3.3) depends on the host infrastructure running the batch job and database layer.

### NFR-4: Data Quality & Governance

Standardization coverage (NFR-4.1) is achieved using a multi-tiered matching strategy. The pipeline combines dictionary lookups with string normalization and `difflib.get_close_matches` fuzzy matching (with a 0.7 similarity threshold) to resolve test name variations into canonical names. Full data lineage (NFR-4.2) is maintained across every record by preserving the `source_file`, `traceId`, classifier type, and ingestion metadata. PII handling and governance (NFR-4.3) are supported by storing the original raw payload (`full_json`/`raw_json`) alongside sanitized canonical outputs, allowing masking, hashing, or tokenization functions to be applied to patient identifiers before UI rendering or persistence.

### NFR-5: Observability

Pipeline observability and monitoring (NFR-5.1) are exposed through the Streamlit management dashboard. The dashboard queries SQLite in real time to report high-level metrics including total ingested files, processed test records, flagged clinical outliers, invalid records, and dead-letter store errors. Structured logging and traceability (NFR-5.2) are implemented by propagating unique identifier fields (`traceId` and `source_file`) across all processing stages, database tables, and Streamlit inspection interfaces, enabling complete end-to-end auditability of individual record journeys.
