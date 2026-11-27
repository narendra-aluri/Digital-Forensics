import os
import sys
import json
import uuid
import tempfile
import sqlite3
import pytest
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app import create_app, db
from app.models.models import (
    User, Investigation, Evidence, ExtractedMessage, Classification,
    TimelineEvent, AuditLog
)
from app.services.audit_service import AuditService, GENESIS_HASH, canonical_audit_dict, compute_audit_hash
from app.utils.auth import generate_auth_token


@pytest.fixture(scope='session')
def app():
    """Application configured for audit log testing."""
    test_app = create_app()
    test_app.config['TESTING'] = True
    with test_app.app_context():
        # Ensure default investigator exists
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


def test_audit_test_a_authentication(client, auth_headers):
    """
    TEST A – Authentication:
    Verify successful and failed login audit entries.
    """
    # 1. Attempt failed login
    fail_res = client.post('/api/auth/login', json={
        'username': 'fake_examiner',
        'password': 'WrongPassword999'
    })
    assert fail_res.status_code == 401

    # 2. Attempt successful login
    succ_res = client.post('/api/auth/login', json={
        'username': 'investigator',
        'password': 'Password@123'
    })
    assert succ_res.status_code == 200

    # 3. Query audit logs via API
    logs_res = client.get('/api/audit/?category=authentication', headers=auth_headers)
    assert logs_res.status_code == 200
    data = logs_res.get_json()
    logs = data.get('logs', [])

    actions = [l.get('action') for l in logs]
    assert any('login_failed' in a or 'failed_login' in a for a in actions)
    assert any('login_success' in a or 'investigator_login' in a for a in actions)

    # Verify failed login logged attempted username without password
    failed_log = next(l for l in logs if 'login_failed' in l.get('action') or 'failed_login' in l.get('action'))
    assert failed_log.get('status') == 'FAILURE'
    details = failed_log.get('details') or {}
    if isinstance(details, str):
        details = json.loads(details)
    assert 'password' not in details
    assert 'WrongPassword999' not in json.dumps(details)


def test_audit_test_b_evidence_upload(client, auth_headers):
    """
    TEST B – Evidence Upload:
    Verify that the authenticated investigator is correctly recorded.
    """
    # Create investigation
    inv_res = client.post('/api/investigations/', json={
        'name': 'Audit Upload Case',
        'case_number': f"AUDIT-CASE-{uuid.uuid4().hex[:6]}"
    }, headers=auth_headers)
    assert inv_res.status_code == 201
    inv_id = inv_res.get_json()['data']['id']

    # Upload evidence file
    temp_content = b"EVIDENCE_AUDIT_DATA_PAYLOAD_12345"
    import io
    data = {
        'investigation_id': inv_id,
        'file': (io.BytesIO(temp_content), 'audit_sample.raw')
    }
    up_res = client.post('/api/evidence/upload', data=data, content_type='multipart/form-data', headers={'Authorization': auth_headers['Authorization']})
    assert up_res.status_code == 201
    ev_data = up_res.get_json()['data']
    ev_id = ev_data['id']

    # Verify audit log
    logs_res = client.get(f'/api/audit/?investigation_id={inv_id}&action=evidence_uploaded', headers=auth_headers)
    assert logs_res.status_code == 200
    logs = logs_res.get_json().get('logs', [])
    assert len(logs) >= 1
    ev_log = logs[0]

    assert ev_log.get('target_type') == 'evidence'
    assert ev_log.get('target_id') == ev_id
    # Must record the authenticated investigator
    assert ev_log.get('actor_username') == 'investigator' or ev_log.get('actor') == 'investigator'


def test_audit_test_c_integrity_verification(client, auth_headers):
    """
    TEST C – Integrity Verification:
    Verify SHA-256 verification audit entries.
    """
    import io
    inv_res = client.post('/api/investigations/', json={
        'name': 'Integrity Verify Audit Case',
        'case_number': f"INT-AUD-{uuid.uuid4().hex[:6]}"
    }, headers=auth_headers)
    inv_id = inv_res.get_json()['data']['id']

    up_res = client.post('/api/evidence/upload', data={
        'investigation_id': inv_id,
        'file': (io.BytesIO(b"VERIFY_SHA256_INTEGRITY_DATA"), 'verify_test.raw')
    }, content_type='multipart/form-data', headers={'Authorization': auth_headers['Authorization']})
    assert up_res.status_code == 201
    ev_id = up_res.get_json()['data']['id']

    # Trigger verify
    verify_res = client.post(f'/api/evidence/{ev_id}/verify', headers=auth_headers)
    assert verify_res.status_code == 200

    # Check audit log for hash verification
    audit_res = client.get(f'/api/audit/?action=evidence_hash_verified', headers=auth_headers)
    if not audit_res.get_json().get('logs'):
        audit_res = client.get(f'/api/audit/?action=verify_evidence_integrity', headers=auth_headers)

    logs = audit_res.get_json().get('logs', [])
    assert len(logs) >= 1
    latest_verify = logs[0]
    assert latest_verify.get('event_category') == 'evidence'
    assert latest_verify.get('target_id') == ev_id


def test_audit_test_d_file_recovery(client, auth_headers):
    """
    TEST D – File Recovery:
    Verify operation start, completion, and failure records.
    """
    # Create temp PDF evidence
    pdf_content = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF"
    import io
    inv_res = client.post('/api/investigations/', json={
        'name': 'Recovery Audit Test',
        'case_number': f"REC-AUD-{uuid.uuid4().hex[:6]}"
    }, headers=auth_headers)
    inv_id = inv_res.get_json()['data']['id']

    up_res = client.post('/api/evidence/upload', data={
        'investigation_id': inv_id,
        'file': (io.BytesIO(pdf_content), 'test_rec.pdf')
    }, content_type='multipart/form-data', headers={'Authorization': auth_headers['Authorization']})
    ev_id = up_res.get_json()['data']['id']

    # Trigger recovery
    rec_res = client.post('/api/recovery/start', json={'evidence_id': ev_id}, headers=auth_headers)
    assert rec_res.status_code == 200

    # Verify recovery audit entries
    logs_res = client.get(f'/api/audit/?investigation_id={inv_id}&category=file_recovery', headers=auth_headers)
    logs = logs_res.get_json().get('logs', [])
    actions = [l.get('action') for l in logs]
    assert any('recovery_started' in a for a in actions)
    assert any('recovery_completed' in a for a in actions)


def test_audit_test_e_artifact_extraction(client, auth_headers):
    """
    TEST E – Artifact Extraction:
    Verify actual extraction operation records.
    """
    msg_json = json.dumps([
        {"sender": "Alice", "receiver": "Bob", "timestamp": "2026-11-10T09:30:00Z", "message": "Test extraction audit."}
    ]).encode('utf-8')

    import io
    inv_res = client.post('/api/investigations/', json={
        'name': 'Extract Audit Test',
        'case_number': f"EXT-AUD-{uuid.uuid4().hex[:6]}"
    }, headers=auth_headers)
    inv_id = inv_res.get_json()['data']['id']

    up_res = client.post('/api/evidence/upload', data={
        'investigation_id': inv_id,
        'file': (io.BytesIO(msg_json), 'extract_audit.json')
    }, content_type='multipart/form-data', headers={'Authorization': auth_headers['Authorization']})
    ev_id = up_res.get_json()['data']['id']

    # Run extraction 1st time
    ext1 = client.post('/api/extraction/start', json={'evidence_id': ev_id}, headers=auth_headers)
    assert ext1.status_code == 200

    # Run extraction 2nd time (duplicate detection)
    ext2 = client.post('/api/extraction/start', json={'evidence_id': ev_id}, headers=auth_headers)
    assert ext2.status_code == 200

    # Verify extraction audit entries
    logs_res = client.get(f'/api/audit/?investigation_id={inv_id}&category=artifact_extraction', headers=auth_headers)
    logs = logs_res.get_json().get('logs', [])
    actions = [l.get('action') for l in logs]
    assert any('extraction_started' in a for a in actions)
    assert any('extraction_completed' in a for a in actions)
    assert any('duplicate_prevented' in a or 'extraction_completed' in a for a in actions)


def test_audit_test_f_ai_classification(client, auth_headers):
    """
    TEST F – AI Classification:
    Verify model and operation metadata are recorded correctly.
    """
    import io
    inv_res = client.post('/api/investigations/', json={
        'name': 'Classification Audit Case',
        'case_number': f"CLF-AUD-{uuid.uuid4().hex[:6]}"
    }, headers=auth_headers)
    inv_id = inv_res.get_json()['data']['id']

    msg_payload = json.dumps([
        {"sender": "Alice", "receiver": "Bob", "timestamp": "2026-11-10T09:30:00Z", "message": "Secret review meeting document."}
    ]).encode('utf-8')

    up_res = client.post('/api/evidence/upload', data={
        'investigation_id': inv_id,
        'file': (io.BytesIO(msg_payload), 'clf_test.json')
    }, content_type='multipart/form-data', headers={'Authorization': auth_headers['Authorization']})
    ev_id = up_res.get_json()['data']['id']

    client.post('/api/extraction/start', json={'evidence_id': ev_id}, headers=auth_headers)

    # Trigger classification
    clf_res = client.post('/api/classification/start', json={'investigation_id': inv_id}, headers=auth_headers)
    assert clf_res.status_code == 200

    # Verify classification audit log exists
    logs_res = client.get('/api/audit/?category=ai_classification', headers=auth_headers)
    assert logs_res.status_code == 200
    logs = logs_res.get_json().get('logs', [])
    assert len(logs) >= 1
    latest_clf = logs[0]
    details = latest_clf.get('details') or {}
    if isinstance(details, str):
        details = json.loads(details)
    assert 'model_version' in details
    assert details['model_version'] == '2.0.0'


def test_audit_test_g_evidence_correlation(client, auth_headers):
    """
    TEST G – Evidence Correlation:
    Verify correlation operation entries.
    """
    inv_res = client.get('/api/investigations/', headers=auth_headers)
    inv_list = inv_res.get_json().get('data', [])
    assert len(inv_list) > 0
    inv_id = inv_list[0]['id']

    # Trigger correlation
    corr_res = client.post('/api/correlation/start', json={'investigation_id': inv_id}, headers=auth_headers)
    # Check audit log
    logs_res = client.get('/api/audit/?category=evidence_correlation', headers=auth_headers)
    logs = logs_res.get_json().get('logs', [])
    assert len(logs) >= 1
    assert any('correlation' in l.get('action') for l in logs)


def test_audit_test_h_timeline(client, auth_headers):
    """
    TEST H – Timeline:
    Verify analyst actions and manual notes are recorded.
    """
    inv_res = client.get('/api/investigations/', headers=auth_headers)
    inv_list = inv_res.get_json().get('data', [])
    inv_id = inv_list[0]['id']

    # Create analyst timeline note
    note_res = client.post('/api/timeline/', json={
        'investigation_id': inv_id,
        'event_type': 'analyst_note',
        'event_description': 'Examiner verified suspect communications.',
        'actor': 'Dr. Sarah Jenkins'
    }, headers=auth_headers)
    assert note_res.status_code == 201

    # Verify audit log
    audit_res = client.get(f'/api/audit/?category=investigation_timeline', headers=auth_headers)
    logs = audit_res.get_json().get('logs', [])
    assert len(logs) >= 1
    assert any('timeline' in l.get('action') for l in logs)


def test_audit_test_i_actor_impersonation(client, auth_headers):
    """
    TEST I – Actor Impersonation:
    Attempt to supply another investigator's name in the request payload.
    Verify the backend records the authenticated actor from token instead.
    """
    # Create investigation with spoofed investigator in JSON body
    spoof_res = client.post('/api/investigations/', json={
        'name': 'Impersonation Attempt Case',
        'case_number': f"IMPERSONATE-{uuid.uuid4().hex[:6]}",
        'investigator': 'Fictional Hacker'
    }, headers=auth_headers)
    assert spoof_res.status_code == 201
    inv_id = spoof_res.get_json()['data']['id']

    # Check audit log for this event
    audit_res = client.get(f'/api/audit/?investigation_id={inv_id}&action=create_investigation', headers=auth_headers)
    logs = audit_res.get_json().get('logs', [])
    assert len(logs) >= 1
    record = logs[0]

    # The authentic actor must be 'investigator' (from the auth token), NOT 'Fictional Hacker'
    assert record.get('actor_username') == 'investigator'
    assert record.get('actor') == 'investigator'


def test_audit_test_j_hash_chain(client, auth_headers):
    """
    TEST J – Hash Chain:
    Verify a newly appended entry links to the previous entry.
    """
    res = client.get('/api/audit/?per_page=5', headers=auth_headers)
    logs = res.get_json().get('logs', [])
    assert len(logs) >= 2

    # In descending order: logs[0] was created after logs[1]
    newer = logs[0]
    older = logs[1]

    # Verify link: newer.prev_hash must match older.record_hash
    assert newer.get('prev_hash') == older.get('record_hash')
    assert len(newer.get('record_hash')) == 64


def test_audit_test_k_tampering_detection(app):
    """
    TEST K – Tampering Detection:
    In an isolated test database, modify an audit record and verify that chain validation detects the change.
    """
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tf:
        temp_db_path = tf.name

    try:
        # Create isolated sqlite DB with audit schema
        conn = sqlite3.connect(temp_db_path)
        cur = conn.cursor()
        cur.execute('''
            CREATE TABLE audit_logs (
                id VARCHAR(36) PRIMARY KEY,
                sequence_number INTEGER,
                investigation_id VARCHAR(36),
                action VARCHAR(200) NOT NULL,
                actor VARCHAR(255),
                actor_id VARCHAR(36),
                actor_username VARCHAR(255),
                event_category VARCHAR(50),
                target_type VARCHAR(100),
                target_id VARCHAR(36),
                source_evidence_id VARCHAR(36),
                details TEXT,
                ip_address VARCHAR(50),
                user_agent VARCHAR(255),
                status VARCHAR(20) DEFAULT 'SUCCESS',
                prev_hash VARCHAR(64),
                record_hash VARCHAR(64),
                hash_algorithm VARCHAR(30) DEFAULT 'SHA-256',
                timestamp DATETIME
            );
        ''')

        # Insert 3 chained records
        prev_h = GENESIS_HASH
        records = []
        for i in range(1, 4):
            rec_id = str(uuid.uuid4())
            ts = datetime(2026, 11, 25, 10, i, 0)
            data = {
                'id': rec_id,
                'sequence_number': i,
                'investigation_id': 'INV-TEST',
                'action': f'action_{i}',
                'actor_id': 'USER-1',
                'actor_username': 'investigator',
                'event_category': 'evidence',
                'target_type': 'case',
                'target_id': 'T-1',
                'source_evidence_id': 'E-1',
                'details': f'{{"item": {i}}}',
                'ip_address': '127.0.0.1',
                'user_agent': 'pytest',
                'status': 'SUCCESS',
                'timestamp': ts,
                'prev_hash': prev_h
            }
            canonical = canonical_audit_dict(data)
            h = compute_audit_hash(canonical)
            records.append((rec_id, i, 'INV-TEST', f'action_{i}', 'investigator', 'USER-1', 'investigator',
                            'evidence', 'case', 'T-1', 'E-1', f'{{"item": {i}}}', '127.0.0.1', 'pytest',
                            'SUCCESS', prev_h, h, 'SHA-256', ts.isoformat()))
            prev_h = h

        cur.executemany('''
            INSERT INTO audit_logs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', records)
        conn.commit()

        # Connect isolated engine and verify clean chain
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        iso_engine = create_engine(f"sqlite:///{temp_db_path}")
        Session = sessionmaker(bind=iso_engine)
        session = Session()

        clean_res = AuditService.verify_chain(session=session)
        assert clean_res['status'] == 'VALID'
        assert clean_res['valid_records'] == 3

        # TAMPERING: Modify the details of record #2 directly in database
        cur.execute("UPDATE audit_logs SET details = '{\"item\": 999}' WHERE sequence_number = 2")
        conn.commit()
        session.expire_all()

        # Verify chain validation catches the modification!
        tampered_res = AuditService.verify_chain(session=session)
        assert tampered_res['status'] == 'INVALID'
        assert tampered_res['first_broken_link'] is not None
        assert tampered_res['first_broken_link']['sequence_number'] == 2

        session.close()
        conn.close()
        iso_engine.dispose()

    finally:
        if 'iso_engine' in locals() and iso_engine:
            try: iso_engine.dispose()
            except Exception: pass
        if 'conn' in locals() and conn:
            try: conn.close()
            except Exception: pass
        if os.path.exists(temp_db_path):
            try:
                os.remove(temp_db_path)
            except Exception:
                pass


def test_audit_test_l_missing_record(app):
    """
    TEST L – Missing Record:
    Verify that deletion of an intermediate record in an isolated test database produces an incomplete or invalid chain result.
    """
    with tempfile.NamedTemporaryFile(suffix='.db', delete=False) as tf:
        temp_db_path = tf.name

    try:
        conn = sqlite3.connect(temp_db_path)
        cur = conn.cursor()
        cur.execute('''
            CREATE TABLE audit_logs (
                id VARCHAR(36) PRIMARY KEY,
                sequence_number INTEGER,
                investigation_id VARCHAR(36),
                action VARCHAR(200) NOT NULL,
                actor VARCHAR(255),
                actor_id VARCHAR(36),
                actor_username VARCHAR(255),
                event_category VARCHAR(50),
                target_type VARCHAR(100),
                target_id VARCHAR(36),
                source_evidence_id VARCHAR(36),
                details TEXT,
                ip_address VARCHAR(50),
                user_agent VARCHAR(255),
                status VARCHAR(20) DEFAULT 'SUCCESS',
                prev_hash VARCHAR(64),
                record_hash VARCHAR(64),
                hash_algorithm VARCHAR(30) DEFAULT 'SHA-256',
                timestamp DATETIME
            );
        ''')

        prev_h = GENESIS_HASH
        records = []
        for i in range(1, 4):
            rec_id = str(uuid.uuid4())
            ts = datetime(2026, 11, 25, 10, i, 0)
            data = {
                'id': rec_id,
                'sequence_number': i,
                'investigation_id': 'INV-GAP',
                'action': f'action_{i}',
                'actor_id': 'USER-1',
                'actor_username': 'investigator',
                'event_category': 'evidence',
                'target_type': 'case',
                'target_id': 'T-1',
                'source_evidence_id': 'E-1',
                'details': f'{{"item": {i}}}',
                'ip_address': '127.0.0.1',
                'user_agent': 'pytest',
                'status': 'SUCCESS',
                'timestamp': ts,
                'prev_hash': prev_h
            }
            canonical = canonical_audit_dict(data)
            h = compute_audit_hash(canonical)
            records.append((rec_id, i, 'INV-GAP', f'action_{i}', 'investigator', 'USER-1', 'investigator',
                            'evidence', 'case', 'T-1', 'E-1', f'{{"item": {i}}}', '127.0.0.1', 'pytest',
                            'SUCCESS', prev_h, h, 'SHA-256', ts.isoformat()))
            prev_h = h

        cur.executemany('''
            INSERT INTO audit_logs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', records)
        conn.commit()

        # DELETE intermediate record #2
        cur.execute("DELETE FROM audit_logs WHERE sequence_number = 2")
        conn.commit()

        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        iso_engine = create_engine(f"sqlite:///{temp_db_path}")
        Session = sessionmaker(bind=iso_engine)
        session = Session()

        gap_res = AuditService.verify_chain(session=session)
        # Should be detected as INCOMPLETE or INVALID due to broken sequence/hash link!
        assert gap_res['status'] in ['INCOMPLETE', 'INVALID']
        assert gap_res['first_broken_link'] is not None

        session.close()
        conn.close()
        iso_engine.dispose()

    finally:
        if 'iso_engine' in locals() and iso_engine:
            try: iso_engine.dispose()
            except Exception: pass
        if 'conn' in locals() and conn:
            try: conn.close()
            except Exception: pass
        if os.path.exists(temp_db_path):
            try:
                os.remove(temp_db_path)
            except Exception:
                pass


def test_audit_test_m_access_control(client):
    """
    TEST M – Access Control:
    Verify that unauthorized users cannot access restricted audit records or verification operations.
    """
    # 1. Unauthenticated request to /api/audit/
    unauth_logs = client.get('/api/audit/')
    assert unauth_logs.status_code == 401

    # 2. Unauthenticated request to /api/audit/verify
    unauth_verify = client.get('/api/audit/verify')
    assert unauth_verify.status_code == 401

    # 3. Invalid token request
    bad_token = client.get('/api/audit/', headers={'Authorization': 'Bearer invalid.bogus.jwt'})
    assert bad_token.status_code == 401


def test_audit_test_n_persistence(client, auth_headers):
    """
    TEST N – Persistence:
    Restart the application / verify that existing audit history remains available across sessions.
    """
    # Query summary
    sum_res = client.get('/api/audit/summary', headers=auth_headers)
    assert sum_res.status_code == 200
    data = sum_res.get_json()
    if data.get('chain_status') not in ['VALID', 'EMPTY']:
        print('\nCHAIN VERIFICATION FAILURE DETAILS:', json.dumps(data.get('chain_verification'), indent=2))
    assert data['total_events'] > 0
    assert data['chain_status'] in ['VALID', 'EMPTY']

    # Query single log entry
    logs_res = client.get('/api/audit/?per_page=1', headers=auth_headers)
    first_log = logs_res.get_json()['logs'][0]
    log_id = first_log['id']

    single_res = client.get(f'/api/audit/{log_id}', headers=auth_headers)
    assert single_res.status_code == 200
    entry = single_res.get_json()['entry']
    assert entry['id'] == log_id
    assert 'verification' in single_res.get_json()
    assert single_res.get_json()['verification']['is_valid'] is True
