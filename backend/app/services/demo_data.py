"""
Demo Data Service
Generates a complete, self-contained synthetic forensic investigation:
'Corporate Data Sharing Investigation - DEMO-001'.
Creates real physical files on disk with verifiable SHA-256 cryptographic hashes
and populates all database tables for end-to-end platform demonstration.
"""
import os
import uuid
import json
import sqlite3
import hashlib
from datetime import datetime, timedelta

from app.models.models import (
    Investigation, Evidence, ExtractedMessage, RecoveredArtifact,
    Classification, CorrelationResult, TimelineEvent, ActivityFinding,
    AuditLog, Attachment, MLModel
)


def _compute_sha256_and_size(file_path: str):
    h = hashlib.sha256()
    with open(file_path, 'rb') as f:
        data = f.read()
        h.update(data)
    return h.hexdigest(), len(data)


def _create_synthetic_sqlite(db_path: str) -> None:
    """Create a realistic WhatsApp msgstore.db SQLite file."""
    if os.path.exists(db_path):
        os.remove(db_path)

    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE messages (
            _id INTEGER PRIMARY KEY AUTOINCREMENT,
            key_id TEXT NOT NULL,
            key_from_me INTEGER NOT NULL,
            key_remote_jid TEXT NOT NULL,
            data TEXT,
            timestamp INTEGER NOT NULL,
            media_name TEXT,
            media_size INTEGER,
            media_type TEXT,
            status INTEGER DEFAULT 0
        )
    """)

    cur.execute("""
        CREATE TABLE chat_list (
            _id INTEGER PRIMARY KEY AUTOINCREMENT,
            key_remote_jid TEXT UNIQUE,
            subject TEXT,
            creation INTEGER
        )
    """)

    base_time = int((datetime.utcnow() - timedelta(days=2)).timestamp() * 1000)

    wa_messages = [
        ("WAMSG001", 1, "447700900123@s.whatsapp.net", "[DEMO] Hey, do you have the latest Q4 financial numbers ready?", base_time, None),
        ("WAMSG002", 0, "447700900123@s.whatsapp.net", "[DEMO] Yes, just finalized the Q4_Financial_Report.pdf. Keep this strictly confidential.", base_time + 60000, "Q4_Financial_Report.pdf"),
        ("WAMSG003", 1, "447700900123@s.whatsapp.net", "[DEMO] Received. Transferring the internal audit figures to the secure drive now.", base_time + 120000, None),
        ("WAMSG004", 0, "447700900123@s.whatsapp.net", "[DEMO] Please delete our chat history once you've reviewed the secret statements.", base_time + 180000, None),
        ("WAMSG005", 1, "447700900123@s.whatsapp.net", "[DEMO] Understood. The passcode for the encrypted archive is AlphaSecure99.", base_time + 240000, None),
        ("WAMSG006", 0, "447700900123@s.whatsapp.net", "[DEMO] Confirmed. Meeting with the external contact at 16:00 UTC.", base_time + 300000, None),
    ]

    for row in wa_messages:
        cur.execute(
            "INSERT INTO messages (key_id, key_from_me, key_remote_jid, data, timestamp, media_name) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            row
        )

    cur.execute(
        "INSERT INTO chat_list (key_remote_jid, subject, creation) VALUES (?, ?, ?)",
        ("447700900123@s.whatsapp.net", "Confidential Finance Channel", base_time)
    )

    conn.commit()
    conn.close()


def _create_synthetic_telegram_json(json_path: str) -> None:
    """Create a realistic Telegram desktop chat export JSON file."""
    base_time = datetime.utcnow() - timedelta(days=2) + timedelta(minutes=45)

    data = {
        "name": "Executive Strategy Group [DEMO]",
        "type": "private_group",
        "id": 987654321,
        "messages": [
            {
                "id": 101,
                "type": "message",
                "date": (base_time + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%S"),
                "from": "Michael Vance",
                "from_id": "user1001",
                "text": "[DEMO] Team, verify that the Q4_Financial_Report.pdf was sent over encrypted channels."
            },
            {
                "id": 102,
                "type": "message",
                "date": (base_time + timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%S"),
                "from": "Elena Rostova",
                "from_id": "user1002",
                "text": "[DEMO] Yes, downloaded and verified. We need to sanitize the internal notes before distribution."
            },
            {
                "id": 103,
                "type": "message",
                "date": (base_time + timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%S"),
                "from": "Michael Vance",
                "from_id": "user1001",
                "text": "[DEMO] Make sure the offshore account numbers are redacted from page 4."
            },
            {
                "id": 104,
                "type": "message",
                "date": (base_time + timedelta(minutes=25)).strftime("%Y-%m-%dT%H:%M:%S"),
                "from": "Elena Rostova",
                "from_id": "user1002",
                "text": "[DEMO] Done. Stored copy on the private backup drive."
            },
            {
                "id": 105,
                "type": "message",
                "date": (base_time + timedelta(minutes=30)).strftime("%Y-%m-%dT%H:%M:%S"),
                "from": "David Chen",
                "from_id": "user1003",
                "text": "[DEMO] Threat of disclosure is minimized. Audit logs on server have been rotated."
            }
        ]
    }

    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)


def _create_synthetic_pdf(pdf_path: str) -> None:
    """Create a minimal valid synthetic PDF with standard header and trailer."""
    content = (
        b"%PDF-1.4\n"
        b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R/Resources<<>>>>endobj\n"
        b"xref\n0 4\n0000000000 65535 f\n0000000009 00000 n\n0000000052 00000 n\n0000000101 00000 n\n"
        b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n178\n%%EOF\n"
    )
    with open(pdf_path, 'wb') as f:
        f.write(content)


def _create_synthetic_jpg(jpg_path: str) -> None:
    """Create a minimal valid JPEG image."""
    content = (
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00`\x00`\x00\x00"
        b"\xff\xdb\x00C\x00\x08\x06\x06\x07\x06\x05\x08\x07\x07\x07\t\t"
        b"\xff\xc0\x00\x0b\x08\x00\x01\x00\x01\x01\x01\x11\x00"
        b"\xff\xda\x00\x08\x01\x01\x00\x00?\x00\xbf\x00\xff\xd9"
    )
    with open(jpg_path, 'wb') as f:
        f.write(content)


def _create_synthetic_docx(docx_path: str) -> None:
    """Create a minimal valid DOCX/Office ZIP container."""
    import zipfile, io
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"></Types>')
        z.writestr('word/document.xml', '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>[DEMO] Synthetic Contract Agreement</w:t></w:r></w:p></w:body></w:document>')
    with open(docx_path, 'wb') as f:
        f.write(buf.getvalue())


class DemoDataService:
    """
    Creates and orchestrates complete demo forensic cases.
    """

    @classmethod
    def create_demo_investigation(cls, db_session) -> dict:
        """
        Populates a complete synthetic investigation in the database and creates
        actual corresponding evidence files in uploads folder.
        """
        from config import Config
        uploads_dir = Config.UPLOAD_FOLDER
        recovered_dir = Config.RECOVERED_FOLDER
        os.makedirs(uploads_dir, exist_ok=True)
        os.makedirs(recovered_dir, exist_ok=True)

        case_num = "DEMO-2024-001"

        # Check if existing demo exists, remove to keep idempotent
        existing = db_session.query(Investigation).filter_by(case_number=case_num).first()
        if existing:
            # Delete child records
            ev_list = db_session.query(Evidence).filter_by(investigation_id=existing.id).all()
            ev_ids = [e.id for e in ev_list]
            db_session.query(ExtractedMessage).filter(ExtractedMessage.evidence_id.in_(ev_ids)).delete(synchronize_session=False)
            db_session.query(RecoveredArtifact).filter(RecoveredArtifact.evidence_id.in_(ev_ids)).delete(synchronize_session=False)
            db_session.query(CorrelationResult).filter_by(investigation_id=existing.id).delete(synchronize_session=False)
            db_session.query(TimelineEvent).filter_by(investigation_id=existing.id).delete(synchronize_session=False)
            db_session.query(ActivityFinding).filter_by(investigation_id=existing.id).delete(synchronize_session=False)
            db_session.query(AuditLog).filter_by(investigation_id=existing.id).delete(synchronize_session=False)
            db_session.query(Evidence).filter_by(investigation_id=existing.id).delete(synchronize_session=False)
            db_session.delete(existing)
            db_session.commit()

        # 1. Create Investigation
        investigation_id = str(uuid.uuid4())
        created_time = datetime.utcnow() - timedelta(days=2)

        inv = Investigation(
            id=investigation_id,
            name="Corporate Data Sharing Investigation - DEMO-001",
            case_number=case_num,
            description=(
                "[DEMO] Synthetic forensic investigation into unauthorized exfiltration and "
                "sharing of proprietary Q4 financial disclosures across WhatsApp and Telegram channels."
            ),
            investigator="Dr. Sarah Jenkins, Lead Digital Forensics Examiner",
            status="active",
            priority="high",
            created_at=created_time,
            updated_at=datetime.utcnow()
        )
        db_session.add(inv)

        # 2. Create physical files in uploads
        msgstore_path = os.path.join(uploads_dir, f"msgstore_{case_num}.db")
        telegram_path = os.path.join(uploads_dir, f"telegram_export_{case_num}.json")
        pdf_path = os.path.join(uploads_dir, f"Q4_Financial_Report_{case_num}.pdf")
        jpg_path = os.path.join(uploads_dir, f"evidence_photo_{case_num}.jpg")
        docx_path = os.path.join(uploads_dir, f"contract_{case_num}.docx")

        _create_synthetic_sqlite(msgstore_path)
        _create_synthetic_telegram_json(telegram_path)
        _create_synthetic_pdf(pdf_path)
        _create_synthetic_jpg(jpg_path)
        _create_synthetic_docx(docx_path)

        hash_sqlite, size_sqlite = _compute_sha256_and_size(msgstore_path)
        hash_tg, size_tg = _compute_sha256_and_size(telegram_path)
        hash_pdf, size_pdf = _compute_sha256_and_size(pdf_path)
        hash_jpg, size_jpg = _compute_sha256_and_size(jpg_path)
        hash_docx, size_docx = _compute_sha256_and_size(docx_path)

        # 3. Create Evidence records
        ev_sqlite = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            filename=os.path.basename(msgstore_path),
            original_filename="msgstore.db",
            file_path=msgstore_path,
            file_size=size_sqlite,
            file_type="database/sqlite",
            mime_type="application/x-sqlite3",
            sha256_hash=hash_sqlite,
            source_platform="whatsapp",
            integrity_verified=True,
            integrity_verified_at=created_time,
            status="processed",
            notes="[DEMO] Primary WhatsApp SQLite database retrieved from Android filesystem.",
            uploaded_at=created_time,
            processed_at=created_time + timedelta(minutes=5)
        )

        ev_telegram = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            filename=os.path.basename(telegram_path),
            original_filename="telegram_export.json",
            file_path=telegram_path,
            file_size=size_tg,
            file_type="application/json",
            mime_type="application/json",
            sha256_hash=hash_tg,
            source_platform="telegram",
            integrity_verified=True,
            integrity_verified_at=created_time,
            status="processed",
            notes="[DEMO] Telegram desktop export of executive communication channel.",
            uploaded_at=created_time + timedelta(minutes=2),
            processed_at=created_time + timedelta(minutes=6)
        )

        ev_pdf = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            filename=os.path.basename(pdf_path),
            original_filename="Q4_Financial_Report.pdf",
            file_path=pdf_path,
            file_size=size_pdf,
            file_type="document/pdf",
            mime_type="application/pdf",
            sha256_hash=hash_pdf,
            source_platform="file_system",
            integrity_verified=True,
            integrity_verified_at=created_time,
            status="processed",
            notes="[DEMO] Exfiltrated financial document found in local storage.",
            uploaded_at=created_time + timedelta(minutes=4),
            processed_at=created_time + timedelta(minutes=7)
        )

        db_session.add_all([ev_sqlite, ev_telegram, ev_pdf])
        db_session.flush()

        # 4. Create 10+ Message records
        messages = []
        msg_times = [
            created_time + timedelta(hours=1, minutes=i * 5)
            for i in range(12)
        ]

        # WhatsApp Messages
        wa_data = [
            ("me", "+44-7700-900123", "[DEMO] Did you review the confidential Q4 financial overview?", "text"),
            ("+44-7700-900123", "me", "[DEMO] Yes, attaching Q4_Financial_Report.pdf for internal review.", "document"),
            ("me", "+44-7700-900123", "[DEMO] Keep this secret and off public networks.", "text"),
            ("+44-7700-900123", "me", "[DEMO] The archive password has been rotated to AlphaSecure99.", "text"),
            ("me", "+44-7700-900123", "[DEMO] Transferring backup to the private offline drive now.", "text"),
            ("+44-7700-900123", "me", "[DEMO] Confirmed. Meeting contact at 16:00 UTC tomorrow.", "text"),
        ]

        for i, (snd, rcv, txt, mtype) in enumerate(wa_data):
            m = ExtractedMessage(
                id=str(uuid.uuid4()),
                evidence_id=ev_sqlite.id,
                platform="whatsapp",
                sender=snd,
                receiver=rcv,
                message_text=txt,
                message_type=mtype,
                timestamp=msg_times[i],
                thread_id="+44-7700-900123",
                metadata_json=json.dumps({"media_name": "Q4_Financial_Report.pdf" if mtype == "document" else None}),
                extracted_at=created_time + timedelta(minutes=10)
            )
            db_session.add(m)
            messages.append(m)

        # Telegram Messages
        tg_data = [
            ("Michael Vance", "Executive Strategy Group", "[DEMO] All members, please verify receipt of Q4_Financial_Report.pdf.", "text"),
            ("Elena Rostova", "Executive Strategy Group", "[DEMO] Verified. Redacting account numbers from page 4 now.", "text"),
            ("David Chen", "Executive Strategy Group", "[DEMO] Private channel secured. Threat of audit discovery is low.", "text"),
            ("Michael Vance", "Executive Strategy Group", "[DEMO] Ensure no restricted disclosures are leaked to press.", "text"),
            ("Elena Rostova", "Executive Strategy Group", "[DEMO] Final financial report has been encrypted and archived.", "text"),
            ("David Chen", "Executive Strategy Group", "[DEMO] Server log rotation complete.", "text"),
        ]

        for j, (snd, rcv, txt, mtype) in enumerate(tg_data):
            m = ExtractedMessage(
                id=str(uuid.uuid4()),
                evidence_id=ev_telegram.id,
                platform="telegram",
                sender=snd,
                receiver=rcv,
                message_text=txt,
                message_type=mtype,
                timestamp=msg_times[6 + j],
                thread_id="Executive Strategy Group",
                metadata_json=json.dumps({"chat_name": "Executive Strategy Group"}),
                extracted_at=created_time + timedelta(minutes=12)
            )
            db_session.add(m)
            messages.append(m)

        db_session.flush()

        # 5. Create 2 Attachment records referencing the PDF
        att1 = Attachment(
            id=str(uuid.uuid4()),
            message_id=messages[1].id,
            evidence_id=ev_sqlite.id,
            filename="Q4_Financial_Report.pdf",
            file_path=pdf_path,
            file_type="document/pdf",
            file_size=size_pdf,
            sha256_hash=hash_pdf,
            created_at=created_time + timedelta(hours=1, minutes=5)
        )
        att2 = Attachment(
            id=str(uuid.uuid4()),
            message_id=messages[6].id,
            evidence_id=ev_telegram.id,
            filename="Q4_Financial_Report.pdf",
            file_path=pdf_path,
            file_type="document/pdf",
            file_size=size_pdf,
            sha256_hash=hash_pdf,
            created_at=created_time + timedelta(hours=1, minutes=30)
        )
        db_session.add_all([att1, att2])

        # 6. Create 3 RecoveredArtifact records (Carved files)
        rec_pdf = RecoveredArtifact(
            id=str(uuid.uuid4()),
            evidence_id=ev_sqlite.id,
            artifact_type="PDF",
            artifact_path=pdf_path,
            description=f"[DEMO] Carved PDF artifact at offset 0x4A20 via signature carving. SHA-256: {hash_pdf}",
            recovery_method="signature_carving",
            confidence_score=0.98,
            original_timestamp=created_time + timedelta(hours=1),
            recovered_at=created_time + timedelta(hours=1, minutes=2)
        )

        rec_jpg = RecoveredArtifact(
            id=str(uuid.uuid4()),
            evidence_id=ev_sqlite.id,
            artifact_type="JPG",
            artifact_path=jpg_path,
            description=f"[DEMO] Carved JPEG thumbnail at offset 0x8F10. SHA-256: {hash_jpg}",
            recovery_method="signature_carving",
            confidence_score=0.92,
            original_timestamp=created_time + timedelta(hours=1, minutes=10),
            recovered_at=created_time + timedelta(hours=1, minutes=12)
        )

        rec_docx = RecoveredArtifact(
            id=str(uuid.uuid4()),
            evidence_id=ev_sqlite.id,
            artifact_type="DOCX",
            artifact_path=docx_path,
            description=f"[DEMO] Carved Office OpenXML document from unallocated blocks. SHA-256: {hash_docx}",
            recovery_method="foremost",
            confidence_score=0.88,
            original_timestamp=created_time + timedelta(hours=1, minutes=20),
            recovered_at=created_time + timedelta(hours=1, minutes=22)
        )
        db_session.add_all([rec_pdf, rec_jpg, rec_docx])

        # 7. Create ArtifactClassification records
        for msg in messages:
            is_suspicious = any(kw in (msg.message_text or '').lower() for kw in ['confidential', 'secret', 'password', 'offshore', 'threat', 'leak'])
            label = "threat" if is_suspicious else "normal"
            conf = 0.94 if is_suspicious else 0.98
            clf = Classification(
                id=str(uuid.uuid4()),
                message_id=msg.id,
                model_name="ExplainableForensicClassifier-v1",
                model_version="1.0.0",
                label=label,
                confidence=conf,
                all_scores=json.dumps({"threat": conf if label == "threat" else 1.0 - conf, "normal": conf if label == "normal" else 1.0 - conf}),
                explanation_method="LIME + Keyword Attribution",
                explanation_data=json.dumps({
                    "matched_keywords": [kw for kw in ['confidential', 'secret', 'password', 'offshore'] if kw in (msg.message_text or '').lower()],
                    "confidence": conf
                }),
                classified_at=created_time + timedelta(hours=2)
            )
            db_session.add(clf)

        # 8. Create CorrelationResult records
        cor1 = CorrelationResult(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            source_entity="msgstore.db [WhatsApp]",
            target_entity="Q4_Financial_Report.pdf",
            relationship_type="references_file",
            strength=0.96,
            confidence=0.96,
            reason="[DEMO] Message WAMSG002 contains media reference with exact filename and temporal match.",
            evidence_count=2,
            details=json.dumps({"matched_hash": hash_pdf[:16]}),
            computed_at=created_time + timedelta(hours=3)
        )

        cor2 = CorrelationResult(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            source_entity="telegram_export.json [Telegram]",
            target_entity="Q4_Financial_Report.pdf",
            relationship_type="hash_identical",
            strength=1.0,
            confidence=1.0,
            reason="[DEMO] Cryptographic SHA-256 match confirms identical report shared across Telegram group.",
            evidence_count=1,
            details=json.dumps({"sha256": hash_pdf}),
            computed_at=created_time + timedelta(hours=3)
        )

        cor3 = CorrelationResult(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            source_entity="+44-7700-900123",
            target_entity="Michael Vance",
            relationship_type="co-conspirator_link",
            strength=0.85,
            confidence=0.85,
            reason="[DEMO] Both actors actively distributed the identical unreleased financial document within a 45-minute window.",
            evidence_count=4,
            details=json.dumps({"temporal_window_mins": 45}),
            computed_at=created_time + timedelta(hours=3)
        )
        db_session.add_all([cor1, cor2, cor3])

        # 9. Create TimelineEvent entries
        timeline_events_data = [
            ("evidence_acquisition", "Special Agent Jenkins", "msgstore.db acquired and SHA-256 cryptographic hash computed.", created_time),
            ("evidence_acquisition", "Special Agent Jenkins", "telegram_export.json acquired from desktop client.", created_time + timedelta(minutes=2)),
            ("file_recovery", "system", f"Signature carver carved PDF artifact 'Q4_Financial_Report.pdf' (SHA-256: {hash_pdf[:16]}...).", created_time + timedelta(hours=1, minutes=2)),
            ("artifact_extraction", "system", "Extracted 6 messages from WhatsApp msgstore.db database.", created_time + timedelta(hours=1, minutes=10)),
            ("artifact_extraction", "system", "Extracted 6 messages from Telegram JSON export.", created_time + timedelta(hours=1, minutes=12)),
            ("ai_classification", "ml_model", "Ran Explainable AI classifier; detected 4 high-risk keyword occurrences.", created_time + timedelta(hours=2)),
            ("evidence_correlation", "correlation_engine", "Graph engine correlated WhatsApp attachment reference to carved PDF with 96% confidence.", created_time + timedelta(hours=3)),
        ]

        for ev_type, actor, desc, ts in timeline_events_data:
            te = TimelineEvent(
                id=str(uuid.uuid4()),
                investigation_id=investigation_id,
                event_type=ev_type,
                event_description=f"[DEMO] {desc}",
                actor=actor,
                target="DEMO-001 Investigation",
                platform="system",
                timestamp=ts,
                created_at=datetime.utcnow()
            )
            db_session.add(te)

        # 10. Create ActivityFinding records
        finding1 = ActivityFinding(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            finding_type="document_exfiltration",
            title="Unauthorized Document Transmission Detected",
            description="[DEMO] Identification of Q4 financial statements transmitted across unapproved messaging applications.",
            priority="high",
            confidence=0.96,
            details=json.dumps({"document": "Q4_Financial_Report.pdf", "platforms": ["whatsapp", "telegram"]}),
            created_at=created_time + timedelta(hours=3, minutes=10)
        )

        finding2 = ActivityFinding(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            finding_type="sensitive_keywords",
            title="Confidentiality and Password Disclosure Keywords",
            description="[DEMO] Discovered discussions containing 'secret', 'confidential', and explicit archive passcodes.",
            priority="medium",
            confidence=0.89,
            details=json.dumps({"matched_terms": ["confidential", "secret", "AlphaSecure99"]}),
            created_at=created_time + timedelta(hours=3, minutes=15)
        )
        db_session.add_all([finding1, finding2])

        # 11. Create AuditLog entries
        audit1 = AuditLog(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            action="case_created",
            actor="Dr. Sarah Jenkins",
            target_type="investigation",
            target_id=investigation_id,
            details=json.dumps({"case_number": case_num, "status": "active"}),
            timestamp=created_time
        )
        audit2 = AuditLog(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            action="evidence_ingested",
            actor="Dr. Sarah Jenkins",
            target_type="evidence",
            target_id=ev_sqlite.id,
            details=json.dumps({"filename": "msgstore.db", "sha256": hash_sqlite}),
            timestamp=created_time + timedelta(minutes=5)
        )
        audit3 = AuditLog(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            action="correlation_completed",
            actor="system",
            target_type="investigation",
            target_id=investigation_id,
            details=json.dumps({"edges_discovered": 3, "findings_generated": 2}),
            timestamp=created_time + timedelta(hours=3, minutes=30)
        )
        db_session.add_all([audit1, audit2, audit3])

        # Commit everything
        db_session.commit()

        return {
            "status": "success",
            "investigation_id": investigation_id,
            "case_number": case_num,
            "evidence_count": 3,
            "messages_count": len(messages),
            "recovered_files_count": 3,
            "attachments_count": 2,
            "relationships_count": 3,
            "timeline_events_count": len(timeline_events_data),
            "findings_count": 2,
            "files_created": [msgstore_path, telegram_path, pdf_path, jpg_path, docx_path]
        }
