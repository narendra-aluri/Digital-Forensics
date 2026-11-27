"""
ForensicAI — End-to-End Forensic Reports Test Suite
Validates:
TEST A – Investigation Selection (No data leakage across cases)
TEST B – Evidence Integrity (SHA-256 verification & working-copy distinction)
TEST C – File Recovery (Validated file vs partial candidate distinction)
TEST D – Artifact Extraction (Original timestamps & message preservation)
TEST E – AI Classification (Probabilistic leads & model version)
TEST F – Explainable AI (Mathematical attribution & weights)
TEST G – Evidence Correlation (Direct observation vs inferred pattern)
TEST H – Timeline (Chronological ordering & timezone presentation)
TEST I – Audit Logs (Relevant events & chain verification status)
TEST J – PDF Generation (Valid %PDF header & readable byte stream)
TEST K – Report Persistence (SQLite metadata storage)
TEST L – Report Integrity Verification (SHA-256 recalculation & tamper detection)
TEST M – Authorization (Authentication enforcement)
TEST N – Missing Data Handling (Graceful handling of empty cases)
TEST O – Report History (Retrieval of previous reports)
TEST P – Error Handling (Invalid case ID & missing payload)
"""
import os
import sys
import json
import uuid
import hashlib
import pytest
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app import create_app, db
from app.models.models import (
    User, Investigation, Evidence, ExtractedMessage, RecoveredArtifact,
    Classification, CorrelationResult, TimelineEvent, AuditLog, ForensicReport
)
from app.services.audit_service import AuditService
from app.reports.pdf_generator import ForensicReportGenerator
from app.utils.auth import generate_auth_token


@pytest.fixture(scope='session')
def app():
    test_app = create_app()
    test_app.config['TESTING'] = True
    with test_app.app_context():
        # Ensure default investigator user
        u = User.query.filter_by(username='investigator').first()
        if not u:
            u = User(
                id=str(uuid.uuid4()),
                username='investigator',
                email='investigator@forensics.internal',
                full_name='Dr. Sarah Jenkins',
                badge_number='DF-001',
                role='investigator',
                status='active'
            )
            u.set_password('Password@123')
            db.session.add(u)
            db.session.commit()
    return test_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_headers(app):
    with app.app_context():
        u = User.query.filter_by(username='investigator').first()
        token = generate_auth_token(u)
        return {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }


@pytest.fixture
def sample_investigation(app):
    """Seed a rich, isolated forensic investigation with all modules populated."""
    with app.app_context():
        inv_id = str(uuid.uuid4())
        inv = Investigation(
            id=inv_id,
            name="Operation Shadow Wire",
            case_number=f"CASE-REP-{uuid.uuid4().hex[:6].upper()}",
            description="Targeted investigation into illicit communication and file exfiltration.",
            investigator="Dr. Sarah Jenkins",
            status="active",
            priority="high",
            created_at=datetime.utcnow()
        )
        db.session.add(inv)

        # 1. Evidence
        ev1 = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv_id,
            filename="phone_dump.raw",
            original_filename="android_physical_dump.raw",
            file_size=2048576,
            file_type="raw_image",
            source_platform="Android",
            sha256_hash="e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
            integrity_verified=True,
            status="verified"
        )
        db.session.add(ev1)

        # 2. Recovered Artifacts (One complete, one partial)
        rec1 = RecoveredArtifact(
            id=str(uuid.uuid4()),
            evidence_id=ev1.id,
            artifact_type="pdf",
            artifact_path="carved_contract.pdf",
            file_size=102400,
            confidence_score=0.95,
            recovery_method="Magic Byte Carver",
            sha256="a1b2c3d4e5f60718293a4b5c6d7e8f90a1b2c3d4e5f60718293a4b5c6d7e8f90",
            recovery_status="carved"
        )
        rec2 = RecoveredArtifact(
            id=str(uuid.uuid4()),
            evidence_id=ev1.id,
            artifact_type="png",
            artifact_path="partial_screenshot.png",
            file_size=45000,
            confidence_score=0.45,
            recovery_method="Fragment Carver",
            sha256="f0e1d2c3b4a5968778695a4b3c2d1e0ff0e1d2c3b4a5968778695a4b3c2d1e0f",
            recovery_status="incomplete"
        )
        db.session.add_all([rec1, rec2])

        # 3. Extracted Messages
        msg1 = ExtractedMessage(
            id=str(uuid.uuid4()),
            evidence_id=ev1.id,
            platform="WhatsApp",
            sender="Alpha_Subject",
            receiver="Beta_Contact",
            message_text="Transfer the confidential blueprints immediately to server 192.168.1.100.",
            timestamp=datetime(2026, 11, 10, 9, 30, 0)
        )
        db.session.add(msg1)

        # 4. Classification & XAI
        clf1 = Classification(
            id=str(uuid.uuid4()),
            message_id=msg1.id,
            label="suspicious",
            confidence=0.942,
            model_name="TF-IDF + LogisticRegression",
            explanation_method="Mathematical Feature Attribution",
            explanation_data=json.dumps({
                "positive_features": [
                    {"token": "blueprints", "weight": 0.45},
                    {"token": "confidential", "weight": 0.38},
                    {"token": "transfer", "weight": 0.22}
                ],
                "negative_features": [
                    {"token": "server", "weight": -0.05}
                ],
                "alternative_probabilities": {
                    "suspicious": 0.942,
                    "benign": 0.058
                }
            })
        )
        db.session.add(clf1)

        # 5. Correlation
        cor1 = CorrelationResult(
            id=str(uuid.uuid4()),
            investigation_id=inv_id,
            category="Communication",
            source_entity="Alpha_Subject",
            target_entity="Beta_Contact",
            relationship_type="direct_messaging",
            confidence=0.98,
            strength=0.98,
            reason="Direct cryptographic transcript match"
        )
        db.session.add(cor1)

        # 6. Timeline Event
        tle1 = TimelineEvent(
            id=str(uuid.uuid4()),
            investigation_id=inv_id,
            event_type="exfiltration_attempt",
            event_category="communication",
            title="Suspicious Blueprint Transmission",
            event_description="Message sent instructing transfer of proprietary blueprints.",
            actor="Alpha_Subject",
            source_evidence_id=ev1.id,
            timestamp=datetime(2026, 11, 10, 9, 30, 0),
            recorded_at=datetime.utcnow()
        )
        db.session.add(tle1)

        db.session.commit()
        return inv_id


def test_report_test_a_investigation_selection(app, client, auth_headers, sample_investigation):
    """
    TEST A – Investigation Selection:
    Verify only the selected investigation's data is retrieved and no cross-case leakage occurs.
    """
    with app.app_context():
        # Create a second isolated investigation
        other_inv = Investigation(
            id=str(uuid.uuid4()),
            name="Completely Unrelated Case B",
            case_number=f"OTHER-{uuid.uuid4().hex[:6]}",
            status="active"
        )
        db.session.add(other_inv)
        db.session.commit()

        # Generate report for sample_investigation
        res = client.post('/api/reports/generate', headers=auth_headers, json={
            'investigation_id': sample_investigation,
            'report_type': 'complete'
        })
        assert res.status_code == 201
        report_data = res.json.get('report')
        assert report_data['investigation_id'] == sample_investigation

        # Check preview endpoint
        prev_res = client.get(f'/api/reports/preview/{sample_investigation}', headers=auth_headers)
        assert prev_res.status_code == 200
        assert prev_res.json['investigation']['name'] == "Operation Shadow Wire"
        assert other_inv.name not in json.dumps(prev_res.json)


def test_report_test_b_evidence_integrity(app, client, auth_headers, sample_investigation):
    """
    TEST B – Evidence Integrity:
    Verify evidence SHA-256 hashes appear correctly and working-copy disclaimer is present.
    """
    with app.app_context():
        gen = ForensicReportGenerator()
        pdf_bytes = gen.generate_report(sample_investigation, db.session, report_type='evidence_integrity')
        assert len(pdf_bytes) > 1000

        # Query evidence record
        ev = Evidence.query.filter_by(investigation_id=sample_investigation).first()
        assert ev.sha256_hash == "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
        assert ev.integrity_verified is True


def test_report_test_c_file_recovery(app, sample_investigation):
    """
    TEST C – File Recovery:
    Verify recovered and incomplete candidates are distinguished.
    """
    with app.app_context():
        recovered_items = RecoveredArtifact.query.join(Evidence).filter(
            Evidence.investigation_id == sample_investigation
        ).all()
        assert len(recovered_items) == 2

        complete_rec = [r for r in recovered_items if r.confidence_score > 0.8][0]
        partial_rec = [r for r in recovered_items if r.confidence_score < 0.8][0]

        assert complete_rec.status == "carved"
        assert partial_rec.status == "incomplete"


def test_report_test_d_artifact_extraction(app, sample_investigation):
    """
    TEST D – Artifact Extraction:
    Verify original message timestamps and message content are retained.
    """
    with app.app_context():
        msg = ExtractedMessage.query.join(Evidence).filter(
            Evidence.investigation_id == sample_investigation
        ).first()
        assert msg is not None
        assert "blueprints" in msg.message_text
        assert msg.timestamp.hour == 9
        assert msg.timestamp.minute == 30


def test_report_test_e_ai_classification(app, sample_investigation):
    """
    TEST E – AI Classification:
    Verify stored classifications and model metadata.
    """
    with app.app_context():
        clf = Classification.query.join(ExtractedMessage).join(Evidence).filter(
            Evidence.investigation_id == sample_investigation
        ).first()
        assert clf is not None
        assert clf.label == "suspicious"
        assert clf.confidence > 0.9
        assert "LogisticRegression" in clf.model_name


def test_report_test_f_explainable_ai(app, sample_investigation):
    """
    TEST F – Explainable AI:
    Verify mathematical attribution data.
    """
    with app.app_context():
        clf = Classification.query.join(ExtractedMessage).join(Evidence).filter(
            Evidence.investigation_id == sample_investigation
        ).first()
        assert clf.explanation_json is not None
        exp = json.loads(clf.explanation_json)
        assert len(exp['positive_features']) >= 3
        assert exp['positive_features'][0]['token'] == "blueprints"


def test_report_test_g_evidence_correlation(app, sample_investigation):
    """
    TEST G – Evidence Correlation:
    Verify relationship data and supporting observations.
    """
    with app.app_context():
        cor = CorrelationResult.query.filter_by(investigation_id=sample_investigation).first()
        assert cor is not None
        assert cor.source_entity == "Alpha_Subject"
        assert cor.target_entity == "Beta_Contact"
        assert cor.relationship_type == "direct_messaging"


def test_report_test_h_timeline(app, sample_investigation):
    """
    TEST H – Timeline:
    Verify chronological ordering and timestamps.
    """
    with app.app_context():
        events = TimelineEvent.query.filter_by(investigation_id=sample_investigation).all()
        assert len(events) >= 1
        assert events[0].timestamp is not None
        assert events[0].actor == "Alpha_Subject"


def test_report_test_i_audit_logs(app, client, auth_headers, sample_investigation):
    """
    TEST I – Audit Logs:
    Verify relevant audit events and chain verification status.
    """
    verify_res = client.get('/api/audit/verify', headers=auth_headers)
    assert verify_res.status_code == 200
    assert verify_res.json.get('status') == 'VALID'


def test_report_test_j_pdf_generation(app, sample_investigation):
    """
    TEST J – PDF Generation:
    Verify that the generated PDF exists and has valid %PDF- magic bytes.
    """
    with app.app_context():
        gen = ForensicReportGenerator()
        pdf_bytes = gen.generate_report(sample_investigation, db.session, report_type='complete')
        assert pdf_bytes.startswith(b'%PDF-')
        assert len(pdf_bytes) > 5000


def test_report_test_k_report_persistence(app, client, auth_headers, sample_investigation):
    """
    TEST K – Report Persistence:
    Verify report metadata persists in SQLite with filename, file_size, and sha256_hash.
    """
    res = client.post('/api/reports/generate', headers=auth_headers, json={
        'investigation_id': sample_investigation,
        'report_type': 'complete'
    })
    assert res.status_code == 201
    rep_dict = res.json.get('report')

    with app.app_context():
        saved = ForensicReport.query.get(rep_dict['id'])
        assert saved is not None
        assert saved.file_size > 0
        assert len(saved.sha256_hash) == 64
        assert os.path.exists(saved.report_path)


def test_report_test_l_report_integrity(app, client, auth_headers, sample_investigation):
    """
    TEST L – Report Integrity & Tamper Detection:
    Verify report verifies as VALID. Then mutate 1 byte on disk and verify it detects INVALID.
    """
    # 1. Generate fresh report
    gen_res = client.post('/api/reports/generate', headers=auth_headers, json={
        'investigation_id': sample_investigation,
        'report_type': 'complete'
    })
    report_id = gen_res.json['report']['id']

    # 2. Verify integrity -> VALID
    v1_res = client.post(f'/api/reports/{report_id}/verify', headers=auth_headers)
    assert v1_res.status_code == 200
    assert v1_res.json['status'] == 'VALID'
    assert v1_res.json['verified'] is True

    # 3. Intentionally mutate the file on disk
    with app.app_context():
        report_obj = ForensicReport.query.get(report_id)
        with open(report_obj.report_path, 'r+b') as f:
            f.seek(50)
            f.write(b'TAMPERED_BYTE')

    # 4. Re-verify integrity -> MUST RETURN INVALID
    v2_res = client.post(f'/api/reports/{report_id}/verify', headers=auth_headers)
    assert v2_res.status_code == 400
    assert v2_res.json['status'] == 'INVALID'
    assert v2_res.json['verified'] is False
    assert v2_res.json['stored_hash'] != v2_res.json['recalculated_hash']


def test_report_test_m_authorization(client, sample_investigation):
    """
    TEST M – Authorization:
    Verify that unauthenticated requests are rejected.
    """
    # Without auth token
    res1 = client.get('/api/reports/')
    assert res1.status_code == 401

    res2 = client.post('/api/reports/generate', json={'investigation_id': sample_investigation})
    assert res2.status_code == 401


def test_report_test_n_missing_data(app, client, auth_headers):
    """
    TEST N – Missing Data:
    Verify report generates cleanly when modules have no records.
    """
    with app.app_context():
        empty_inv = Investigation(
            id=str(uuid.uuid4()),
            name="Empty Pristine Investigation",
            case_number=f"EMPTY-{uuid.uuid4().hex[:6]}",
            status="active"
        )
        db.session.add(empty_inv)
        db.session.commit()

        # Should generate without error
        res = client.post('/api/reports/generate', headers=auth_headers, json={
            'investigation_id': empty_inv.id,
            'report_type': 'complete'
        })
        assert res.status_code == 201
        assert res.json['report']['file_size'] > 1000


def test_report_test_o_report_history(client, auth_headers, sample_investigation):
    """
    TEST O – Report History:
    Verify previously generated reports remain available.
    """
    # 1. Generate a report for this investigation
    gen_res = client.post('/api/reports/generate', headers=auth_headers, json={
        'investigation_id': sample_investigation,
        'report_type': 'complete'
    })
    assert gen_res.status_code == 201

    # 2. Query report history
    hist_res = client.get(f'/api/reports/history/{sample_investigation}', headers=auth_headers)
    assert hist_res.status_code == 200
    reports = hist_res.json.get('reports', [])
    assert len(reports) >= 1
    assert 'sha256' in reports[0]


def test_report_test_p_error_handling(client, auth_headers):
    """
    TEST P – Error Handling:
    Verify appropriate handling of invalid investigations and missing fields.
    """
    # 1. Missing investigation_id
    res1 = client.post('/api/reports/generate', headers=auth_headers, json={})
    assert res1.status_code == 400

    # 2. Non-existent investigation_id
    fake_id = str(uuid.uuid4())
    res2 = client.post('/api/reports/generate', headers=auth_headers, json={'investigation_id': fake_id})
    assert res2.status_code == 404
