# ForensicAI Quality Assurance & Testing Verification Report

> **Project**: Explainable AI-Based Social Media and Messaging Application Forensics  
> **Evaluation Phase**: Comprehensive System Integration & Unit Testing  
> *Note: Results to be filled after running tests*

---

## 1. Test Execution Summary

| Metric | Target Value | Actual Value | Status |
|---|---|---|---|
| Total Formal Test Cases | 22 | Pending Execution | QUEUED |
| Unit Test Pass Rate | 100% | - | PENDING |
| API Integration Tests | 100% | - | PENDING |
| ML Classification F1-Score | >= 0.85 | - | PENDING |
| Cryptographic Integrity Verification | 100% Match | - | PENDING |

---

## 2. Test Cases Specification

*Columns: Test Case ID, Description, Expected Result, Actual Result, Status*

| Test ID | Module | Description | Expected Result | Actual Result | Status |
|---|---|---|---|---|---|
| `TC-INV-001` | Investigations | Create a new case with valid alphanumeric number & title | Case persisted in SQLite, HTTP 201 returned, audit entry logged | *Results to be filled after running tests* | QUEUED |
| `TC-INV-002` | Investigations | Attempt creating a case with duplicate case number | Returns HTTP 400 with duplicate case constraint message | *Results to be filled after running tests* | QUEUED |
| `TC-INV-003` | Investigations | Retrieve investigation details by non-existent ID | Returns HTTP 404 with error message "Investigation not found" | *Results to be filled after running tests* | QUEUED |
| `TC-EVD-001` | Evidence Ingestion | Upload valid `.sqlite` / `.db` evidence under 100 MB | File saved in `/uploads`, SHA-256 and MD5 computed and stored in DB | *Results to be filled after running tests* | QUEUED |
| `TC-EVD-002` | Evidence Ingestion | Upload disallowed executable file (e.g., `.exe` or `.bat`) | Request rejected with HTTP 400/415; file not written to storage | *Results to be filled after running tests* | QUEUED |
| `TC-EVD-003` | Evidence Integrity | Run cryptographic hash re-verification endpoint | Recomputed SHA-256 matches DB hash; `match: true` returned | *Results to be filled after running tests* | QUEUED |
| `TC-EVD-004` | Evidence Tampering | Modify single byte of evidence file on disk and re-verify | Re-verification flags mismatch; `match: false` and warning alert | *Results to be filled after running tests* | QUEUED |
| `TC-REC-001` | File Recovery | Execute signature carving on binary containing JPEG magic bytes | Identifies `FF D8 FF E0`, extracts `.jpg` artifact with offset | *Results to be filled after running tests* | QUEUED |
| `TC-REC-002` | File Recovery | Execute carving on SQLite database with deleted record slack | Extracts deleted records into `/recovered` directory | *Results to be filled after running tests* | QUEUED |
| `TC-REC-003` | File Recovery | Calculate Shannon entropy on carved high-entropy image file | Returns float between 7.0 and 8.0 | *Results to be filled after running tests* | QUEUED |
| `TC-EXT-001` | Extraction | Parse WhatsApp `msgstore.db` with valid message tables | Ingests messages into `ExtractedMessage` with sender, timestamp, body | *Results to be filled after running tests* | QUEUED |
| `TC-EXT-002` | Extraction | Parse generic communication JSON file | Normalizes contacts and dialogues into standard relational schema | *Results to be filled after running tests* | QUEUED |
| `TC-EXT-003` | Extraction | Query extracted messages with pagination parameters | Returns requested page slice and accurate total record count | *Results to be filled after running tests* | QUEUED |
| `TC-ML-001` | Classification | Generate synthetic training/testing dataset via script | Produces 500+ balanced rows across 8 classes; 80/20 train-test split | *Results to be filled after running tests* | QUEUED |
| `TC-ML-002` | Classification | Train Random Forest classifier on synthetic training data | Fits model, outputs classification report, saves `.pkl` in `/models` | *Results to be filled after running tests* | QUEUED |
| `TC-ML-003` | Classification | Classify recovered SQLite communication database | Model outputs label `Communication Records` with confidence > 0.85 | *Results to be filled after running tests* | QUEUED |
| `TC-XAI-001` | Explainability | Request LIME explanation for classified communication artifact | Returns top features: `is_sqlite`, `has_text_content` with positive weights | *Results to be filled after running tests* | QUEUED |
| `TC-COR-001` | Correlation Graph | Build interaction network from extracted communications | Generates graph nodes (users) and weighted edges (interaction frequency) | *Results to be filled after running tests* | QUEUED |
| `TC-COR-002` | Correlation Graph | Compute degree centrality for most frequent sender | Assigns highest degree centrality score to the primary suspect account | *Results to be filled after running tests* | QUEUED |
| `TC-TIM-001` | Timeline & Activity | Query timeline with ascending date filter | Events ordered chronologically from earliest to latest | *Results to be filled after running tests* | QUEUED |
| `TC-REP-001` | Reporting | Trigger PDF report generation for completed case | Compiles ReportLab PDF with metadata, hashes, charts, and tables | *Results to be filled after running tests* | QUEUED |
| `TC-AUD-001` | Audit Trail | Ingest evidence and check audit log record | Immutable audit entry contains UTC timestamp, action, and user ID | *Results to be filled after running tests* | QUEUED |

---

## 3. Known System Limitations

1. **Synthetic Training Distribution**:
   - The Random Forest classifier was trained on synthetic and semi-synthetic feature distributions. Real-world mobile disk images may encounter obscure proprietary database schemas not represented in training weights.

2. **SQLite Single-Process Concurrency**:
   - The backend uses SQLite (`forensics.db`) for lightweight, serverless deployment. High-concurrency write operations during simultaneous batch file carving could trigger database lock contention.

3. **Carving Fragmentation**:
   - Advanced bi-fragment carving (fragmented clusters across non-contiguous sectors) is limited. Linear and contiguous signature carving is fully supported.

4. **Encrypted Backups**:
   - Modern encrypted WhatsApp databases (`.crypt14`, `.crypt15`) require device key extraction or memory acquisition prior to SQLite ingestion.

5. **Static PDF Styling**:
   - Generated reports are exported as static binary PDFs; dynamic interactive HTML report exportation is earmarked for future releases.
