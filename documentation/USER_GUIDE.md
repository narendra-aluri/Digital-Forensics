# ForensicAI Examiner User Guide

> **A Step-by-Step Practical Manual for Digital Forensics Practitioners**  
> *Explainable AI-Based Social Media and Messaging Application Forensics*

---

## Table of Contents
1. [Overview & Workflow Lifecycle](#1-overview--workflow-lifecycle)
2. [Step 1: Creating an Investigation](#step-1-creating-an-investigation)
3. [Step 2: Ingesting & Verifying Evidence](#step-2-ingesting--verifying-evidence)
4. [Step 3: Running File Recovery & Carving](#step-3-running-file-recovery--carving)
5. [Step 4: Extracting Messaging Artifacts](#step-4-extracting-messaging-artifacts)
6. [Step 5: Executing AI Classification & Reviewing XAI Explanations](#step-5-executing-ai-classification--reviewing-xai-explanations)
7. [Step 6: Building & Analyzing Evidence Correlation Graphs](#step-6-building--analyzing-evidence-correlation-graphs)
8. [Step 7: Viewing the Chronological Timeline & Activity Density](#step-7-viewing-the-chronological-timeline--activity-density)
9. [Step 8: Generating Court-Admissible PDF Forensic Reports](#step-8-generating-court-admissible-pdf-forensic-reports)
10. [Audit Trail & Verification Checklist](#10-audit-trail--verification-checklist)

---

## 1. Overview & Workflow Lifecycle

ForensicAI automates digital evidence ingestion, carving, analysis, and reporting while preserving legal integrity:

```
[Create Investigation] ➔ [Upload Evidence] ➔ [Carve Files] ➔ [Extract Artifacts]
           ➔ [AI Classification + XAI] ➔ [Correlation Graph] ➔ [Timeline Analysis] ➔ [Generate PDF Report]
```

---

## Step 1: Creating an Investigation

1. Open your web browser and navigate to `http://localhost:5173`.
2. On the **Main Navigation Bar**, select **Investigations** or click the **"New Investigation"** button on the Dashboard.
3. In the modal dialog, enter the required case metadata:
   - **Case Number / Identifier**: e.g., `DEMO-001` or `CASE-2024-MOBILE-01`.
   - **Investigation Title**: A concise descriptive name (e.g., *WhatsApp Forensic Extraction - Suspect Device A*).
   - **Lead Investigator**: Enter your full name or badge identifier.
   - **Case Notes / Description**: Outline the legal scope, warrant boundaries, and context.
4. Click **"Create Case"**. The platform assigns an internal ID, records an immutable audit log entry, and transitions to the Case Overview screen.

---

## Step 2: Ingesting & Verifying Evidence

1. Under the active investigation, click the **Evidence** tab.
2. Select **"Upload Evidence File"**.
3. Drag and drop or browse for digital evidence files:
   - Supported extensions: `.zip`, `.db`, `.sqlite`, `.sqlite3`, `.json`, `.raw`, `.img`, `.dd`.
4. Click **"Upload & Hash"**.
   - The backend stores the file in `/uploads`.
   - Automatic SHA-256 and MD5 cryptographic checksums are computed immediately.
5. **Verify Integrity**:
   - Locate the uploaded file in the evidence table.
   - Click the green **"Verify Hash"** button. The system verifies that the file on disk matches the initial acquisition hash, establishing digital chain of custody.

---

## Step 3: Running File Recovery & Carving

1. Click the **Recovery** tab in the case navigation.
2. Choose the target evidence source from the dropdown menu (e.g., `evidence_dump.raw` or `unallocated_clusters.bin`).
3. Select the carving profile:
   - **Signature Carving**: Scans raw binary sequences for magic bytes (JPEG `FF D8 FF`, PNG `89 50 4E 47`, SQLite `SQLite format 3\x00`).
   - **Table Dump & Slack Space**: Extracts residual records from unindexed or marked-deleted B-Tree cells.
4. Click **"Start Recovery"**.
5. Once processing finishes, examine the **Recovered Artifacts Table**:
   - Each row displays the file name, carved offset (byte address), file size, entropy score, and preview thumbnail (for carved images).

---

## Step 4: Extracting Messaging Artifacts

1. Navigate to the **Extraction** tab.
2. Select an ingested database (e.g., `msgstore.db` or generic communication JSON).
3. Click **"Run Extraction Pipeline"**.
4. The system executes automated schema mapping:
   - Normalizes messaging protocols across sender, recipient, timestamp, message body, and attachment references.
   - Identifies voice notes, forwarded media, and GPS coordinate pins.
5. Review the interactive message browser:
   - Filter messages by date ranges or participant phone numbers.
   - Perform full-text search across dialogue content.

---

## Step 5: Executing AI Classification & Reviewing XAI Explanations

1. Navigate to the **Classification** tab.
2. Click **"Classify All Artifacts"**.
3. The integrated Machine Learning model evaluates each artifact across 8 feature dimensions (entropy, file size, text markers, magic bytes, word count, etc.).
4. In the Classification Results table, view:
   - **Predicted Category**: *Communication Records*, *Documents*, *Images*, *Videos*, *Application Databases*, *Cache Files*, etc.
   - **Confidence Score**: Displayed as a percentage (e.g., `96.4%`).
5. **Inspect Explainable AI (LIME) Feature Weights**:
   - Click on any classification row to open the **XAI Decision Inspector**.
   - Examine the feature importance bar chart:
     - **Green bars** denote features strongly supporting the predicted classification (e.g., *is_sqlite = 1*, *entropy = 4.2*).
     - **Red bars** indicate contrasting features.
   - Read the human-readable **Decision Summary** for inclusion in investigative notes.

---

## Step 6: Building & Analyzing Evidence Correlation Graphs

1. Navigate to the **Correlation** tab.
2. Click **"Generate Entity Correlation Graph"**.
3. The platform computes relationship matrices and loads a 2D/3D force-directed node graph:
   - **Nodes**: Represent communicating individuals, phone numbers, or account IDs.
   - **Node Size**: Reflects degree centrality (frequency of communication across the evidentiary dataset).
   - **Edges**: Denote communication channels, where thickness reflects message volume.
4. Click on any node to isolate their communication circle and display associated timestamps.

---

## Step 7: Viewing the Chronological Timeline & Activity Density

1. Navigate to the **Timeline** tab.
2. Browse through the synchronized event log:
   - Message transmissions, image creations, and file modification timestamps are interleaved chronologically.
3. Use the **Category Filters** to isolate specific activity classes (e.g., only incoming messages or carved media).
4. View the **Activity Density Heatmap**:
   - Identifies spikes in nocturnal communications or unusual bursts of messaging activity.

---

## Step 8: Generating Court-Admissible PDF Forensic Reports

1. Navigate to the **Reports** tab.
2. Verify all desired modules are checked:
   - [x] Case Metadata & Officer Identification
   - [x] Chain of Custody & Cryptographic Hash Tables
   - [x] Carving & Artifact Recovery Summary
   - [x] Machine Learning Classifications & LIME Explanations
   - [x] High-Centrality Entity Correlation Summary
   - [x] Immutable Audit Log Trail
3. Click **"Generate PDF Report"**.
4. The system compiles the document via the ReportLab engine and triggers an automatic browser download.
5. Open and inspect the generated PDF for legal proceedings and case archiving.

---

## 10. Audit Trail & Verification Checklist

Before archiving an investigation or submitting evidence to court:

- [ ] **Hash Verification**: Confirm that all evidence files show a green `MATCH` status under the Evidence tab.
- [ ] **Audit Trail Review**: Navigate to the **Audit Log** tab to verify that every action (upload, carve, classification, export) has been recorded with a UTC timestamp and user identity.
- [ ] **Model Reproducibility**: Confirm that the ML Model status indicator in the dashboard reports `Trained & Loaded`.
