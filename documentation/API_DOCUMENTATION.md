# ForensicAI REST API Reference

> **Base URL**: `http://localhost:5000/api`  
> **Protocol**: HTTP/1.1  
> **Content-Type**: `application/json` (except `multipart/form-data` for file uploads)

---

## Table of Contents

1. [Authentication & Authorization](#1-authentication--authorization)
2. [Standard Response Envelope & Error Codes](#2-standard-response-envelope--error-codes)
3. [Dashboard Endpoints](#3-dashboard-endpoints)
4. [Investigations Endpoints](#4-investigations-endpoints)
5. [Evidence Management Endpoints](#5-evidence-management-endpoints)
6. [File Recovery Endpoints](#6-file-recovery-endpoints)
7. [Artifact Extraction Endpoints](#7-artifact-extraction-endpoints)
8. [Machine Learning Classification Endpoints](#8-machine-learning-classification-endpoints)
9. [Entity Correlation Endpoints](#9-entity-correlation-endpoints)
10. [Timeline & Activity Endpoints](#10-timeline--activity-endpoints)
11. [Explainable AI (XAI) Endpoints](#11-explainable-ai-xai-endpoints)
12. [Forensic Reports & PDF Endpoints](#12-forensic-reports--pdf-endpoints)
13. [Audit Trail Endpoints](#13-audit-trail-endpoints)

---

## 1. Authentication & Authorization

> [!NOTE]
> For academic, testbed, and local demonstration environments (such as `DEMO-001`), no Bearer token or session cookies are strictly enforced. All endpoints are open for local examiner inspection. Production hardening recommendations (OAuth2/JWT) are discussed in the System Architecture documentation.

---

## 2. Standard Response Envelope & Error Codes

All responses follow a consistent JSON envelope:

### Success Response
```json
{
  "success": true,
  "data": { ... },
  "message": "Operation completed successfully"
}
```

### Failure Response
```json
{
  "success": false,
  "error": "Descriptive error message",
  "code": 404
}
```

### Standard HTTP Status Codes

| Code | Status | Meaning |
|---|---|---|
| `200` | OK | Request executed successfully |
| `201` | Created | Resource successfully created |
| `400` | Bad Request | Missing required parameters or invalid syntax |
| `404` | Not Found | Target ID or entity does not exist |
| `415` | Unsupported Media Type | Uploaded file extension not permitted |
| `500` | Internal Server Error | Unhandled server exception (logged in audit trace) |

---

## 3. Dashboard Endpoints

### 3.1 Get Global System Summary
- **Method**: `GET`
- **URL**: `/api/dashboard/summary`
- **Description**: Returns overall metric counts for investigations, evidence files, artifacts, classifications, and system status.
- **Query Parameters**: None
- **Response Format**:
```json
{
  "success": true,
  "data": {
    "total_investigations": 4,
    "active_investigations": 2,
    "total_evidence_files": 12,
    "total_recovered_artifacts": 245,
    "total_extracted_messages": 1820,
    "classified_count": 2065,
    "ml_model_loaded": true
  }
}
```

---

## 4. Investigations Endpoints

### 4.1 Create Investigation
- **Method**: `POST`
- **URL**: `/api/investigations/`
- **Request Body**:
```json
{
  "case_number": "CASE-2024-001",
  "title": "Mobile Seizure WhatsApp Analysis",
  "investigator_name": "Det. J. Miller",
  "description": "Examination of mobile device extraction from suspect vehicle"
}
```
- **Response Format** (`201 Created`):
```json
{
  "success": true,
  "data": {
    "id": 1,
    "case_number": "CASE-2024-001",
    "title": "Mobile Seizure WhatsApp Analysis",
    "investigator_name": "Det. J. Miller",
    "status": "OPEN",
    "created_at": "2026-11-14T10:00:00Z"
  }
}
```

### 4.2 List Investigations
- **Method**: `GET`
- **URL**: `/api/investigations/`
- **Response Format**:
```json
{
  "success": true,
  "data": [
    {
      "id": 1,
      "case_number": "CASE-2024-001",
      "title": "Mobile Seizure WhatsApp Analysis",
      "status": "OPEN",
      "evidence_count": 3
    }
  ]
}
```

### 4.3 Get Investigation Details
- **Method**: `GET`
- **URL**: `/api/investigations/<id>`
- **Response Format**:
```json
{
  "success": true,
  "data": {
    "id": 1,
    "case_number": "CASE-2024-001",
    "title": "Mobile Seizure WhatsApp Analysis",
    "status": "OPEN",
    "evidence": [...],
    "created_at": "2026-11-14T10:00:00Z"
  }
}
```

### 4.4 Update Investigation Status
- **Method**: `PUT`
- **URL**: `/api/investigations/<id>`
- **Request Body**:
```json
{
  "status": "CLOSED",
  "title": "Updated Title"
}
```

---

## 5. Evidence Management Endpoints

### 5.1 Upload Evidence File
- **Method**: `POST`
- **URL**: `/api/evidence/upload`
- **Content-Type**: `multipart/form-data`
- **Form Data Fields**:
  - `investigation_id`: Integer
  - `file`: Binary file upload (`.zip`, `.db`, `.sqlite`, `.json`, `.raw`, `.dd`)
- **Response Format**:
```json
{
  "success": true,
  "data": {
    "evidence_id": 10,
    "filename": "msgstore.db",
    "sha256": "8f4e2...a1b2c",
    "md5": "e4d9...3b",
    "size_bytes": 1450284,
    "status": "STORED_AND_VERIFIED"
  }
}
```

### 5.2 Verify Evidence Integrity (Chain of Custody)
- **Method**: `POST`
- **URL**: `/api/evidence/<id>/verify`
- **Description**: Re-computes cryptographic SHA-256 and validates against initial acquisition hash.
- **Response Format**:
```json
{
  "success": true,
  "data": {
    "evidence_id": 10,
    "original_sha256": "8f4e2...a1b2c",
    "current_sha256": "8f4e2...a1b2c",
    "match": true,
    "integrity_status": "VALID"
  }
}
```

---

## 6. File Recovery Endpoints

### 6.1 Start Recovery Job
- **Method**: `POST`
- **URL**: `/api/recovery/start`
- **Request Body**:
```json
{
  "evidence_id": 10,
  "technique": "ALL"
}
```
- **Response Format**:
```json
{
  "success": true,
  "job_id": "REC-JOB-004",
  "message": "Recovery carving process initiated"
}
```

### 6.2 Get Recovered Artifacts
- **Method**: `GET`
- **URL**: `/api/recovery/results?evidence_id=10`
- **Response Format**:
```json
{
  "success": true,
  "data": [
    {
      "id": 101,
      "artifact_name": "carved_img_001.jpg",
      "offset_bytes": 4194304,
      "size_bytes": 204850,
      "recovery_technique": "SIGNATURE_CARVE",
      "entropy": 7.42
    }
  ]
}
```

---

## 7. Artifact Extraction Endpoints

### 7.1 Start Message & Artifact Extraction
- **Method**: `POST`
- **URL**: `/api/extraction/start`
- **Request Body**:
```json
{
  "evidence_id": 10,
  "investigation_id": 1
}
```

### 7.2 Query Extracted Messages
- **Method**: `GET`
- **URL**: `/api/extraction/results?investigation_id=1&page=1&limit=50`
- **Response Format**:
```json
{
  "success": true,
  "data": {
    "total": 340,
    "page": 1,
    "messages": [
      {
        "id": 501,
        "sender": "+15550192831",
        "receiver": "+15559821102",
        "timestamp": "2026-11-10T14:22:15Z",
        "content": "Confirm the drop coordinates.",
        "has_media": false
      }
    ]
  }
}
```

---

## 8. Machine Learning Classification Endpoints

### 8.1 Classify Artifacts
- **Method**: `POST`
- **URL**: `/api/classification/start`
- **Request Body**:
```json
{
  "investigation_id": 1
}
```
- **Response Format**:
```json
{
  "success": true,
  "total_classified": 55,
  "message": "Classification complete"
}
```

### 8.2 Get Classification Results
- **Method**: `GET`
- **URL**: `/api/classification/results?investigation_id=1`
- **Response Format**:
```json
{
  "success": true,
  "data": [
    {
      "id": 201,
      "target_id": 101,
      "target_type": "ARTIFACT",
      "predicted_label": "Images",
      "confidence": 0.982,
      "explanation_summary": "Identified high byte entropy (7.42) and JPEG JFIF file header signature."
    }
  ]
}
```

---

## 9. Entity Correlation Endpoints

### 9.1 Build Correlation Graph
- **Method**: `POST`
- **URL**: `/api/correlation/start`
- **Request Body**:
```json
{
  "investigation_id": 1
}
```

### 9.2 Get Correlation Graph Data
- **Method**: `GET`
- **URL**: `/api/correlation/results?investigation_id=1`
- **Response Format**:
```json
{
  "success": true,
  "data": {
    "nodes": [
      {
        "id": "User_+15550192831",
        "label": "+15550192831",
        "degree": 14,
        "is_central": true
      },
      {
        "id": "User_+15559821102",
        "label": "+15559821102",
        "degree": 8,
        "is_central": false
      }
    ],
    "links": [
      {
        "source": "User_+15550192831",
        "target": "User_+15559821102",
        "weight": 24,
        "interaction_type": "MESSAGING"
      }
    ]
  }
}
```

---

## 10. Timeline & Activity Endpoints

### 10.1 Get Chronological Events
- **Method**: `GET`
- **URL**: `/api/timeline/?investigation_id=1&start_date=2026-11-01&end_date=2026-11-14`
- **Response Format**:
```json
{
  "success": true,
  "data": [
    {
      "id": 801,
      "timestamp": "2026-11-10T14:22:15Z",
      "category": "COMMUNICATION",
      "summary": "Message between +15550192831 and +15559821102",
      "source": "msgstore.db"
    }
  ]
}
```

### 10.2 Get Activity Patterns
- **Method**: `GET`
- **URL**: `/api/activity/?investigation_id=1`
- **Response Format**:
```json
{
  "success": true,
  "data": {
    "hourly_distribution": [0, 0, 1, 5, 2, 0, 12, 45, 88, 120, 95, ...],
    "daily_distribution": {
      "Monday": 120,
      "Tuesday": 240,
      "Wednesday": 310
    }
  }
}
```

---

## 11. Explainable AI (XAI) Endpoints

### 11.1 Get Explainability Breakdown
- **Method**: `GET`
- **URL**: `/api/explainability/<message_id_or_artifact_id>`
- **Description**: Returns detailed feature weight breakdown (LIME local linear coefficients).
- **Response Format**:
```json
{
  "success": true,
  "data": {
    "predicted_class": "Communication Records",
    "confidence": 0.941,
    "feature_importances": [
      { "feature": "is_sqlite", "weight": 0.42, "effect": "POSITIVE" },
      { "feature": "has_text_content", "weight": 0.28, "effect": "POSITIVE" },
      { "feature": "byte_entropy", "weight": 0.18, "effect": "POSITIVE" },
      { "feature": "has_media_signature", "weight": -0.05, "effect": "NEGATIVE" }
    ],
    "decision_summary": "Confidence driven primarily by presence of SQLite headers and valid text encoding."
  }
}
```

---

## 12. Forensic Reports & PDF Endpoints

### 12.1 Generate and Download PDF Report
- **Method**: `GET`
- **URL**: `/api/reports/<investigation_id>/pdf`
- **Response Headers**:
  - `Content-Type`: `application/pdf`
  - `Content-Disposition`: `attachment; filename="ForensicReport_DEMO-001.pdf"`

---

## 13. Audit Trail Endpoints

### 13.1 Query Audit Logs
- **Method**: `GET`
- **URL**: `/api/audit/?page=1&limit=50`
- **Response Format**:
```json
{
  "success": true,
  "data": {
    "total": 84,
    "logs": [
      {
        "id": 1,
        "timestamp": "2026-11-14T10:15:30Z",
        "user": "SYSTEM",
        "action": "EVIDENCE_UPLOAD",
        "details": "Uploaded msgstore.db for Investigation ID 1 with SHA-256: 8f4e2..."
      }
    ]
  }
}
```
