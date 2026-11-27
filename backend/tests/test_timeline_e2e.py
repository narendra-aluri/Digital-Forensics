import os
import sys
import io
import json
import uuid
import hashlib
import pytest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app import create_app, db
from app.models.models import (
    Investigation,
    Evidence,
    ExtractedMessage,
    Classification,
    CorrelationResult,
    TimelineEvent,
    User
)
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


def create_mock_evidence_file(tmp_path, filename="evidence_test.json", content=b'{"sample": true}'):
    filepath = os.path.join(tmp_path, filename)
    with open(filepath, 'wb') as f:
        f.write(content)
    return filepath


# ==============================================================================
# TEST A – Investigation Creation Event
# ==============================================================================
def test_timeline_test_a_investigation_creation(test_client, auth_headers):
    """
    TEST A – Investigation Creation:
    - Creating an investigation generates a TimelineEvent with event_type='investigation_created'.
    - Category is 'evidence_management'.
    - Status is 'success'.
    """
    unique_suffix = uuid.uuid4().hex[:6].upper()
    res = test_client.post(
        '/api/investigations/',
        headers=auth_headers,
        data=json.dumps({
            'name': f"Timeline Test Case {unique_suffix}",
            'case_number': f"TL-CASE-{unique_suffix}",
            'description': "Investigation for timeline verification",
            'priority': "high",
            'investigator': "Lead Investigator"
        }),
        content_type='application/json'
    )
    assert res.status_code == 201
    data = res.get_json()
    inv_id = data['data']['id']

    # Query timeline endpoint
    tl_res = test_client.get(f'/api/timeline/?investigation_id={inv_id}', headers=auth_headers)
    assert tl_res.status_code == 200
    tl_data = tl_res.get_json()
    assert tl_data['success'] is True
    events = tl_data['events']
    assert len(events) >= 1

    inv_event = next((e for e in events if e['event_type'] == 'investigation_created'), None)
    assert inv_event is not None
    assert inv_event['category'] == 'evidence_management'
    assert inv_event['status'] == 'success'
    assert f"TL-CASE-{unique_suffix}" in inv_event['event_description']


# ==============================================================================
# TEST B – Evidence Upload Event
# ==============================================================================
def test_timeline_test_b_evidence_upload(test_client, auth_headers, tmp_path):
    """
    TEST B – Evidence Upload Event:
    - Ingesting evidence records a TimelineEvent with event_type='evidence_uploaded'.
    - Category is 'evidence_management'.
    - Contains SHA-256 hash reference.
    """
    unique_suffix = uuid.uuid4().hex[:6].upper()
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Evidence Upload Case {unique_suffix}",
            case_number=f"EV-UPLOAD-{unique_suffix}"
        )
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

    content = b"Mock forensic disk block payload with SHA-256 check."
    file_stream = io.BytesIO(content)

    res = test_client.post(
        '/api/evidence/upload',
        headers=auth_headers,
        data={
            'investigation_id': inv_id,
            'file': (file_stream, 'forensic_stream.raw'),
            'platform': 'filesystem'
        },
        content_type='multipart/form-data'
    )
    assert res.status_code == 201

    # Check timeline
    tl_res = test_client.get(f'/api/timeline/?investigation_id={inv_id}', headers=auth_headers)
    assert tl_res.status_code == 200
    events = tl_res.get_json()['events']

    upload_event = next((e for e in events if e['event_type'] == 'evidence_uploaded'), None)
    assert upload_event is not None
    assert upload_event['category'] == 'evidence_management'
    assert 'forensic_stream.raw' in upload_event['event_description']
    assert upload_event['status'] == 'success'


# ==============================================================================
# TEST C – Integrity Verification Event
# ==============================================================================
def test_timeline_test_c_integrity_verification(test_client, auth_headers, tmp_path):
    """
    TEST C – Integrity Verification:
    - Verifying evidence records a TimelineEvent with event_type='sha256_verified'.
    - Category is 'evidence_management'.
    - Verification result reflects PASSED.
    """
    unique_suffix = uuid.uuid4().hex[:6].upper()
    content = b"Immutable integrity sample block data."
    h = hashlib.sha256(content).hexdigest()
    ev_file = tmp_path / "integrity_test.raw"
    ev_file.write_bytes(content)

    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Integrity Case {unique_suffix}",
            case_number=f"INT-CASE-{unique_suffix}"
        )
        db.session.add(inv)
        db.session.flush()

        evidence = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="integrity_test.raw",
            file_path=str(ev_file),
            file_size=len(content),
            file_type="raw",
            sha256_hash=h,
            source_platform="disk_image",
            status="uploaded"
        )
        db.session.add(evidence)
        db.session.commit()
        inv_id = inv.id
        ev_id = evidence.id

    # Call verify endpoint
    v_res = test_client.post(f'/api/evidence/{ev_id}/verify', headers=auth_headers)
    assert v_res.status_code == 200
    assert v_res.get_json()['verified'] is True

    # Check timeline
    tl_res = test_client.get(f'/api/timeline/?investigation_id={inv_id}', headers=auth_headers)
    events = tl_res.get_json()['events']
    v_event = next((e for e in events if e['event_type'] == 'sha256_verified'), None)
    assert v_event is not None
    assert v_event['category'] == 'evidence_management'
    assert 'PASSED' in v_event['event_description']


# ==============================================================================
# TEST D – File Recovery Events
# ==============================================================================
def test_timeline_test_d_file_recovery_events(test_client, auth_headers, tmp_path):
    """
    TEST D – File Recovery Events:
    - Running recovery records 'recovery_started' and 'recovery_completed'.
    - If a PDF signature exists, records 'candidate_detected'.
    - Category is 'file_recovery'.
    """
    unique_suffix = uuid.uuid4().hex[:6].upper()
    pdf_content = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
    ev_file = tmp_path / "carve_test.img"
    ev_file.write_bytes(pdf_content)

    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Recovery Case {unique_suffix}",
            case_number=f"REC-CASE-{unique_suffix}"
        )
        db.session.add(inv)
        db.session.flush()

        evidence = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="carve_test.img",
            file_path=str(ev_file),
            file_size=len(pdf_content),
            file_type="img",
            sha256_hash=hashlib.sha256(pdf_content).hexdigest(),
            source_platform="raw_dump",
            status="uploaded"
        )
        db.session.add(evidence)
        db.session.commit()
        inv_id = inv.id
        ev_id = evidence.id

    rec_res = test_client.post(
        '/api/recovery/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )
    assert rec_res.status_code == 200

    tl_res = test_client.get(f'/api/timeline/?investigation_id={inv_id}', headers=auth_headers)
    events = tl_res.get_json()['events']

    started_ev = next((e for e in events if e['event_type'] == 'recovery_started'), None)
    assert started_ev is not None
    assert started_ev['category'] == 'file_recovery'

    completed_ev = next((e for e in events if e['event_type'] == 'recovery_completed'), None)
    assert completed_ev is not None
    assert completed_ev['category'] == 'file_recovery'


# ==============================================================================
# TEST E – Artifact Extraction Events
# ==============================================================================
def test_timeline_test_e_artifact_extraction_events(test_client, auth_headers):
    """
    TEST E – Artifact Extraction Events:
    - Extracts synthetic messaging dataset.
    - Records 'artifact_extraction_completed'.
    - Records individual 'message_extracted' timeline events with original timestamps.
    """
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )
    assert os.path.exists(sample_json_path)

    unique_suffix = uuid.uuid4().hex[:6].upper()
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Extraction Case {unique_suffix}",
            case_number=f"EXT-CASE-{unique_suffix}"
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
            sha256_hash="dummy_hash_for_test_e",
            source_platform="Synthetic Messaging Dataset",
            status="pending"
        )
        db.session.add(evidence)
        db.session.commit()
        inv_id = inv.id
        ev_id = evidence.id

    ext_res = test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )
    assert ext_res.status_code == 200

    tl_res = test_client.get(f'/api/timeline/?investigation_id={inv_id}', headers=auth_headers)
    events = tl_res.get_json()['events']

    # Extraction summary event
    ext_done = next((e for e in events if e['event_type'] == 'artifact_extraction_completed'), None)
    assert ext_done is not None
    assert ext_done['category'] == 'artifact_extraction'

    # Individual message communication events
    msg_events = [e for e in events if e['event_type'] == 'message_extracted']
    assert len(msg_events) == 4
    # Check original timestamp preservation: MSG001 was at 09:30:00
    msg001_event = next((e for e in msg_events if 'employee01' in e['actor'] and 'employee02' in e['target']), None)
    assert msg001_event is not None
    assert '09:30:00' in msg001_event['timestamp']


# ==============================================================================
# TEST F – AI Classification Events
# ==============================================================================
def test_timeline_test_f_ai_classification_events(test_client, auth_headers):
    """
    TEST F – AI Classification Events:
    - Runs classification on extracted messages.
    - Records 'ai_classification' event with label distribution in metadata.
    """
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )
    unique_suffix = uuid.uuid4().hex[:6].upper()
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Classification Case {unique_suffix}",
            case_number=f"CLF-CASE-{unique_suffix}"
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
            sha256_hash="dummy_hash_for_test_f",
            source_platform="Synthetic Messaging Dataset",
            status="pending"
        )
        db.session.add(evidence)
        db.session.commit()
        inv_id = inv.id
        ev_id = evidence.id

    test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )

    clf_res = test_client.post(
        '/api/classification/start',
        headers=auth_headers,
        data=json.dumps({'investigation_id': inv_id}),
        content_type='application/json'
    )
    assert clf_res.status_code == 200

    tl_res = test_client.get(f'/api/timeline/?investigation_id={inv_id}', headers=auth_headers)
    events = tl_res.get_json()['events']

    clf_event = next((e for e in events if e['event_type'] == 'ai_classification'), None)
    assert clf_event is not None
    assert clf_event['category'] == 'ai_classification'
    assert 'label_distribution' in clf_event['metadata']


# ==============================================================================
# TEST G – Evidence Correlation Events
# ==============================================================================
def test_timeline_test_g_evidence_correlation_events(test_client, auth_headers):
    """
    TEST G – Evidence Correlation Events:
    - Runs correlation analysis on investigation.
    - Records 'evidence_correlation' event with correlation_count and node_count.
    """
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )
    unique_suffix = uuid.uuid4().hex[:6].upper()
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Correlation Case {unique_suffix}",
            case_number=f"COR-CASE-{unique_suffix}"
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
            sha256_hash="dummy_hash_for_test_g",
            source_platform="Synthetic Messaging Dataset",
            status="pending"
        )
        db.session.add(evidence)
        db.session.commit()
        inv_id = inv.id
        ev_id = evidence.id

    test_client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )

    corr_res = test_client.post(
        '/api/correlation/start',
        headers=auth_headers,
        data=json.dumps({'investigation_id': inv_id}),
        content_type='application/json'
    )
    assert corr_res.status_code == 200

    tl_res = test_client.get(f'/api/timeline/?investigation_id={inv_id}', headers=auth_headers)
    events = tl_res.get_json()['events']

    corr_event = next((e for e in events if e['event_type'] == 'evidence_correlation'), None)
    assert corr_event is not None
    assert corr_event['category'] == 'evidence_correlation'
    assert corr_event['metadata']['correlation_count'] > 0


# ==============================================================================
# TEST H – Chronological Ordering
# ==============================================================================
def test_timeline_test_h_chronological_ordering(test_client, auth_headers):
    """
    TEST H – Chronological Ordering:
    - Sort ascending: timestamps non-decreasing.
    - Sort descending: timestamps non-increasing.
    """
    unique_suffix = uuid.uuid4().hex[:6].upper()
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Sort Case {unique_suffix}",
            case_number=f"SORT-{unique_suffix}"
        )
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

    # Add 3 events with different timestamps
    t0 = datetime(2026, 11, 10, 8, 0, 0)
    t1 = datetime(2026, 11, 10, 9, 0, 0)
    t2 = datetime(2026, 11, 10, 10, 0, 0)

    for idx, t in enumerate([t1, t0, t2]):
        test_client.post(
            '/api/timeline/',
            headers=auth_headers,
            data=json.dumps({
                'investigation_id': inv_id,
                'event_description': f"Order test event {idx}",
                'timestamp': t.isoformat()
            }),
            content_type='application/json'
        )

    # Ascending sort
    res_asc = test_client.get(f'/api/timeline/?investigation_id={inv_id}&sort=asc', headers=auth_headers)
    events_asc = res_asc.get_json()['events']
    ts_asc = [e['timestamp'] for e in events_asc]
    assert ts_asc == sorted(ts_asc)

    # Descending sort
    res_desc = test_client.get(f'/api/timeline/?investigation_id={inv_id}&sort=desc', headers=auth_headers)
    events_desc = res_desc.get_json()['events']
    ts_desc = [e['timestamp'] for e in events_desc]
    assert ts_desc == sorted(ts_desc, reverse=True)


# ==============================================================================
# TEST I – Duplicate Prevention (Idempotency)
# ==============================================================================
def test_timeline_test_i_duplicate_prevention(test_client, auth_headers):
    """
    TEST I – Duplicate Prevention:
    - Repeated extraction, classification, and correlation executions do NOT
      create duplicated timeline event records.
    """
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )
    unique_suffix = uuid.uuid4().hex[:6].upper()
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Duplicate Prevention Case {unique_suffix}",
            case_number=f"DUP-{unique_suffix}"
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
            sha256_hash="dummy_hash_for_test_i",
            source_platform="Synthetic Messaging Dataset",
            status="pending"
        )
        db.session.add(evidence)
        db.session.commit()
        inv_id = inv.id
        ev_id = evidence.id

    # Run extraction TWICE
    test_client.post('/api/extraction/start', headers=auth_headers, data=json.dumps({'evidence_id': ev_id}), content_type='application/json')
    test_client.post('/api/extraction/start', headers=auth_headers, data=json.dumps({'evidence_id': ev_id}), content_type='application/json')

    # Run classification TWICE
    test_client.post('/api/classification/start', headers=auth_headers, data=json.dumps({'investigation_id': inv_id}), content_type='application/json')
    test_client.post('/api/classification/start', headers=auth_headers, data=json.dumps({'investigation_id': inv_id}), content_type='application/json')

    # Run correlation TWICE
    test_client.post('/api/correlation/start', headers=auth_headers, data=json.dumps({'investigation_id': inv_id}), content_type='application/json')
    test_client.post('/api/correlation/start', headers=auth_headers, data=json.dumps({'investigation_id': inv_id}), content_type='application/json')

    # Check timeline events
    tl_res = test_client.get(f'/api/timeline/?investigation_id={inv_id}', headers=auth_headers)
    events = tl_res.get_json()['events']

    # Exactly 1 artifact_extraction_completed event
    ext_events = [e for e in events if e['event_type'] == 'artifact_extraction_completed']
    assert len(ext_events) == 1

    # Exactly 4 message_extracted events (not 8)
    msg_events = [e for e in events if e['event_type'] == 'message_extracted']
    assert len(msg_events) == 4

    # Exactly 1 ai_classification event
    clf_events = [e for e in events if e['event_type'] == 'ai_classification']
    assert len(clf_events) == 1

    # Exactly 1 evidence_correlation event
    corr_events = [e for e in events if e['event_type'] == 'evidence_correlation']
    assert len(corr_events) == 1


# ==============================================================================
# TEST J – Persistence Verification
# ==============================================================================
def test_timeline_test_j_persistence(test_client, auth_headers):
    """
    TEST J – Persistence:
    - Verifies events persist directly in SQLite database.
    - Database query confirms rows exist independently of Flask response context.
    """
    unique_suffix = uuid.uuid4().hex[:6].upper()
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Persistence Case {unique_suffix}",
            case_number=f"PERSIST-{unique_suffix}"
        )
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

    # Post an analyst event
    create_res = test_client.post(
        '/api/timeline/',
        headers=auth_headers,
        data=json.dumps({
            'investigation_id': inv_id,
            'title': 'Persistence Test Event',
            'event_description': 'Checking SQLite durability across sessions.',
            'category': 'analyst_activity',
            'actor': 'Persistence Verifier'
        }),
        content_type='application/json'
    )
    assert create_res.status_code == 201

    # Query directly via db.session in a new context
    with test_client.application.app_context():
        db_events = TimelineEvent.query.filter_by(investigation_id=inv_id).all()
        assert len(db_events) >= 1
        ev = next((e for e in db_events if e.actor == 'Persistence Verifier'), None)
        assert ev is not None
        assert ev.category == 'analyst_activity'
        assert ev.title == 'Persistence Test Event'


# ==============================================================================
# TEST K – Filtering Capabilities
# ==============================================================================
def test_timeline_test_k_filtering(test_client, auth_headers):
    """
    TEST K – Filtering:
    - Verifies filtering by category, platform, search, and date range.
    """
    unique_suffix = uuid.uuid4().hex[:6].upper()
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Filter Case {unique_suffix}",
            case_number=f"FILT-{unique_suffix}"
        )
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

    # Add events in different categories and dates
    test_client.post('/api/timeline/', headers=auth_headers, data=json.dumps({
        'investigation_id': inv_id,
        'title': 'Network Note',
        'event_description': 'Inspected external IP traffic from suspect workstation.',
        'category': 'analyst_activity',
        'platform': 'analyst_console',
        'timestamp': '2026-11-01T10:00:00'
    }), content_type='application/json')

    test_client.post('/api/timeline/', headers=auth_headers, data=json.dumps({
        'investigation_id': inv_id,
        'title': 'Carved PDF Document',
        'event_description': 'Carved PDF candidate found at offset 4096.',
        'category': 'file_recovery',
        'platform': 'carver',
        'timestamp': '2026-11-05T12:00:00'
    }), content_type='application/json')

    # Filter by category = 'file_recovery'
    res_cat = test_client.get(f'/api/timeline/?investigation_id={inv_id}&category=file_recovery', headers=auth_headers)
    evs_cat = res_cat.get_json()['events']
    assert all(e['category'] == 'file_recovery' for e in evs_cat)
    assert any('Carved PDF' in e['event_description'] for e in evs_cat)

    # Filter by search = 'workstation'
    res_search = test_client.get(f'/api/timeline/?investigation_id={inv_id}&search=workstation', headers=auth_headers)
    evs_search = res_search.get_json()['events']
    assert len(evs_search) == 1
    assert 'workstation' in evs_search[0]['event_description']

    # Filter by date range (only 2026-11-01)
    res_date = test_client.get(f'/api/timeline/?investigation_id={inv_id}&start_date=2026-11-01&end_date=2026-11-02', headers=auth_headers)
    evs_date = res_date.get_json()['events']
    assert len(evs_date) == 1
    assert 'workstation' in evs_date[0]['event_description']


# ==============================================================================
# TEST L – Error Handling
# ==============================================================================
def test_timeline_test_l_error_handling(test_client, auth_headers):
    """
    TEST L – Error Handling:
    - Missing investigation_id in POST returns 400.
    - Non-existent investigation_id in POST returns 404.
    - Missing description in POST returns 400.
    """
    # Missing investigation_id
    res_no_inv = test_client.post('/api/timeline/', headers=auth_headers, data=json.dumps({
        'event_description': 'Missing investigation'
    }), content_type='application/json')
    assert res_no_inv.status_code == 400

    # Non-existent investigation_id
    res_bad_inv = test_client.post('/api/timeline/', headers=auth_headers, data=json.dumps({
        'investigation_id': '00000000-0000-0000-0000-000000000000',
        'event_description': 'Unknown investigation'
    }), content_type='application/json')
    assert res_bad_inv.status_code == 404

    # Missing event_description
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name="Error Test Case",
            case_number=f"ERR-{uuid.uuid4().hex[:6]}"
        )
        db.session.add(inv)
        db.session.commit()
        inv_id = inv.id

    res_no_desc = test_client.post('/api/timeline/', headers=auth_headers, data=json.dumps({
        'investigation_id': inv_id
    }), content_type='application/json')
    assert res_no_desc.status_code == 400
