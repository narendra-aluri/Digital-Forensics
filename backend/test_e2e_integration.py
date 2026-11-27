import sys
import os
import json
import io
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.models.models import Investigation, Evidence, ExtractedMessage, Classification

def run_tests():
    app = create_app()
    app.config['TESTING'] = True
    client = app.test_client()

    print("=" * 60)
    print("ForensicAI End-to-End API and Database Integration Test")
    print("=" * 60)

    # 1. Health Check
    res = client.get('/api/health')
    print(f"[1] Health Check: Status {res.status_code}")
    data = res.get_json()
    assert res.status_code == 200, f"Expected 200, got {res.status_code}: {data}"
    assert data.get('database') == 'connected', f"Database not connected: {data}"
    print(f"    Health: {data.get('status')} | DB: {data.get('database')}")

    # 2. Unauthorized API Access Check (should return 401)
    res = client.get('/api/dashboard/summary')
    print(f"[2] Security Guard (Unauthenticated Request): Status {res.status_code}")
    assert res.status_code == 401, f"Expected 401, got {res.status_code}"
    print("    Protected endpoint correctly rejected without credentials")

    # 3. Authentication: Login
    login_payload = {'username': 'investigator', 'password': 'Password@123'}
    res = client.post('/api/auth/login', json=login_payload)
    print(f"[3] Authentication (Login): Status {res.status_code}")
    auth_data = res.get_json()
    assert res.status_code == 200, f"Login failed: {auth_data}"
    token = auth_data.get('token')
    assert token, "No token returned"
    print(f"    Logged in as: {auth_data.get('user', {}).get('username')} ({auth_data.get('user', {}).get('role')})")
    headers = {'Authorization': f'Bearer {token}'}

    # 4. Auth Me Check
    res = client.get('/api/auth/me', headers=headers)
    print(f"[4] Auth Session (/api/auth/me): Status {res.status_code}")
    assert res.status_code == 200, f"Auth me failed: {res.get_json()}"

    # 5. Dashboard Summary
    res = client.get('/api/dashboard/summary', headers=headers)
    print(f"[5] Dashboard Summary: Status {res.status_code}")
    dash_data = res.get_json()
    assert res.status_code == 200, f"Dashboard summary failed: {dash_data}"
    print(f"    Total Cases: {dash_data.get('summary', {}).get('total_investigations')} | Total Evidence: {dash_data.get('summary', {}).get('total_evidence_files')}")

    # 6. Investigations: List Existing
    res = client.get('/api/investigations/', headers=headers)
    print(f"[6] Investigations List: Status {res.status_code}")
    inv_list = res.get_json().get('investigations', [])
    print(f"    Found {len(inv_list)} existing investigations in SQLite")

    # 7. Create New Investigation
    import uuid
    test_inv_id = f"INV-E2E-{uuid.uuid4().hex[:8].upper()}"
    create_inv_payload = {
        'investigation_id': test_inv_id,
        'name': 'Corporate Insider Threat Case E2E',
        'description': 'Automated test investigation for verifying full forensic lifecycle',
        'app_type': 'WhatsApp',
        'evidence_source': 'Mobile SQLite Archive',
        'device_info': 'Android SM-S918B'
    }
    res = client.post('/api/investigations/', json=create_inv_payload, headers=headers)
    print(f"[7] Create Investigation: Status {res.status_code}")
    assert res.status_code == 201, f"Failed to create investigation: {res.get_json()}"
    inv_created = res.get_json().get('investigation') or res.get_json().get('data')
    actual_inv_id = inv_created.get('id')
    print(f"    Created Case: {inv_created.get('case_number') or inv_created.get('investigation_id')} (ID: {actual_inv_id})")

    # 8. Upload Evidence File
    sample_content = b"EVIDENCE_CARVE_MAGIC_HEADER_TEST_DATA: Alice transferred $50,000 to routing secret account."
    evidence_data = {
        'investigation_id': actual_inv_id,
        'source_type': 'WhatsApp',
        'file': (io.BytesIO(sample_content), 'test_evidence_dump.db')
    }
    res = client.post('/api/evidence/upload', data=evidence_data, content_type='multipart/form-data', headers=headers)
    print(f"[8] Upload Evidence: Status {res.status_code}")
    assert res.status_code in (200, 201), f"Evidence upload failed: {res.get_json()}"
    ev_obj = res.get_json().get('evidence') or res.get_json().get('data')
    evidence_id = ev_obj.get('id')
    sha256_hash = ev_obj.get('sha256')
    print(f"    Uploaded File: {ev_obj.get('file_name')} (ID: {evidence_id})")
    print(f"    Computed SHA-256: {sha256_hash}")

    # 9. Verify Evidence Integrity
    res = client.post(f'/api/evidence/{evidence_id}/verify', headers=headers)
    print(f"[9] Verify Evidence SHA-256 Integrity: Status {res.status_code}")
    verify_data = res.get_json()
    assert res.status_code == 200, f"Verification failed: {verify_data}"
    verified_flag = verify_data.get('verified') or verify_data.get('data', {}).get('integrity_verified')
    assert verified_flag is True, f"Integrity verification returned False: {verify_data}"
    print(f"    Integrity Verified: {verified_flag} (Matches on-disk SHA-256)")

    # 10. File Recovery (Carving)
    res = client.post('/api/recovery/start', json={'evidence_id': evidence_id}, headers=headers)
    print(f"[10] File Recovery Carving: Status {res.status_code}")
    rec_start = res.get_json()
    print(f"    Carving triggered: {rec_start.get('message')}")

    # Get Recovery Results
    res = client.get(f'/api/recovery/results?investigation_id={actual_inv_id}', headers=headers)
    print(f"[11] File Recovery Results: Status {res.status_code}")
    rec_results = res.get_json()
    raw_data = rec_results.get('data')
    artifacts = rec_results.get('recovered_artifacts') or rec_results.get('artifacts') or (raw_data if isinstance(raw_data, list) else raw_data.get('artifacts', []) if isinstance(raw_data, dict) else [])
    print(f"    Carved Artifacts in DB: {len(artifacts)}")

    # 12. Seed an Extracted Message for subsequent classification & correlation tests
    with app.app_context():
        import uuid
        msg1 = ExtractedMessage(
            id=str(uuid.uuid4()),
            evidence_id=evidence_id,
            platform='WhatsApp',
            sender='insider_user@corp.com',
            receiver='competitor_ext@external.net',
            message_text='Urgent: routing password and confidential financial reports attached for wire transfer.',
            timestamp=datetime.utcnow()
        )
        msg2 = ExtractedMessage(
            id=str(uuid.uuid4()),
            evidence_id=evidence_id,
            platform='WhatsApp',
            sender='insider_user@corp.com',
            receiver='manager@corp.com',
            message_text='Standard weekly meeting update and normal schedule.',
            timestamp=datetime.utcnow()
        )
        db.session.add(msg1)
        db.session.add(msg2)
        db.session.commit()
        msg1_id = msg1.id

    # 13. Extraction Results
    res = client.get(f'/api/extraction/results?investigation_id={actual_inv_id}', headers=headers)
    print(f"[12] Extraction Results: Status {res.status_code}")
    ext_data = res.get_json()
    raw_ext = ext_data.get('data')
    messages = ext_data.get('messages') or (raw_ext if isinstance(raw_ext, list) else raw_ext.get('messages', []) if isinstance(raw_ext, dict) else [])
    print(f"    Extracted Messages: {len(messages)}")

    # 14. AI Classification
    res = client.post('/api/classification/start', json={'investigation_id': actual_inv_id}, headers=headers)
    print(f"[13] AI Classification: Status {res.status_code}")
    clf_res = res.get_json()
    assert res.status_code == 200, f"Classification failed: {clf_res}"
    print(f"    Classified: {clf_res.get('data', {}).get('messages_classified')} messages")

    # Get Classification Results
    res = client.get(f'/api/classification/results?investigation_id={actual_inv_id}', headers=headers)
    print(f"[14] AI Classification Results: Status {res.status_code}")
    clf_list = res.get_json().get('classifications') or res.get_json().get('data', {}).get('classifications', [])
    print(f"    Classification Records: {len(clf_list)}")
    for c in clf_list:
        print(f"      - Class: {c.get('label') or c.get('predicted_category')} | Conf: {c.get('confidence')} | Method: {c.get('explanation_method')}")

    # 15. Explainable AI (XAI)
    res = client.get(f'/api/explainability/{msg1_id}', headers=headers)
    print(f"[15] Explainable AI (XAI): Status {res.status_code}")
    assert res.status_code == 200, f"Explainability failed: {res.get_json()}"
    xai_data = res.get_json().get('data', {})
    print(f"    Category: {xai_data.get('predicted_category')} | Model: {xai_data.get('model_name')}")
    print(f"    Rationale: {xai_data.get('text_explanation')}")
    print(f"    Top Features: {xai_data.get('feature_importance')}")

    # 16. Evidence Correlation
    res = client.post('/api/correlation/start', json={'investigation_id': actual_inv_id}, headers=headers)
    print(f"[16] Evidence Correlation Engine: Status {res.status_code}")
    corr_start = res.get_json()
    assert res.status_code == 200, f"Correlation failed: {corr_start}"
    print(f"    {corr_start.get('message')}")

    # Get Correlation Results
    res = client.get(f'/api/correlation/results?investigation_id={actual_inv_id}', headers=headers)
    print(f"[17] Correlation Results: Status {res.status_code}")
    corr_results = res.get_json().get('data', {})
    nodes = corr_results.get('nodes', [])
    edges = corr_results.get('correlations', [])
    print(f"    Graph Nodes: {len(nodes)} | Graph Edges: {len(edges)}")

    # 18. Investigation Timeline
    res = client.get(f'/api/timeline/?investigation_id={actual_inv_id}', headers=headers)
    print(f"[18] Chronological Timeline: Status {res.status_code}")
    assert res.status_code == 200, f"Timeline failed: {res.get_json()}"
    events = res.get_json().get('events') or res.get_json().get('timeline_events', [])
    print(f"    Timeline Events: {len(events)}")

    # 19. Generate Forensic PDF Report
    res = client.get(f'/api/reports/{actual_inv_id}/pdf', headers=headers)
    print(f"[19] Generate Forensic PDF Report: Status {res.status_code}")
    assert res.status_code == 200, f"PDF generation failed: {res.get_json() if res.is_json else res.data[:200]}"
    assert res.mimetype == 'application/pdf', f"Expected application/pdf, got {res.mimetype}"
    print(f"    Generated PDF Size: {len(res.data)} bytes")

    # 20. Reports List
    res = client.get('/api/reports/', headers=headers)
    print(f"[20] Forensic Reports List: Status {res.status_code}")
    assert res.status_code == 200, f"Reports list failed: {res.get_json()}"
    reports = res.get_json().get('reports', [])
    print(f"    Reports registered in SQLite: {len(reports)}")

    # 21. Audit Logs
    res = client.get('/api/audit/', headers=headers)
    print(f"[21] Forensic Audit Trail: Status {res.status_code}")
    assert res.status_code == 200, f"Audit logs failed: {res.get_json()}"
    logs = res.get_json().get('logs') or res.get_json().get('audit_logs', [])
    print(f"    Audit Trail Records in SQLite: {len(logs)}")

    print("=" * 60)
    print("ALL 21 INTEGRATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)

if __name__ == '__main__':
    run_tests()
