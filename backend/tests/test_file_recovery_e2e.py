import os
import sys
import io
import json
import uuid
import pytest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app import create_app, db
from app.models.models import Investigation, Evidence, RecoveredArtifact, User
from app.utils.auth import generate_auth_token

@pytest.fixture
def test_client():
    app = create_app()
    app.config['TESTING'] = True
    with app.test_client() as client:
        with app.app_context():
            yield client

@pytest.fixture
def auth_headers(test_client):
    with test_client.application.app_context():
        user = User.query.filter_by(username='investigator').first()
        if not user:
            user = User(
                id=str(uuid.uuid4()),
                username='investigator',
                role='investigator',
                is_active=True
            )
            user.set_password('Password@123')
            db.session.add(user)
            db.session.commit()
        token = generate_auth_token(user)
        return {'Authorization': f'Bearer {token}'}

def test_file_recovery_test_a_json_no_candidates(test_client, auth_headers, tmp_path):
    """
    TEST A:
    JSON messaging dataset containing ordinary messages.
    Expected: Scan completes with 0 candidates detected.
    """
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name="Test A - JSON Dataset",
            case_number=f"CASE-TEST-A-{uuid.uuid4().hex[:6].upper()}",
            status="active"
        )
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

        json_file_path = str(tmp_path / "messages.json")
        json_content = json.dumps([
            {"sender": "Alice", "receiver": "Bob", "text": "Meeting at 3 PM today."},
            {"sender": "Bob", "receiver": "Alice", "text": "Understood, see you there."}
        ]).encode('utf-8')
        with open(json_file_path, 'wb') as f:
            f.write(json_content)

        ev = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv_id,
            filename="messages.json",
            file_path=json_file_path,
            file_size=len(json_content),
            file_type="json",
            status="uploaded"
        )
        db.session.add(ev)
        db.session.commit()
        ev_id = ev.id

    # 1. Start recovery
    res = test_client.post('/api/recovery/start', json={'evidence_id': ev_id}, headers=auth_headers)
    assert res.status_code == 200
    res_data = res.get_json()
    assert res_data['success'] is True
    assert res_data['operation_completed'] is True
    assert res_data['candidates_detected'] == 0
    assert "no supported file signatures were detected" in res_data['message'].lower()

    # 2. Database verification: 0 records inserted
    with test_client.application.app_context():
        artifacts_in_db = RecoveredArtifact.query.filter_by(evidence_id=ev_id).all()
        assert len(artifacts_in_db) == 0

    # 3. Results API verification
    res_results = test_client.get(f'/api/recovery/results?investigation_id={inv_id}', headers=auth_headers)
    assert res_results.status_code == 200
    results_json = res_results.get_json()
    assert results_json['success'] is True
    assert results_json['count'] == 0
    assert len(results_json['data']) == 0

def test_file_recovery_test_b_pdf_candidate(test_client, auth_headers, tmp_path):
    """
    TEST B:
    Supported PDF file containing recognizable PDF signature.
    Expected: Scanner detects PDF candidate with status UNKNOWN / NOT_VALIDATED.
    """
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name="Test B - PDF Evidence",
            case_number=f"CASE-TEST-B-{uuid.uuid4().hex[:6].upper()}",
            status="active"
        )
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

        pdf_file_path = str(tmp_path / "confidential_document.pdf")
        pdf_content = (
            b"%PDF-1.5\n"
            b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n"
            b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n"
            b"trailer\n<< /Root 1 0 R >>\n%%EOF"
        )
        with open(pdf_file_path, 'wb') as f:
            f.write(pdf_content)

        ev = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv_id,
            filename="confidential_document.pdf",
            file_path=pdf_file_path,
            file_size=len(pdf_content),
            file_type="pdf",
            status="uploaded"
        )
        db.session.add(ev)
        db_session = db.session
        db_session.commit()
        ev_id = ev.id

    # 1. Start recovery
    res = test_client.post('/api/recovery/start', json={'evidence_id': ev_id}, headers=auth_headers)
    assert res.status_code == 200
    res_data = res.get_json()
    assert res_data['success'] is True
    assert res_data['candidates_detected'] >= 1
    assert "candidate file(s) detected" in res_data['message']

    # 2. Database verification
    with test_client.application.app_context():
        artifacts = RecoveredArtifact.query.filter_by(evidence_id=ev_id).all()
        assert len(artifacts) >= 1
        art = artifacts[0]
        assert art.artifact_type == 'PDF'
        assert art.recovery_status == 'UNKNOWN'
        assert art.validation_status == 'NOT_VALIDATED'
        assert art.confidence_score is None
        assert art.sha256 is not None and len(art.sha256) == 64
        assert art.file_offset == 0
        assert os.path.exists(art.artifact_path)

    # 3. Results API verification
    res_results = test_client.get(f'/api/recovery/results?investigation_id={inv_id}', headers=auth_headers)
    assert res_results.status_code == 200
    results_json = res_results.get_json()
    assert results_json['success'] is True
    assert results_json['count'] >= 1
    found_item = results_json['data'][0]
    assert found_item['file_type'] == 'PDF'
    assert found_item['recovery_status'] == 'UNKNOWN'
    assert found_item['validation_status'] == 'NOT_VALIDATED'
    assert found_item['confidence'] is None
    assert found_item['offset'] == 0

def test_file_recovery_test_c_embedded_png(test_client, auth_headers, tmp_path):
    """
    TEST C:
    Synthetic raw evidence file containing an embedded PNG signature at non-zero offset.
    Expected: Scanner detects candidate at correct offset.
    """
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name="Test C - Embedded PNG in Raw",
            case_number=f"CASE-TEST-C-{uuid.uuid4().hex[:6].upper()}",
            status="active"
        )
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

        raw_file_path = str(tmp_path / "raw_image.raw")
        padding_prefix = b"X" * 256  # 256 bytes prefix padding -> offset 256
        png_magic = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x10\x00\x00\x00\x10\x08\x06\x00\x00\x00IEND\xaeB`\x82"
        padding_suffix = b"Y" * 128
        raw_content = padding_prefix + png_magic + padding_suffix

        with open(raw_file_path, 'wb') as f:
            f.write(raw_content)

        ev = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv_id,
            filename="raw_image.raw",
            file_path=raw_file_path,
            file_size=len(raw_content),
            file_type="raw",
            status="uploaded"
        )
        db.session.add(ev)
        db.session.commit()
        ev_id = ev.id

    # 1. Start recovery
    res = test_client.post('/api/recovery/start', json={'evidence_id': ev_id}, headers=auth_headers)
    assert res.status_code == 200
    res_data = res.get_json()
    assert res_data['success'] is True
    assert res_data['candidates_detected'] >= 1

    # 2. Database verification
    with test_client.application.app_context():
        artifacts = RecoveredArtifact.query.filter_by(evidence_id=ev_id).all()
        assert len(artifacts) >= 1
        png_artifact = [a for a in artifacts if a.artifact_type == 'PNG'][0]
        assert png_artifact.file_offset == 256
        assert png_artifact.recovery_status == 'UNKNOWN'
        assert png_artifact.validation_status == 'NOT_VALIDATED'
        assert png_artifact.confidence_score is None

    # 3. Results API verification with evidence_id filtering
    res_results = test_client.get(f'/api/recovery/results?evidence_id={ev_id}', headers=auth_headers)
    assert res_results.status_code == 200
    results_json = res_results.get_json()
    assert results_json['count'] >= 1
    item = results_json['data'][0]
    assert item['offset'] == 256
    assert item['file_type'] == 'PNG'

def test_file_recovery_error_handling(test_client, auth_headers):
    """
    TEST D: Error handling
    Non-existent evidence or missing file returns proper HTTP error.
    """
    # Missing evidence ID
    res = test_client.post('/api/recovery/start', json={}, headers=auth_headers)
    assert res.status_code == 400
    assert res.get_json()['code'] == 'MISSING_EVIDENCE_ID'

    # Non-existent evidence ID
    res = test_client.post('/api/recovery/start', json={'evidence_id': str(uuid.uuid4())}, headers=auth_headers)
    assert res.status_code == 404
    assert res.get_json()['code'] == 'EVIDENCE_NOT_FOUND'
