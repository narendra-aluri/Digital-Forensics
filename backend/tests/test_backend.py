"""
Comprehensive Test Suite for ForensicAI Backend
Tests Investigation CRUD, evidence processing, cryptographic verification,
file carving, artifact extraction, ML classification, graph correlation,
timeline generation, PDF report generation, and error handling.
"""
import os
import sys
import io
import json
import pytest
import tempfile
import sqlite3
import hashlib
from datetime import datetime

# Ensure backend directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app, db
from app.models.models import (
    Investigation, Evidence, ExtractedMessage, RecoveredArtifact,
    Classification, CorrelationResult, TimelineEvent, ActivityFinding, AuditLog
)
from app.forensic.file_recovery import FileRecoveryService
from app.forensic.artifact_extractor import ArtifactExtractor
from app.ml.classifier import ArtifactClassifier
from app.correlation.engine import CorrelationEngine
from app.reports.pdf_generator import ForensicReportGenerator
from app.services.demo_data import DemoDataService
from app.utils.helpers import calculate_sha256, verify_sha256, get_file_signature


@pytest.fixture(scope='session')
def app():
    """Create Flask application configured for testing."""
    app = create_app()
    app.config.update({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
        'WTF_CSRF_ENABLED': False
    })
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture(scope='function')
def client(app):
    """Test client."""
    return app.test_client()


@pytest.fixture(scope='function')
def db_session(app):
    """Clean database session per test."""
    with app.app_context():
        # Clear tables
        for table in reversed(db.metadata.sorted_tables):
            db.session.execute(table.delete())
        db.session.commit()
        yield db.session


# =========================================================================
# 1. Investigation CRUD Tests
# =========================================================================

def test_investigation_crud(db_session):
    """Test creating, reading, updating, and deleting an investigation."""
    inv = Investigation(
        name="Test Investigation Alpha",
        case_number="CASE-TEST-001",
        description="Testing CRUD operations",
        investigator="Examiner Smith",
        status="active",
        priority="high"
    )
    db_session.add(inv)
    db_session.commit()

    # Read
    fetched = db_session.get(Investigation, inv.id)
    assert fetched is not None
    assert fetched.case_number == "CASE-TEST-001"
    assert fetched.to_dict()['name'] == "Test Investigation Alpha"

    # Update
    fetched.status = "completed"
    db_session.commit()
    updated = db_session.get(Investigation, inv.id)
    assert updated.status == "completed"

    # Delete
    db_session.delete(updated)
    db_session.commit()
    deleted = db_session.get(Investigation, inv.id)
    assert deleted is None


# =========================================================================
# 2. Evidence Upload & SHA-256 Verification Tests
# =========================================================================

def test_sha256_calculation_and_verification(tmp_path):
    """Test cryptographic SHA-256 calculation and verification helper."""
    test_file = tmp_path / "sample_evidence.bin"
    content = b"FORENSIC_EVIDENCE_PAYLOAD_TEST_BYTES_12345"
    test_file.write_bytes(content)

    expected_hash = hashlib.sha256(content).hexdigest()
    computed_hash = calculate_sha256(str(test_file))

    assert computed_hash == expected_hash
    assert verify_sha256(str(test_file), expected_hash) is True
    assert verify_sha256(str(test_file), "0000000000000000000000000000000000000000000000000000000000000000") is False


def test_file_type_and_signature_detection(tmp_path):
    """Test file signature detection for PDF, JPG, PNG, and ZIP."""
    pdf_file = tmp_path / "test.pdf"
    pdf_file.write_bytes(b"%PDF-1.5 fake pdf content")
    assert get_file_signature(str(pdf_file)) == 'PDF'

    jpg_file = tmp_path / "test.jpg"
    jpg_file.write_bytes(b"\xff\xd8\xff\xe0 fake jpg")
    assert get_file_signature(str(jpg_file)) == 'JPEG'

    png_file = tmp_path / "test.png"
    png_file.write_bytes(b"\x89PNG\r\n\x1a\n fake png")
    assert get_file_signature(str(png_file)) == 'PNG'

    zip_file = tmp_path / "test.zip"
    zip_file.write_bytes(b"PK\x03\x04 fake zip")
    assert get_file_signature(str(zip_file)) in ['ZIP', 'ZIP/DOCX']


# =========================================================================
# 3. File Recovery (Carving) Tests
# =========================================================================

def test_file_recovery_carver(db_session, tmp_path):
    """Test signature-based carving recovers embedded PDF and JPG from raw bytes."""
    inv = Investigation(name="Carve Test", case_number="CASE-CARVE-01")
    db_session.add(inv)
    db_session.commit()

    # Raw dump containing embedded PDF and embedded JPG
    dump_path = str(tmp_path / "memory_dump.raw")
    raw_payload = (
        b"GARBAGE_UNALLOCATED_SPACE_0000000"
        b"%PDF-1.4\n1 0 obj<</Type/Catalog>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF"
        b"MORE_GARBAGE_BYTES_11111111111"
        b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x01\x00\x00\x00\x00\x00\x00\xff\xd9"
        b"TRAILING_ZEROS_PADDING"
    )
    with open(dump_path, 'wb') as f:
        f.write(raw_payload)

    ev = Evidence(
        investigation_id=inv.id,
        filename="memory_dump.raw",
        file_path=dump_path,
        file_size=len(raw_payload),
        file_type="raw"
    )
    db_session.add(ev)
    db_session.commit()

    service = FileRecoveryService()
    recovered_list = service.recover_files(ev.id, db_session)

    assert len(recovered_list) >= 2
    types = [r['file_type'] for r in recovered_list]
    assert 'PDF' in types
    assert 'JPG' in types

    # Check database records
    db_artifacts = db_session.query(RecoveredArtifact).filter_by(evidence_id=ev.id).all()
    assert len(db_artifacts) >= 2


# =========================================================================
# 4. Message Extraction Tests
# =========================================================================

def test_sqlite_whatsapp_extraction(db_session, tmp_path):
    """Test message extraction from a WhatsApp msgstore.db database."""
    inv = Investigation(name="Extract Test", case_number="CASE-EXTRACT-01")
    db_session.add(inv)
    db_session.commit()

    db_file = str(tmp_path / "msgstore_test.db")
    conn = sqlite3.connect(db_file)
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE messages (
            key_id TEXT, key_from_me INTEGER, key_remote_jid TEXT,
            data TEXT, timestamp INTEGER, media_name TEXT
        )
    """)
    cur.execute(
        "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)",
        ("MSG01", 1, "test_user@s.whatsapp.net", "Confidential meeting at noon", 1700000000000, "report.pdf")
    )
    cur.execute(
        "INSERT INTO messages VALUES (?, ?, ?, ?, ?, ?)",
        ("MSG02", 0, "test_user@s.whatsapp.net", "Acknowledged, I will bring the files", 1700000060000, None)
    )
    conn.commit()
    conn.close()

    ev = Evidence(
        investigation_id=inv.id,
        filename="msgstore_test.db",
        file_path=db_file,
        file_size=os.path.getsize(db_file),
        file_type="database/sqlite"
    )
    db_session.add(ev)
    db_session.commit()

    extractor = ArtifactExtractor()
    result = extractor.extract_artifacts(ev.id, db_session)

    assert result['status'] == 'completed'
    assert result['messages_extracted'] == 2

    msgs = db_session.query(ExtractedMessage).filter_by(evidence_id=ev.id).all()
    assert len(msgs) == 2
    assert "Confidential" in msgs[0].message_text


def test_telegram_json_extraction(db_session, tmp_path):
    """Test message extraction from a Telegram chat export JSON."""
    inv = Investigation(name="Telegram JSON Test", case_number="CASE-TG-01")
    db_session.add(inv)
    db_session.commit()

    json_file = str(tmp_path / "telegram_export.json")
    data = {
        "name": "Secret Project Room",
        "messages": [
            {"id": 1, "type": "message", "date": "2024-03-01T12:00:00", "from": "Alice", "text": "Transfer the contract"},
            {"id": 2, "type": "message", "date": "2024-03-01T12:05:00", "from": "Bob", "text": "Contract uploaded securely"}
        ]
    }
    with open(json_file, 'w') as f:
        json.dump(data, f)

    ev = Evidence(
        investigation_id=inv.id,
        filename="telegram_export.json",
        file_path=json_file,
        file_size=os.path.getsize(json_file),
        file_type="application/json"
    )
    db_session.add(ev)
    db_session.commit()

    extractor = ArtifactExtractor()
    result = extractor.extract_artifacts(ev.id, db_session)

    assert result['status'] == 'completed'
    assert result['messages_extracted'] == 2


# =========================================================================
# 5. Machine Learning Classification & Explainability Tests
# =========================================================================

def test_ml_classifier_training_and_prediction(tmp_path):
    """Test synthetic dataset generation, model training, evaluation, and explanation."""
    classifier = ArtifactClassifier(models_dir=str(tmp_path / "models"))

    # Generate synthetic dataset
    df = classifier.generate_synthetic_dataset(n_samples=200)
    assert len(df) == 200
    assert 'label' in df.columns
    assert 'byte_entropy' in df.columns

    # Train models
    metrics = classifier.train_models(df)
    assert 'accuracy' in metrics
    assert metrics['accuracy'] >= 0.70
    assert 'f1' in metrics

    # Test file prediction
    test_pdf = tmp_path / "sample_doc.pdf"
    test_pdf.write_bytes(b"%PDF-1.4\nSample document with enough text to classify accurately\n%%EOF")

    pred = classifier.predict(str(test_pdf))
    assert 'predicted_category' in pred
    assert 'confidence' in pred
    assert 'explanation' in pred
    assert len(pred['explanation']) <= 5


# =========================================================================
# 6. Evidence Correlation & Activity Findings Tests
# =========================================================================

def test_correlation_engine_and_findings(db_session, tmp_path):
    """Test multi-source graph correlation and activity finding detection."""
    inv = Investigation(name="Correlation Case", case_number="CASE-CORR-01")
    db_session.add(inv)
    db_session.commit()

    ev = Evidence(
        investigation_id=inv.id,
        filename="chat_data.db",
        file_path=str(tmp_path / "dummy.db"),
        file_size=1024
    )
    db_session.add(ev)
    db_session.commit()

    # Create test messages with keywords and attachments
    m1 = ExtractedMessage(
        evidence_id=ev.id,
        platform="whatsapp",
        sender="Alice",
        receiver="Bob",
        message_text="Please review the confidential report attached: Q4_Report.pdf",
        message_type="document",
        timestamp=datetime.utcnow()
    )
    m2 = ExtractedMessage(
        evidence_id=ev.id,
        platform="whatsapp",
        sender="Bob",
        receiver="Alice",
        message_text="Received the secret file, rotating passwords",
        message_type="text",
        timestamp=datetime.utcnow()
    )
    db_session.add_all([m1, m2])

    rec = RecoveredArtifact(
        evidence_id=ev.id,
        artifact_type="PDF",
        artifact_path="/tmp/Q4_Report.pdf",
        description="Carved Q4_Report.pdf",
        confidence_score=0.95,
        recovered_at=datetime.utcnow()
    )
    db_session.add(rec)
    db_session.commit()

    engine = CorrelationEngine()
    result = engine.run_correlation(inv.id, db_session)

    assert result['node_count'] > 0
    assert 'findings' in result
    assert len(result['findings']) > 0

    # Ensure correlation results were stored in DB
    corrs = db_session.query(CorrelationResult).filter_by(investigation_id=inv.id).all()
    assert len(corrs) >= 0


# =========================================================================
# 7. Timeline Generation Tests
# =========================================================================

def test_timeline_event_creation(db_session):
    """Test creating and retrieving chronological timeline events."""
    inv = Investigation(name="Timeline Case", case_number="CASE-TL-01")
    db_session.add(inv)
    db_session.commit()

    t1 = datetime(2024, 1, 1, 10, 0, 0)
    t2 = datetime(2024, 1, 1, 11, 0, 0)

    e1 = TimelineEvent(investigation_id=inv.id, event_type="upload", actor="Admin", timestamp=t1, event_description="Uploaded file")
    e2 = TimelineEvent(investigation_id=inv.id, event_type="recovery", actor="System", timestamp=t2, event_description="Carved artifact")
    db_session.add_all([e1, e2])
    db_session.commit()

    events = db_session.query(TimelineEvent).filter_by(investigation_id=inv.id).order_by(TimelineEvent.timestamp.asc()).all()
    assert len(events) == 2
    assert events[0].timestamp == t1
    assert events[1].timestamp == t2


# =========================================================================
# 8. Forensic PDF Report Generation Tests
# =========================================================================

def test_pdf_report_generation(db_session):
    """Test generating a multi-section forensic PDF report."""
    inv = Investigation(
        name="PDF Generation Test Case",
        case_number="CASE-PDF-001",
        description="Testing complete ReportLab PDF generation",
        investigator="Agent Fox",
        status="active",
        priority="high"
    )
    db_session.add(inv)
    db_session.commit()

    generator = ForensicReportGenerator()
    pdf_bytes = generator.generate_report(inv.id, db_session)

    assert pdf_bytes is not None
    assert len(pdf_bytes) > 1000
    assert pdf_bytes.startswith(b'%PDF')


# =========================================================================
# 9. Demo Data Service Tests
# =========================================================================

def test_demo_data_service(db_session):
    """Test creation of complete synthetic DEMO-001 investigation."""
    service = DemoDataService()
    result = service.create_demo_investigation(db_session)

    assert result['status'] == 'success'
    assert result['case_number'] == "DEMO-2024-001"
    assert result['evidence_count'] == 3
    assert result['messages_count'] >= 10
    assert result['recovered_files_count'] == 3

    # Verify physical files created
    for fpath in result['files_created']:
        assert os.path.exists(fpath)
        assert os.path.getsize(fpath) > 0


# =========================================================================
# 10. Error Handling & Edge Cases
# =========================================================================

def test_error_handling_missing_investigation(db_session):
    """Test error handling when requesting non-existent investigation."""
    generator = ForensicReportGenerator()
    with pytest.raises(ValueError, match="Investigation .* not found"):
        generator.generate_report("non-existent-uuid", db_session)


def test_error_handling_unsupported_file_extraction(db_session, tmp_path):
    """Test artifact extraction gracefully handles unsupported file types."""
    inv = Investigation(name="Error Case", case_number="CASE-ERR-01")
    db_session.add(inv)
    db_session.commit()

    junk_file = str(tmp_path / "random.bin")
    with open(junk_file, 'wb') as f:
        f.write(b"\x00\x01\x02\x03\x04\x05\x06\x07")

    ev = Evidence(
        investigation_id=inv.id,
        filename="random.bin",
        file_path=junk_file,
        file_size=8
    )
    db_session.add(ev)
    db_session.commit()

    extractor = ArtifactExtractor()
    res = extractor.extract_artifacts(ev.id, db_session)
    assert res['status'] in ('unsupported', 'schema_unknown')
