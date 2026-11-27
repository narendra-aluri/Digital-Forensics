import os
import sys
import json
import uuid
import hashlib
import pytest
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from app import create_app, db
from app.models.models import (
    Investigation,
    Evidence,
    ExtractedMessage,
    Classification,
    CorrelationResult,
    NetworkNode,
    User
)
from app.utils.auth import generate_auth_token
from app.correlation.engine import CorrelationEngine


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


def setup_demo_investigation_and_messages(client, case_id_suffix, auth_headers):
    """Helper to create an investigation, evidence, and extract synthetic messages."""
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )
    assert os.path.exists(sample_json_path), f"Dataset not found at {sample_json_path}"

    with client.application.app_context():
        unique_suffix = uuid.uuid4().hex[:6].upper()
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Correlation E2E Case {case_id_suffix} {unique_suffix}",
            case_number=f"CORR-{case_id_suffix}-{unique_suffix}",
            status="Active"
        )
        db.session.add(inv)
        db.session.flush()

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

    # Execute extraction endpoint to populate extracted_messages table
    ext_res = client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )
    assert ext_res.status_code == 200
    ext_data = ext_res.get_json()
    assert ext_data['success'] is True
    assert ext_data['messages_extracted'] == 4

    return inv_id, ev_id


def test_correlation_test_a_participant_correlation(test_client, auth_headers):
    """
    TEST A – Participant Correlation:
    - Uses MSG001 - MSG004.
    - MSG001: employee01 -> employee02
    - MSG002: employee02 -> employee01
    - MSG003: employee01 -> employee03
    - MSG004: employee03 -> employee01
    - Verifies bilateral communication between employee01 & employee02.
    - Verifies bilateral communication between employee01 & employee03.
    - Verifies shared participant hub correlation (employee01 connecting employee02 & employee03).
    - Verifies supporting observations and relationship explanations are non-empty.
    """
    inv_id, ev_id = setup_demo_investigation_and_messages(test_client, "TEST-A", auth_headers)

    res = test_client.post(
        '/api/correlation/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert res.status_code == 200
    data = res.get_json()
    assert data['success'] is True
    correlations = data['correlations']

    participant_corrs = [c for c in correlations if c.get('category') == 'participant_correlation']
    assert len(participant_corrs) >= 3, "Expected at least 2 bilateral ties + 1 hub correlation"

    # Verify bilateral links
    bilateral_pairs = [
        set([c['source_entity'], c['target_entity']])
        for c in participant_corrs if c['relationship_type'] == 'bilateral_communication'
    ]
    assert {'employee01', 'employee02'} in bilateral_pairs
    assert {'employee01', 'employee03'} in bilateral_pairs

    # Verify shared participant hub
    hub_corrs = [c for c in participant_corrs if c['relationship_type'] == 'shared_participant_hub']
    assert len(hub_corrs) >= 1
    hub = hub_corrs[0]
    assert hub['source_entity'] == 'employee01'
    assert 'employee02' in hub['target_entity'] and 'employee03' in hub['target_entity']
    assert len(hub['supporting_observations']) >= 2
    assert "mutual communication hub" in hub['relationship_explanation'].lower()


def test_correlation_test_b_temporal_correlation(test_client, auth_headers):
    """
    TEST B – Temporal Correlation:
    - Tests chronological relationships between message timestamps from sample_messages.json.
    - MSG001 (09:30:00 UTC) and MSG002 (09:35:00 UTC): turnaround latency 5 mins (300s).
    - MSG003 (10:15:00 UTC) and MSG004 (10:20:00 UTC): turnaround latency 5 mins (300s).
    - Verifies sequential response correlations are detected with exact 5-minute latency.
    - Verifies session cluster correlation covers the full 50-minute window (09:30 to 10:20 UTC).
    """
    inv_id, ev_id = setup_demo_investigation_and_messages(test_client, "TEST-B", auth_headers)

    res = test_client.post(
        '/api/correlation/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert res.status_code == 200
    correlations = res.get_json()['correlations']

    temporal_corrs = [c for c in correlations if c.get('category') == 'temporal_correlation']
    assert len(temporal_corrs) >= 3

    # Check for sequential response delays
    seq_corrs = [c for c in temporal_corrs if c['relationship_type'] == 'sequential_response']
    assert len(seq_corrs) >= 2

    # Map sequential pairs by source -> target
    seq_map = {c['source']: c for c in seq_corrs}
    assert 'MSG001' in seq_map
    assert seq_map['MSG001']['target'] == 'MSG002'
    assert seq_map['MSG001']['response_delay_minutes'] == 5.0
    assert seq_map['MSG001']['response_delay_seconds'] == 300.0

    assert 'MSG003' in seq_map
    assert seq_map['MSG003']['target'] == 'MSG004'
    assert seq_map['MSG003']['response_delay_minutes'] == 5.0
    assert seq_map['MSG003']['response_delay_seconds'] == 300.0

    # Check for overall temporal session cluster
    cluster_corrs = [c for c in temporal_corrs if c['relationship_type'] == 'temporal_cluster']
    assert len(cluster_corrs) >= 1
    cluster = cluster_corrs[0]
    assert cluster['evidence_count'] == 4
    assert cluster['total_span_minutes'] == 50.0
    assert cluster['total_span_seconds'] == 3000.0
    assert '09:30' in cluster['earliest_timestamp']
    assert '10:20' in cluster['latest_timestamp']


def test_correlation_temporal_cluster_regression_timestamps(test_client, auth_headers):
    """
    REGRESSION TEST – Temporal Timestamps & Duration Precision:
    Verifies that the temporal correlation engine uses actual minimum and maximum
    timestamps from SQLite and computes exact durations without hardcoding:
    - Earliest timestamp: 09:30 UTC
    - Latest timestamp: 10:20 UTC
    - Total span: 50.0 minutes (3000.0 seconds)
    - MSG001 -> MSG002 response delay: 5.0 minutes (300.0 seconds)
    - MSG003 -> MSG004 response delay: 5.0 minutes (300.0 seconds)
    """
    inv_id, ev_id = setup_demo_investigation_and_messages(test_client, "REGRESS-TIME", auth_headers)

    res = test_client.post(
        '/api/correlation/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert res.status_code == 200
    data = res.get_json()['data']
    correlations = data['correlations']

    # 1. Verify Temporal Session Cluster
    clusters = [c for c in correlations if c.get('relationship_type') == 'temporal_cluster']
    assert len(clusters) == 1, "Expected exactly 1 temporal cluster correlation"
    tc = clusters[0]

    assert tc['total_span_minutes'] == 50.0, f"Expected 50.0 minutes total span, got {tc['total_span_minutes']}"
    assert tc['total_span_seconds'] == 3000.0, f"Expected 3000.0 seconds total span, got {tc['total_span_seconds']}"
    assert '09:30:00' in tc['earliest_timestamp'], f"Expected 09:30:00 in earliest_timestamp, got {tc['earliest_timestamp']}"
    assert '10:20:00' in tc['latest_timestamp'], f"Expected 10:20:00 in latest_timestamp, got {tc['latest_timestamp']}"

    # Verify observations reflect 09:30, 10:20, and 50.0 minutes
    obs_text = " ".join(tc.get('supporting_observations', []))
    assert '09:30:00 UTC' in obs_text
    assert '10:20:00 UTC' in obs_text
    assert '50.0 minute(s)' in obs_text

    # 2. Verify MSG001 -> MSG002 turnaround delay (09:30 -> 09:35)
    turnaround_1 = next(
        (c for c in correlations if c.get('source') == 'MSG001' and c.get('target') == 'MSG002'),
        None
    )
    assert turnaround_1 is not None, "Expected sequential response from MSG001 to MSG002"
    assert turnaround_1['response_delay_minutes'] == 5.0, f"Expected 5.0 min delay, got {turnaround_1['response_delay_minutes']}"
    assert turnaround_1['response_delay_seconds'] == 300.0, f"Expected 300.0 sec delay, got {turnaround_1['response_delay_seconds']}"

    # 3. Verify MSG003 -> MSG004 turnaround delay (10:15 -> 10:20)
    turnaround_2 = next(
        (c for c in correlations if c.get('source') == 'MSG003' and c.get('target') == 'MSG004'),
        None
    )
    assert turnaround_2 is not None, "Expected sequential response from MSG003 to MSG004"
    assert turnaround_2['response_delay_minutes'] == 5.0, f"Expected 5.0 min delay, got {turnaround_2['response_delay_minutes']}"
    assert turnaround_2['response_delay_seconds'] == 300.0, f"Expected 300.0 sec delay, got {turnaround_2['response_delay_seconds']}"


def test_correlation_test_c_classification_correlation(test_client, auth_headers):
    """
    TEST C – Classification Correlation:
    - Runs AI Classification first to populate classifications table.
    - Runs Evidence Correlation.
    - Verifies that classification results are associated with the messages.
    - Confirms that 'Normal / Benign communication' correlation cluster is established.
    - Verifies evidence count is 4.
    """
    inv_id, ev_id = setup_demo_investigation_and_messages(test_client, "TEST-C", auth_headers)

    # 1. Run Classification
    clf_res = test_client.post(
        '/api/classification/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert clf_res.status_code == 200

    # 2. Run Correlation
    corr_res = test_client.post(
        '/api/correlation/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert corr_res.status_code == 200
    correlations = corr_res.get_json()['correlations']

    clf_corrs = [c for c in correlations if c.get('category') == 'classification_correlation']
    assert len(clf_corrs) >= 1

    benign_corr = [c for c in clf_corrs if c['relationship_type'] == 'benign_communication_cluster']
    assert len(benign_corr) >= 1
    assert benign_corr[0]['target_entity'] == 'Normal / Benign communication'
    assert benign_corr[0]['evidence_count'] == 4
    assert len(benign_corr[0]['related_message_ids']) == 4
    assert "baseline" in benign_corr[0]['relationship_explanation'].lower()


def test_correlation_test_d_database_persistence(test_client, auth_headers):
    """
    TEST D – Database Persistence:
    - Verifies correlation records are saved in the correlation_results table in SQLite.
    - Verifies network nodes are saved in the network_nodes table in SQLite.
    - Verifies all required fields (source, target, relationship_type, strength, confidence, details) are persisted.
    """
    inv_id, ev_id = setup_demo_investigation_and_messages(test_client, "TEST-D", auth_headers)

    res = test_client.post(
        '/api/correlation/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert res.status_code == 200

    with test_client.application.app_context():
        # Check CorrelationResult rows
        db_corrs = CorrelationResult.query.filter_by(investigation_id=inv_id).all()
        assert len(db_corrs) >= 5, f"Expected at least 5 correlation records, got {len(db_corrs)}"

        for cr in db_corrs:
            assert cr.source_entity is not None
            assert cr.target_entity is not None
            assert cr.relationship_type is not None
            assert 0.0 <= cr.strength <= 1.0
            assert 0.0 <= cr.confidence <= 1.0
            assert cr.details is not None
            details = json.loads(cr.details)
            assert 'category' in details
            assert 'relationship_explanation' in details

        # Check NetworkNode rows
        db_nodes = NetworkNode.query.filter_by(investigation_id=inv_id).all()
        assert len(db_nodes) >= 3, f"Expected at least 3 network nodes, got {len(db_nodes)}"
        node_ids = [n.node_id for n in db_nodes]
        assert any('person_employee01' in nid or 'employee01' in nid for nid in node_ids)


def test_correlation_test_e_duplicate_prevention(test_client, auth_headers):
    """
    TEST E – Duplicate Prevention & Idempotency:
    - Run correlation once: records are created.
    - Run correlation a second time on the same investigation: records are updated in place.
    - Verify that row count in correlation_results does NOT double.
    - Verify updated_correlations > 0 and new_correlations == 0 on the second run.
    """
    inv_id, ev_id = setup_demo_investigation_and_messages(test_client, "TEST-E", auth_headers)

    # First run
    res1 = test_client.post(
        '/api/correlation/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert res1.status_code == 200
    data1 = res1.get_json()['data']
    initial_count = data1['correlation_count']
    assert data1['new_correlations'] == initial_count
    assert data1['updated_correlations'] == 0

    with test_client.application.app_context():
        row_count_1 = CorrelationResult.query.filter_by(investigation_id=inv_id).count()
        assert row_count_1 == initial_count

    # Second run
    res2 = test_client.post(
        '/api/correlation/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert res2.status_code == 200
    data2 = res2.get_json()['data']
    assert data2['correlation_count'] == initial_count
    assert data2['new_correlations'] == 0
    assert data2['updated_correlations'] == initial_count

    # Verify database still has exactly the same number of rows
    with test_client.application.app_context():
        row_count_2 = CorrelationResult.query.filter_by(investigation_id=inv_id).count()
        assert row_count_2 == row_count_1


def test_correlation_test_f_results_and_summary_api(test_client, auth_headers):
    """
    TEST F – Results & Summary API:
    - Query GET /api/correlation/results?investigation_id=...
    - Query GET /api/correlation/summary?investigation_id=...
    - Test category filtering (?category=participant_correlation)
    - Verify summary metrics (total_correlations, category_distribution, unique_participants).
    """
    inv_id, ev_id = setup_demo_investigation_and_messages(test_client, "TEST-F", auth_headers)

    test_client.post(
        '/api/correlation/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )

    # 1. Summary endpoint
    sum_res = test_client.get(f'/api/correlation/summary?investigation_id={inv_id}', headers=auth_headers)
    assert sum_res.status_code == 200
    sum_data = sum_res.get_json()['data']
    assert sum_data['total_correlations'] >= 5
    assert sum_data['participant_count'] >= 3
    assert 'employee01' in sum_data['unique_participants']
    assert 'employee02' in sum_data['unique_participants']
    assert 'employee03' in sum_data['unique_participants']
    assert 'employee01' in sum_data['hub_participants']
    assert sum_data['category_distribution']['participant_correlation'] >= 3

    # 2. Results endpoint without filters
    res_all = test_client.get(f'/api/correlation/results?investigation_id={inv_id}', headers=auth_headers)
    assert res_all.status_code == 200
    all_data = res_all.get_json()
    assert all_data['total'] >= 5
    assert len(all_data['correlations']) == all_data['total']

    # 3. Results endpoint filtering by category
    res_part = test_client.get(
        f'/api/correlation/results?investigation_id={inv_id}&category=participant_correlation',
        headers=auth_headers
    )
    assert res_part.status_code == 200
    part_data = res_part.get_json()
    assert part_data['total'] >= 3
    for c in part_data['correlations']:
        assert c['category'] == 'participant_correlation'


def test_correlation_test_g_error_handling(test_client, auth_headers):
    """
    TEST G – Error Handling:
    - POST /api/correlation/start with missing investigation_id -> 400.
    - POST /api/correlation/start with non-existent investigation -> 404.
    - POST /api/correlation/start on investigation with no messages -> 404.
    - GET /api/correlation/summary with missing investigation_id -> 400.
    """
    # Missing investigation_id
    res_no_inv = test_client.post(
        '/api/correlation/start',
        json={},
        headers=auth_headers
    )
    assert res_no_inv.status_code == 400

    # Non-existent investigation
    res_fake_inv = test_client.post(
        '/api/correlation/start',
        json={'investigation_id': 'non-existent-uuid-99999'},
        headers=auth_headers
    )
    assert res_fake_inv.status_code == 404

    # Investigation with no messages
    with test_client.application.app_context():
        empty_inv = Investigation(
            id=str(uuid.uuid4()),
            name="Empty Correlation Test",
            case_number=f"CORR-EMPTY-{uuid.uuid4().hex[:6].upper()}",
            status="Active"
        )
        db.session.add(empty_inv)
        db.session.commit()
        empty_id = empty_inv.id

    res_empty = test_client.post(
        '/api/correlation/start',
        json={'investigation_id': empty_id},
        headers=auth_headers
    )
    assert res_empty.status_code == 404
    assert "No extracted messages found" in res_empty.get_json().get('message', '')

    # Missing investigation_id on summary
    res_sum_no_inv = test_client.get('/api/correlation/summary', headers=auth_headers)
    assert res_sum_no_inv.status_code == 400
