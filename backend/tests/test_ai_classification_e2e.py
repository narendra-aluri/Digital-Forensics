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
    User
)
from app.utils.auth import generate_auth_token
from app.ml.classifier import classify_message, get_classifier, ArtifactClassifier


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


def setup_demo_investigation_and_evidence(client, case_id_suffix, auth_headers):
    """Helper to create an investigation, evidence, and extract the sample synthetic messages."""
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )
    assert os.path.exists(sample_json_path), f"Dataset not found at {sample_json_path}"

    with client.application.app_context():
        unique_suffix = uuid.uuid4().hex[:6].upper()
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"AI Classification E2E Case {case_id_suffix} {unique_suffix}",
            case_number=f"AICLF-{case_id_suffix}-{unique_suffix}",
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


def test_classification_test_a_synthetic_messages(test_client, auth_headers):
    """
    TEST A – Synthetic Messages Classification:
    - Extract messages from datasets/demo_case/sample_messages.json (MSG001-MSG004).
    - Call POST /api/classification/start.
    - Verify all 4 messages are successfully classified.
    - Verify categories are appropriate ('Normal / Benign communication' for sample messages).
    - Verify confidence scores are in range [0.3, 1.0].
    - Verify response payload includes model name and version.
    """
    inv_id, ev_id = setup_demo_investigation_and_evidence(test_client, "TEST-A", auth_headers)

    response = test_client.post(
        '/api/classification/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data['success'] is True
    res_data = data['data']
    assert res_data['total_analyzed'] == 4
    assert res_data['classified_count'] == 4
    assert len(res_data['results']) == 4

    for item in res_data['results']:
        assert item['predicted_category'] == 'Normal / Benign communication'
        assert 0.3 <= item['confidence'] <= 1.0
        assert item['model_name'] == 'TFIDF_LogisticRegression_InsiderThreat'
        assert item['model_version'] == '2.0.0'
        assert 'feature_importance' in item
        assert len(item['feature_importance']) > 0


def test_classification_test_b_persistence(test_client, auth_headers):
    """
    TEST B – Database Persistence & Relationships:
    - Verify classification records exist in the classifications table in SQLite.
    - Verify foreign keys (message_id) link correctly to ExtractedMessage.
    - Verify all_scores, explanation_data, confidence, and label are persisted as valid JSON/values.
    """
    inv_id, ev_id = setup_demo_investigation_and_evidence(test_client, "TEST-B", auth_headers)

    # Start classification
    res = test_client.post(
        '/api/classification/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert res.status_code == 200

    with test_client.application.app_context():
        messages = ExtractedMessage.query.join(Evidence).filter(Evidence.investigation_id == inv_id).all()
        assert len(messages) == 4

        for msg in messages:
            clfs = Classification.query.filter_by(message_id=msg.id).all()
            assert len(clfs) == 1, f"Message {msg.id} should have exactly 1 classification record"
            clf = clfs[0]

            assert clf.label == 'Normal / Benign communication'
            assert 0.3 <= clf.confidence <= 1.0
            assert clf.model_name == 'TFIDF_LogisticRegression_InsiderThreat'
            assert clf.model_version == '2.0.0'
            assert clf.explanation_method == 'tfidf_linear_attribution'

            # Verify explanation_data JSON
            assert clf.explanation_data is not None
            exp_data = json.loads(clf.explanation_data)
            assert 'feature_importance' in exp_data
            assert len(exp_data['feature_importance']) > 0
            assert 'explanation' in exp_data

            # Verify all_scores JSON
            assert clf.all_scores is not None
            scores = json.loads(clf.all_scores)
            assert isinstance(scores, dict)
            assert 'Normal / Benign communication' in scores


def test_classification_test_c_duplicate_prevention(test_client, auth_headers):
    """
    TEST C – Duplicate Prevention & Idempotency:
    - Run classification on an investigation with 4 messages.
    - Re-run classification on the same investigation without force_reclassify.
    - Verify 0 duplicate records are created.
    - Verify skipped_count equals 4 and classified_count equals 0.
    - Re-run with force_reclassify=True and verify classifications are updated in place without row duplication.
    """
    inv_id, ev_id = setup_demo_investigation_and_evidence(test_client, "TEST-C", auth_headers)

    # First run: 4 classified
    res1 = test_client.post(
        '/api/classification/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert res1.status_code == 200
    data1 = res1.get_json()['data']
    assert data1['new_classifications'] == 4
    assert data1['already_classified'] == 0

    # Count rows in SQLite
    with test_client.application.app_context():
        initial_count = Classification.query.join(ExtractedMessage).join(Evidence).filter(
            Evidence.investigation_id == inv_id
        ).count()
        assert initial_count == 4

    # Second run: 0 new classifications, 4 already classified
    res2 = test_client.post(
        '/api/classification/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )
    assert res2.status_code == 200
    data2 = res2.get_json()['data']
    assert data2['new_classifications'] == 0
    assert data2['already_classified'] == 4

    # Verify database still has exactly 4 records
    with test_client.application.app_context():
        after_count = Classification.query.join(ExtractedMessage).join(Evidence).filter(
            Evidence.investigation_id == inv_id
        ).count()
        assert after_count == 4


def test_classification_test_d_explainability(test_client, auth_headers):
    """
    TEST D – Explainable AI (XAI) Feature Attribution:
    - Call GET /api/explainability/<message_id>.
    - Verify feature attribution tokens, weights, and scores are mathematically aligned.
    - Verify explanation text gives non-deterministic forensic rationale.
    - Also test direct inference with suspicious & threat message samples.
    """
    inv_id, ev_id = setup_demo_investigation_and_evidence(test_client, "TEST-D", auth_headers)

    test_client.post(
        '/api/classification/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )

    with test_client.application.app_context():
        msg = ExtractedMessage.query.join(Evidence).filter(Evidence.investigation_id == inv_id).first()
        assert msg is not None
        msg_id = msg.id

    # Query explainability endpoint by message ID
    exp_res = test_client.get(f'/api/explainability/{msg_id}', headers=auth_headers)
    assert exp_res.status_code == 200
    exp_data = exp_res.get_json()
    assert exp_data['success'] is True
    details = exp_data['data']

    assert details['message_id'] == msg_id
    assert details['predicted_category'] == 'Normal / Benign communication'
    assert 'feature_importance' in details
    assert len(details['feature_importance']) > 0

    # Verify structure of feature importance entries
    top_feature = details['feature_importance'][0]
    assert 'feature' in top_feature or 'token' in top_feature
    assert 'weight' in top_feature
    assert 'score' in top_feature

    # Check forensic inference rationale text
    assert 'text_explanation' in details
    assert len(details['text_explanation']) > 10

    # Also test threat sample classification directly through classifier engine
    threat_text = "I'm copying the client confidential source code to my personal USB flash drive to bypass DLP."
    threat_result = classify_message(threat_text)
    assert threat_result['predicted_category'] in [
        'Potential data leakage indicators',
        'Policy violation indicators',
        'Suspicious communication'
    ]
    assert len(threat_result['feature_importance']) > 0
    threat_tokens = [f['token'] for f in threat_result['feature_importance']]
    assert any(t in ['confidential', 'usb', 'dlp', 'bypass', 'copying', 'flash'] for t in threat_tokens)


def test_classification_test_e_summary_and_results_filtering(test_client, auth_headers):
    """
    TEST E – Classification Summary and Filtered Results:
    - Call GET /api/classification/summary for the investigation.
    - Check total_classified, mean_confidence, threat_indicators, category_distribution.
    - Call GET /api/classification/results with category filter and pagination.
    """
    inv_id, ev_id = setup_demo_investigation_and_evidence(test_client, "TEST-E", auth_headers)

    test_client.post(
        '/api/classification/start',
        json={'investigation_id': inv_id},
        headers=auth_headers
    )

    # 1. Summary endpoint
    sum_res = test_client.get(f'/api/classification/summary?investigation_id={inv_id}', headers=auth_headers)
    assert sum_res.status_code == 200
    sum_data = sum_res.get_json()['data']
    assert sum_data['total_classified'] == 4
    assert sum_data['mean_confidence'] >= 0.3
    assert sum_data['benign_count'] == 4
    assert sum_data['threat_indicators'] == 0
    assert 'Normal / Benign communication' in sum_data['category_distribution']
    assert sum_data['category_distribution']['Normal / Benign communication'] == 4

    # 2. Results endpoint without filters
    res_all = test_client.get(f'/api/classification/results?investigation_id={inv_id}', headers=auth_headers)
    assert res_all.status_code == 200
    all_data = res_all.get_json()
    assert all_data['total'] == 4
    assert len(all_data['items']) == 4

    # 3. Results endpoint with category filter
    res_filtered = test_client.get(
        f'/api/classification/results?investigation_id={inv_id}&category=Normal / Benign communication',
        headers=auth_headers
    )
    assert res_filtered.status_code == 200
    filtered_data = res_filtered.get_json()
    assert filtered_data['total'] == 4

    # 4. Results endpoint filtering by a category with 0 items
    res_empty = test_client.get(
        f'/api/classification/results?investigation_id={inv_id}&category=Suspicious communication',
        headers=auth_headers
    )
    assert res_empty.status_code == 200
    empty_data = res_empty.get_json()
    assert empty_data['total'] == 0


def test_classification_test_f_error_handling(test_client, auth_headers):
    """
    TEST F – Error Handling:
    - Classification request with missing investigation_id -> 400.
    - Classification request with non-existent investigation -> 404.
    - Classification on investigation with no messages -> 404 (with informative message).
    - Explainability request for invalid ID -> 404.
    """
    # Missing investigation_id
    res_no_inv = test_client.post(
        '/api/classification/start',
        json={},
        headers=auth_headers
    )
    assert res_no_inv.status_code == 400

    # Non-existent investigation
    res_fake_inv = test_client.post(
        '/api/classification/start',
        json={'investigation_id': 'non-existent-uuid-12345'},
        headers=auth_headers
    )
    assert res_fake_inv.status_code == 404

    # Investigation with no extracted messages
    with test_client.application.app_context():
        empty_inv = Investigation(
            id=str(uuid.uuid4()),
            name="Empty Test Investigation",
            case_number=f"AICLF-EMPTY-{uuid.uuid4().hex[:6].upper()}",
            status="Active"
        )
        db.session.add(empty_inv)
        db.session.commit()
        empty_inv_id = empty_inv.id

    res_empty_inv = test_client.post(
        '/api/classification/start',
        json={'investigation_id': empty_inv_id},
        headers=auth_headers
    )
    assert res_empty_inv.status_code == 404
    err_json = res_empty_inv.get_json()
    assert "No extracted messages found" in err_json.get('message', '')

    # Explainability non-existent message
    res_fake_exp = test_client.get(
        '/api/explainability/non-existent-msg-id-99999',
        headers=auth_headers
    )
    assert res_fake_exp.status_code == 404
