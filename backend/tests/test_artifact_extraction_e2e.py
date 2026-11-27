import os
import sys
import json
import uuid
import pytest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app import create_app, db
from app.models.models import Investigation, Evidence, ExtractedMessage, User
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


def test_artifact_extraction_test_a_synthetic_json(test_client, auth_headers):
    """
    TEST A – Synthetic JSON:
    - Use datasets/demo_case/sample_messages.json
    - Run artifact extraction
    - Verify 4 synthetic messages are correctly parsed
    - Verify SQLite database persistence
    - Retrieve via results API
    - Confirm all fields (message_id, sender, receiver, message, timestamp, platform, source_evidence)
    """
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )
    assert os.path.exists(sample_json_path), f"Sample messages dataset not found at {sample_json_path}"

    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name="Test A - Synthetic Messaging Investigation",
            case_number=f"CASE-EXT-A-{uuid.uuid4().hex[:6].upper()}",
            status="active"
        )
        db.session.add(inv)
        db.session.flush()

        import hashlib
        h = hashlib.sha256()
        with open(sample_json_path, 'rb') as f:
            h.update(f.read())
        sha256_hash = h.hexdigest()

        evidence = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="sample_messages.json",
            file_path=sample_json_path,
            file_size=os.path.getsize(sample_json_path),
            file_type="json",
            sha256_hash=sha256_hash,
            source_platform="Synthetic Messaging Dataset",
            status="pending"
        )
        db.session.add(evidence)
        db.session.commit()
        inv_id = inv.id
        ev_id = evidence.id

    # Execute extraction API
    res = test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )
    assert res.status_code == 200, f"Extraction failed: {res.data.decode()}"
    data = res.get_json()
    assert data['success'] is True
    assert data['messages_extracted'] == 4
    assert data['data']['new_messages_extracted'] == 4

    # Verify SQLite database persistence
    with test_client.application.app_context():
        saved_messages = ExtractedMessage.query.filter_by(evidence_id=ev_id).order_by(ExtractedMessage.timestamp.asc()).all()
        assert len(saved_messages) == 4, f"Expected 4 messages in DB, got {len(saved_messages)}"

        # Validate message contents against sample_messages.json
        msg1, msg2, msg3, msg4 = saved_messages
        assert msg1.sender == "employee01" and msg1.receiver == "employee02"
        assert msg1.message_text == "Please review the project document."
        assert msg1.platform == "Synthetic Messaging Dataset"

        assert msg2.sender == "employee02" and msg2.receiver == "employee01"
        assert msg2.message_text == "I will review it today."

        assert msg3.sender == "employee01" and msg3.receiver == "employee03"
        assert msg3.message_text == "The meeting is scheduled for tomorrow."

        assert msg4.sender == "employee03" and msg4.receiver == "employee01"
        assert msg4.message_text == "Received. Thank you."

    # Retrieve through GET /api/extraction/results
    res_get = test_client.get(
        f'/api/extraction/results?investigation_id={inv_id}',
        headers=auth_headers
    )
    assert res_get.status_code == 200
    get_data = res_get.get_json()
    assert get_data['success'] is True
    assert len(get_data['messages']) == 4

    first = get_data['messages'][0]
    assert first['message_id'] == "MSG001"
    assert first['source_evidence'] == "sample_messages.json"
    assert first['investigation_id'] == inv_id
    assert first['sender'] == "employee01"
    assert first['receiver'] == "employee02"


def test_artifact_extraction_test_b_repeated_extraction(test_client, auth_headers):
    """
    TEST B – Repeated extraction:
    - Run extraction again on the same evidence
    - Verify duplicate records are NOT created
    - Confirm DB count remains exactly 4
    """
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )

    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name="Test B - Repeated Extraction",
            case_number=f"CASE-EXT-B-{uuid.uuid4().hex[:6].upper()}",
            status="active"
        )
        db.session.add(inv)
        db.session.flush()

        evidence = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="sample_messages.json",
            file_path=sample_json_path,
            file_size=os.path.getsize(sample_json_path),
            file_type="json",
            sha256_hash="abc123sha",
            status="pending"
        )
        db.session.add(evidence)
        db.session.commit()
        ev_id = evidence.id

    # 1st run
    res1 = test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )
    assert res1.status_code == 200
    assert res1.get_json()['messages_extracted'] == 4

    # 2nd run on identical evidence
    res2 = test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )
    assert res2.status_code == 200
    data2 = res2.get_json()
    assert data2['success'] is True
    assert data2['messages_extracted'] == 4
    assert data2['data']['new_messages_extracted'] == 0
    assert 'already present' in data2['message'] or '0 duplicates' in data2['message']

    # Confirm exactly 4 records exist in database
    with test_client.application.app_context():
        count = ExtractedMessage.query.filter_by(evidence_id=ev_id).count()
        assert count == 4, f"Duplicate records were created! Expected 4, got {count}"


def test_artifact_extraction_test_c_unsupported_and_malformed(test_client, auth_headers, tmp_path):
    """
    TEST C – Unsupported or malformed evidence:
    - Unsupported file format (e.g. raw executable or arbitrary text)
    - Malformed JSON
    - Confirm meaningful errors, no false successful extraction
    """
    # 1. Unsupported raw file
    raw_path = tmp_path / "random_binary.bin"
    raw_path.write_bytes(b"\x7F\x45\x4C\x46\x02\x01\x01\x00arbitrary binary data")

    # 2. Malformed JSON
    broken_json_path = tmp_path / "broken.json"
    broken_json_path.write_text("{ broken: true, invalid JSON }", encoding="utf-8")

    # 3. Empty JSON
    empty_json_path = tmp_path / "empty.json"
    empty_json_path.write_text("{}", encoding="utf-8")

    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name="Test C - Error Handling",
            case_number=f"CASE-EXT-C-{uuid.uuid4().hex[:6].upper()}",
            status="active"
        )
        db.session.add(inv)
        db.session.flush()

        ev_unsupported = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="random_binary.bin",
            file_path=str(raw_path),
            file_type="bin",
            sha256_hash="binsha",
            status="pending"
        )
        ev_malformed = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="broken.json",
            file_path=str(broken_json_path),
            file_type="json",
            sha256_hash="brokensha",
            status="pending"
        )
        ev_empty = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="empty.json",
            file_path=str(empty_json_path),
            file_type="json",
            sha256_hash="emptysha",
            status="pending"
        )
        db.session.add_all([ev_unsupported, ev_malformed, ev_empty])
        db.session.commit()
        unsupported_id = ev_unsupported.id
        malformed_id = ev_malformed.id
        empty_id = ev_empty.id

    # Test Unsupported format
    res_unsup = test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': unsupported_id}),
        content_type='application/json'
    )
    assert res_unsup.status_code == 400
    assert res_unsup.get_json()['success'] is False
    assert res_unsup.get_json()['code'] == 'UNSUPPORTED_FORMAT'

    # Test Malformed JSON
    res_mal = test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': malformed_id}),
        content_type='application/json'
    )
    assert res_mal.status_code == 400
    assert res_mal.get_json()['success'] is False
    assert res_mal.get_json()['code'] == 'EXTRACTION_FAILED'

    # Test Empty JSON
    res_empty = test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': empty_id}),
        content_type='application/json'
    )
    assert res_empty.status_code == 200
    assert res_empty.get_json()['messages_extracted'] == 0


def test_artifact_extraction_test_d_persistence(test_client, auth_headers):
    """
    TEST D – Persistence:
    - Query results across separate API requests and filters
    - Confirm persistence in SQLite
    """
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )

    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name="Test D - Persistence Investigation",
            case_number=f"CASE-EXT-D-{uuid.uuid4().hex[:6].upper()}",
            status="active"
        )
        db.session.add(inv)
        db.session.flush()

        evidence = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="sample_messages.json",
            file_path=sample_json_path,
            file_type="json",
            sha256_hash="testdsha",
            status="pending"
        )
        db.session.add(evidence)
        db.session.commit()
        inv_id = inv.id
        ev_id = evidence.id

    # Run extraction
    res = test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )
    assert res.status_code == 200

    # Query 1: Filter by evidence_id
    res_ev = test_client.get(f'/api/extraction/results?evidence_id={ev_id}', headers=auth_headers)
    assert res_ev.status_code == 200
    assert len(res_ev.get_json()['messages']) == 4

    # Query 2: Filter by investigation_id
    res_inv = test_client.get(f'/api/extraction/results?investigation_id={inv_id}', headers=auth_headers)
    assert res_inv.status_code == 200
    assert len(res_inv.get_json()['messages']) == 4
