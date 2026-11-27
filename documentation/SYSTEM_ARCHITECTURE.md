# System Architecture Specification

## ForensicAI: Explainable AI-Based Social Media and Messaging Application Forensics

---

## 1. System Components Diagram

The ForensicAI architecture follows a decoupled, three-tier model comprising a Client Interface Layer (React/Vite), an API & Business Logic Layer (Flask Microservices), and an Underlying Storage & Forensic Processing Core.

```
+-----------------------------------------------------------------------------------+
|                              PRESENTATION LAYER                                   |
|                      (React 18 + Vite + Tailwind CSS)                             |
|                                                                                   |
|  +-------------------+  +--------------------+  +-------------------------------+  |
|  | Dashboard / Admin |  | Evidence Ingestion |  | Carving & Extraction Console  |  |
|  +-------------------+  +--------------------+  +-------------------------------+  |
|  +-------------------+  +--------------------+  +-------------------------------+  |
|  | XAI Explainer     |  | Correlation Graph  |  | Timeline & Report Exporter    |  |
|  | (LIME / Features) |  | (Force-Directed)   |  | (ReportLab PDF Engine)        |  |
|  +-------------------+  +--------------------+  +-------------------------------+  |
+------------------------------------------^----------------------------------------+
                                           | REST API (JSON / HTTP)
                                           v
+-----------------------------------------------------------------------------------+
|                             APPLICATION & API LAYER                               |
|                            (Flask RESTful Services)                               |
|                                                                                   |
|  +-----------------------+  +-----------------------+  +-----------------------+  |
|  | Investigations Route  |  | Evidence Ingestion    |  | File Recovery Engine  |  |
|  | - Case Metadata & CRUD|  | - SHA-256 / Checksums |  | - Signature Carving   |  |
|  +-----------------------+  +-----------------------+  +-----------------------+  |
|  +-----------------------+  +-----------------------+  +-----------------------+  |
|  | Extraction Pipeline   |  | Explainable ML Service|  | Entity Correlation    |  |
|  | - WhatsApp / JSON DBs |  | - Random Forest + LIME|  | - Degree Centrality   |  |
|  +-----------------------+  +-----------------------+  +-----------------------+  |
|  +-----------------------+  +-----------------------+  +-----------------------+  |
|  | Timeline Generator    |  | Audit Logging Engine  |  | Report Generation     |  |
|  | - Chronological Sort  |  | - Immutable Action Log|  | - Forensic PDF Builder|  |
|  +-----------------------+  +-----------------------+  +-----------------------+  |
+------------------------------------------^----------------------------------------+
                                           |
                                           v
+-----------------------------------------------------------------------------------+
|                         DATA & ARTIFACT STORAGE LAYER                             |
|                                                                                   |
|  +------------------------+  +------------------------+  +---------------------+  |
|  | SQLite Forensics DB    |  | File System Evidence   |  | ML Model Artifacts  |  |
|  | (13 Relational Tables) |  | /uploads, /processed,  |  | .pkl Serialized     |  |
|  |                        |  | /recovered             |  | Ensembles           |  |
|  +------------------------+  +------------------------+  +---------------------+  |
+-----------------------------------------------------------------------------------+
```

---

## 2. End-to-End Data Flow Diagram

The lifecycle of an investigation proceeds across 6 distinct phases ensuring digital chain-of-custody and explainable inference:

```
[ Forensic Examiner ]
         |
         | 1. Create Case & Upload Evidence (ZIP/DD/DB/JSON)
         v
+------------------------+
| Evidence Ingestion     | ---> Calculates SHA-256 / MD5 Checksums
| & Verification         | ---> Stores original in /uploads
+-----------+------------+ ---> Creates copy in /processed (Chain of Custody)
            |
            | 2. Trigger Extraction & Carving
            v
+------------------------+
| File Recovery Engine   | ---> Magic Byte Signature Matching (JPEG, PNG, SQLite)
| & Table Dump           | ---> Extracts records into /recovered
+-----------+------------+
            |
            | 3. Parse Schema
            v
+------------------------+
| Application Parser     | ---> WhatsApp msgstore.db (SQLite), generic JSON, chats
| (Schema Mapper)        | ---> Inserts normalized records into ExtractedMessage
+-----------+------------+
            |
            | 4. Feature Extraction & Classification
            v
+------------------------+
| ML Classifier &        | ---> Extracts Entropy, Text/Media flags, Sizes, SQLite markers
| Explainability Engine  | ---> Random Forest Inference (Artifact Category)
+-----------+------------+ ---> LIME Feature Importance Weights Computed
            |
            | 5. Graph & Timeline Construction
            v
+------------------------+
| Correlation Engine     | ---> Builds Entity Interaction Graph (Nodes/Edges)
| & Timeline Builder     | ---> Computes Degree Centrality & Activity Density
+-----------+------------+
            |
            | 6. Final Reporting
            v
+------------------------+
| Court-Ready PDF Report | ---> Summary, Hashes, LIME Plots, Timelines, Audit Logs
+------------------------+
```

---

## 3. Database Schema Overview

The database is built on relational SQLite managed by SQLAlchemy ORM with 13 key entities:

### 3.1 Core Entity Relationships

```
+------------------+         1:N         +------------------+
|  Investigations  | ------------------> |     Evidence     |
+--------+---------+                     +--------+---------+
         |                                        |
         | 1:N                                    | 1:N
         v                                        v
+------------------+                     +------------------+
| ExtractedMessage |                     |RecoveredArtifact |
+--------+---------+                     +--------+---------+
         |                                        |
         | 1:1                                    | 1:1
         v                                        v
+------------------+                     +------------------+
|  Classification  |                     |  Classification  |
+------------------+                     +------------------+
         ^
         | References
+--------+---------+                     +------------------+
| CorrelationResult| <=================> |   NetworkNode    |
+------------------+    M:N / Link       +------------------+
```

### 3.2 Key Models & Attributes

1. **`Investigation`**
   - `id`: Integer Primary Key
   - `case_number`: Unique string identifier (e.g., `DEMO-001`, `CASE-2024-009`)
   - `title`: Case description
   - `investigator_name`: Name/ID of officer
   - `status`: `OPEN`, `IN_PROGRESS`, `CLOSED`, `ARCHIVED`
   - `created_at`, `updated_at`: Timestamps

2. **`Evidence`**
   - `id`: Integer Primary Key
   - `investigation_id`: Foreign Key to Investigation
   - `filename`, `file_path`: Storage coordinates
   - `sha256_hash`, `md5_hash`: Cryptographic proofs
   - `file_size_bytes`: Raw size
   - `file_type`: Detected MIME/Signature type
   - `uploaded_at`: Ingestion timestamp

3. **`RecoveredArtifact`**
   - `id`: Integer Primary Key
   - `evidence_id`: Foreign Key to Evidence
   - `artifact_name`, `carved_offset`, `file_size`
   - `recovery_technique`: `SIGNATURE_CARVE`, `TABLE_DUMP`, `SLACK_SPACE`
   - `category`: Inferred classification category

4. **`ExtractedMessage`**
   - `id`: Integer Primary Key
   - `investigation_id`: Foreign Key to Investigation
   - `sender_id`, `receiver_id`: Messaging parties
   - `timestamp`: Event datetime
   - `content`: Message text body
   - `has_media`, `media_type`: Attachment flags
   - `source_database`: Source file (e.g., `msgstore.db`)

5. **`Classification`**
   - `id`: Integer Primary Key
   - `target_type`: `MESSAGE` or `ARTIFACT`
   - `target_id`: ID of classified entity
   - `predicted_label`: e.g., `Communication Records`, `Documents`, `Threat/Suspicious`
   - `confidence_score`: Float (0.0 to 1.0)
   - `explanation_json`: LIME/feature weight breakdown

6. **`CorrelationResult` & `NetworkNode`**
   - `investigation_id`: Foreign Key
   - `nodes`: List of communicating identities, frequency metrics, centrality scores
   - `edges`: Links denoting interaction counts and channels

7. **`TimelineEvent`**
   - `timestamp`, `event_type`, `summary`, `confidence`, `severity`

8. **`AuditLog`**
   - `id`: Primary Key
   - `action`: API Route / Forensic Operation
   - `user`: Identity or SYSTEM
   - `timestamp`: UTC ISO datetime
   - `details`: Metadata snapshot and execution status

---

## 4. Machine Learning & Explainability Pipeline

The forensic classification system employs a multi-tiered feature engineering model paired with an ensemble classifier and local surrogate explainability.

### 4.1 Feature Extraction Matrix

For any carving artifact or message entity, an 8-dimensional forensic feature vector is derived:

| Feature Name | Type | Description |
|---|---|---|
| `file_extension` | Categorical / String | File extension normalized (.db, .jpg, .json, etc.) |
| `file_size_kb` | Float | Normalized file volume in kilobytes |
| `has_text_content` | Binary (0 / 1) | Presence of printable ASCII/UTF-8 byte sequences |
| `byte_entropy` | Float (0.0 - 8.0) | Shannon entropy across raw byte distribution: $H(X) = -\sum P(x) \log_2 P(x)$ |
| `is_sqlite` | Binary (0 / 1) | Header matches `SQLite format 3\x00` |
| `is_json` | Binary (0 / 1) | Syntax parser validation for structured JSON tokens |
| `has_media_signature` | Binary (0 / 1) | Header matches known magic numbers (JPEG, PNG, MP4, etc.) |
| `word_count` | Integer | Estimated natural language word count |

### 4.2 Training Pipeline & Classification

- **Algorithm**: Balanced Random Forest Classifier (100 estimators, max depth 12) to handle multi-class class imbalance.
- **Target Classes**:
  1. Communication Records
  2. Documents
  3. Images
  4. Videos
  5. Audio
  6. Application Databases
  7. Cache Files
  8. Unknown / Raw Binaries

### 4.3 Explainable AI (XAI) Framework

To satisfy legal admissibility requirements (e.g., Daubert Standard, Federal Rules of Evidence Rule 702), the model cannot function as an uninterpretable "black box":

```
Input Feature Vector
         |
         v
+-------------------------------+
|  ArtifactClassifier Inference | ---> Predicts: "Communication Records" (94.2%)
+---------------+---------------+
                |
                v
+-------------------------------+
|    Surrogate Explainer        |
|     (LIME Approximation)      |
+---------------+---------------+
                |
                v
+--------------------------------------------------------------+
| Local Feature Importance Weights:                            |
|  - is_sqlite == 1                   -> +0.41 support         |
|  - has_text_content == 1            -> +0.28 support         |
|  - byte_entropy in [3.5, 7.2] (4.8) -> +0.19 support         |
|  - has_media_signature == 0         -> +0.06 support         |
|                                                              |
| Rule-Based Decision Summary:                                 |
| "Classified as Communication Records based on SQLite header  |
| markers and high text-to-binary density."                    |
+--------------------------------------------------------------+
```

This output is converted directly to JSON and visualised in the UI via horizontal bar charts indicating positive and negative feature contributions.
