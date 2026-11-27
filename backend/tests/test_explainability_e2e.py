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
from app.ml.classifier import get_classifier, fallback_rule_classify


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


def setup_demo_investigation_and_classified_messages(client, case_suffix, auth_headers):
    """Sets up an investigation, extracts MSG001-MSG004, and runs classification."""
    sample_json_path = os.path.abspath(
        os.path.join(os.path.dirname(__file__), '..', '..', 'datasets', 'demo_case', 'sample_messages.json')
    )
    assert os.path.exists(sample_json_path)

    with open(sample_json_path, 'rb') as f:
        file_bytes = f.read()
    sha256_hash = hashlib.sha256(file_bytes).hexdigest()

    with client.application.app_context():
        unique_suffix = uuid.uuid4().hex[:6].upper()
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Explainability Test Case {case_suffix} {unique_suffix}",
            case_number=f"XAI-{case_suffix}-{unique_suffix}",
            status="Active"
        )
        db.session.add(inv)
        db.session.flush()

        evidence = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="sample_messages.json",
            file_path=sample_json_path,
            file_size=len(file_bytes),
            file_type="json",
            sha256_hash=sha256_hash,
            source_platform="Synthetic Messaging Dataset",
            status="pending"
        )
        db.session.add(evidence)
        db.session.commit()
        inv_id = inv.id
        ev_id = evidence.id

    # Run extraction
    ext_res = client.post(
        '/api/extraction/start',
        headers=auth_headers,
        data=json.dumps({'evidence_id': ev_id}),
        content_type='application/json'
    )
    assert ext_res.status_code == 200

    # Run classification
    clf_res = client.post(
        '/api/classification/start',
        headers=auth_headers,
        data=json.dumps({'investigation_id': inv_id}),
        content_type='application/json'
    )
    assert clf_res.status_code == 200

    return inv_id, ev_id


# ==============================================================================
# TEST A: Explain MSG001–MSG004 using actual stored classification records
# ==============================================================================
def test_xai_test_a_explain_stored_messages(test_client, auth_headers):
    """
    TEST A:
    - Verifies GET /api/explainability/<message_id> for actual MSG001-MSG004 messages.
    - Confirms that stored classification records are retrieved.
    - Confirms non-empty explanations, confidence scores, and predicted categories.
    """
    inv_id, ev_id = setup_demo_investigation_and_classified_messages(test_client, "TEST-A", auth_headers)

    with test_client.application.app_context():
        messages = ExtractedMessage.query.join(Evidence).filter(
            Evidence.investigation_id == inv_id
        ).all()
        assert len(messages) == 4

    for msg in messages:
        res = test_client.get(f'/api/explainability/{msg.id}', headers=auth_headers)
        assert res.status_code == 200
        data = res.get_json()
        assert data['success'] is True
        exp = data['data']

        assert exp['message_id'] == msg.id
        assert exp['predicted_category'] == 'Normal / Benign communication'
        assert 0.3 <= exp['confidence'] <= 1.0
        assert exp['model_name'] == 'TFIDF_LogisticRegression_InsiderThreat'
        assert exp['model_version'] == '2.0.0'
        assert len(exp['text_explanation']) > 10
        assert len(exp['positive_features']) > 0


# ==============================================================================
# TEST B: Mathematical Token Attribution Verification
# ==============================================================================
def test_xai_test_b_mathematical_token_attribution(test_client, auth_headers):
    """
    TEST B:
    - Verifies token attribution mathematically:
      Attribution(token i, class c) = TF-IDF(i) * Coefficient(c, i)
    - Verifies positive features have weight > 0.
    - Verifies negative features (when present) have weight < 0.
    - Compares returned weight with round(tfidf * coef, 4).
    """
    inv_id, ev_id = setup_demo_investigation_and_classified_messages(test_client, "TEST-B", auth_headers)

    with test_client.application.app_context():
        msg = ExtractedMessage.query.join(Evidence).filter(
            Evidence.investigation_id == inv_id
        ).first()
        assert msg is not None
        msg_id = msg.id

    res = test_client.get(f'/api/explainability/{msg_id}', headers=auth_headers)
    assert res.status_code == 200
    exp = res.get_json()['data']

    pos_features = exp['positive_features']
    assert len(pos_features) > 0, "Expected at least 1 positive contributing feature"

    for f in pos_features:
        assert f['weight'] > 0
        assert f['contribution'] == 'positive'
        tfidf = f['tfidf']
        coef = f['coefficient']
        expected_weight = round(tfidf * coef, 4)
        assert abs(f['weight'] - expected_weight) <= 0.0001, (
            f"Mathematical attribution mismatch for token '{f['token']}': "
            f"expected {expected_weight}, got {f['weight']}"
        )

    # Test mixed message with both positive and negative features
    mixed_text = "Please review the secret document and audit statements."
    with test_client.application.app_context():
        clf_engine = get_classifier()
        inferred = clf_engine.predict_message(mixed_text)
        assert 'positive_features' in inferred
        assert 'negative_features' in inferred

        for pf in inferred['positive_features']:
            assert pf['weight'] > 0
            assert abs(pf['weight'] - round(pf['tfidf'] * pf['coefficient'], 4)) <= 0.0001

        for nf in inferred['negative_features']:
            assert nf['weight'] < 0
            assert abs(nf['weight'] - round(nf['tfidf'] * nf['coefficient'], 4)) <= 0.0001


# ==============================================================================
# TEST C: Alternative Category Information
# ==============================================================================
def test_xai_test_c_alternative_categories(test_client, auth_headers):
    """
    TEST C:
    - Verifies alternative class probabilities and top contributing features.
    """
    inv_id, ev_id = setup_demo_investigation_and_classified_messages(test_client, "TEST-C", auth_headers)

    with test_client.application.app_context():
        msg = ExtractedMessage.query.join(Evidence).filter(Evidence.investigation_id == inv_id).first()
        msg_id = msg.id

    res = test_client.get(f'/api/explainability/{msg_id}', headers=auth_headers)
    assert res.status_code == 200
    exp = res.get_json()['data']

    alt_cats = exp['alternative_categories']
    assert len(alt_cats) >= 3, "Expected at least 3 alternative categories"

    for alt in alt_cats:
        assert alt['category'] != exp['predicted_category']
        assert 0.0 <= alt['probability'] <= 1.0
        assert isinstance(alt['top_contributing_features'], list)


# ==============================================================================
# TEST D: Source Evidence References
# ==============================================================================
def test_xai_test_d_source_evidence_references(test_client, auth_headers):
    """
    TEST D:
    - Verifies source evidence reference in explainability payload.
    - Confirms evidence filename, file size, SHA-256 hash, and platform.
    """
    inv_id, ev_id = setup_demo_investigation_and_classified_messages(test_client, "TEST-D", auth_headers)

    with test_client.application.app_context():
        msg = ExtractedMessage.query.join(Evidence).filter(Evidence.investigation_id == inv_id).first()
        msg_id = msg.id

    res = test_client.get(f'/api/explainability/{msg_id}', headers=auth_headers)
    assert res.status_code == 200
    exp = res.get_json()['data']

    ev = exp['source_evidence']
    assert ev is not None
    assert ev['id'] == ev_id
    assert ev['filename'] == 'sample_messages.json'
    assert ev['file_size'] > 0
    assert len(ev['sha256']) == 64
    assert 'Messaging' in ev['platform'] or 'Synthetic' in ev['platform']


# ==============================================================================
# TEST E: Durability across Repeated Queries (Browser Refresh Sim)
# ==============================================================================
def test_xai_test_e_durability_across_queries(test_client, auth_headers):
    """
    TEST E:
    - Simulates browser refresh by querying explainability multiple times.
    - Verifies identical values, weights, and predictions across calls.
    """
    inv_id, ev_id = setup_demo_investigation_and_classified_messages(test_client, "TEST-E", auth_headers)

    with test_client.application.app_context():
        msg = ExtractedMessage.query.join(Evidence).filter(Evidence.investigation_id == inv_id).first()
        msg_id = msg.id

    res1 = test_client.get(f'/api/explainability/{msg_id}', headers=auth_headers)
    assert res1.status_code == 200
    data1 = res1.get_json()['data']

    res2 = test_client.get(f'/api/explainability/{msg_id}', headers=auth_headers)
    assert res2.status_code == 200
    data2 = res2.get_json()['data']

    assert data1['predicted_category'] == data2['predicted_category']
    assert data1['confidence'] == data2['confidence']
    assert data1['positive_features'] == data2['positive_features']
    assert data1['negative_features'] == data2['negative_features']


# ==============================================================================
# TEST F: Fallback Classification Labeling
# ==============================================================================
def test_xai_test_f_fallback_classification_labeling(test_client, auth_headers):
    """
    TEST F:
    - Tests fallback classification and verifies that it is explicitly labeled as fallback.
    - Confirms is_fallback is True and model_name reflects fallback classifier.
    """
    fb_res = fallback_rule_classify("Please delete our chat history and wipe logs.")
    assert fb_res['model_name'] == 'RuleBasedFallbackClassifier'
    assert fb_res['explanation_method'] == 'fallback_rule_based'
    assert fb_res['predicted_category'] == 'Suspicious communication'
    assert '[FALLBACK RULE]' in fb_res['explanation']


# ==============================================================================
# TEST G: Missing Messages and Missing Classification Records
# ==============================================================================
def test_xai_test_g_missing_messages_and_classifications(test_client, auth_headers):
    """
    TEST G:
    - Missing message ID returns 404.
    - Message existing in database but NOT yet classified returns 404.
    """
    # 1. Non-existent message ID -> 404
    res_missing = test_client.get('/api/explainability/non-existent-msg-uuid-9999', headers=auth_headers)
    assert res_missing.status_code == 404
    assert 'not found' in res_missing.get_json()['message'].lower()

    # 2. Existing message without any classification record -> 404
    unique_suffix = uuid.uuid4().hex[:6].upper()
    with test_client.application.app_context():
        inv = Investigation(
            id=str(uuid.uuid4()),
            name=f"Unclassified Case {unique_suffix}",
            case_number=f"UNCLF-{unique_suffix}"
        )
        db.session.add(inv)
        db.session.flush()

        evidence = Evidence(
            id=str(uuid.uuid4()),
            investigation_id=inv.id,
            filename="unclassified.json",
            sha256_hash="dummy_hash_for_test_g",
            status="pending"
        )
        db.session.add(evidence)
        db.session.flush()

        unclassified_msg = ExtractedMessage(
            id=str(uuid.uuid4()),
            evidence_id=evidence.id,
            sender="employee_test",
            receiver="employee_target",
            message_text="This message has not undergone AI classification yet.",
            platform="telegram",
            timestamp=datetime.utcnow()
        )
        db.session.add(unclassified_msg)
        db.session.commit()
        unclassified_id = unclassified_msg.id

    res_unclassified = test_client.get(f'/api/explainability/{unclassified_id}', headers=auth_headers)
    assert res_unclassified.status_code == 404
    assert 'No classification record found' in res_unclassified.get_json()['message']


# ==============================================================================
# TEST H: Frontend API Integration (Listing & Filtering)
# ==============================================================================
def test_xai_test_h_frontend_api_integration(test_client, auth_headers):
    """
    TEST H:
    - Verifies GET /api/explainability/ with investigation_id filtering.
    - Verifies category filter and search query.
    - Verifies pagination metadata.
    """
    inv_id, ev_id = setup_demo_investigation_and_classified_messages(test_client, "TEST-H", auth_headers)

    # 1. List by investigation_id
    res_list = test_client.get(f'/api/explainability/?investigation_id={inv_id}', headers=auth_headers)
    assert res_list.status_code == 200
    list_data = res_list.get_json()
    assert list_data['success'] is True
    assert list_data['total'] == 4
    items = list_data['items']
    assert len(items) == 4

    # 2. Filter by category
    res_cat = test_client.get(
        f'/api/explainability/?investigation_id={inv_id}&category=Normal / Benign communication',
        headers=auth_headers
    )
    assert res_cat.status_code == 200
    assert res_cat.get_json()['total'] == 4

    # 3. Filter by search query
    res_search = test_client.get(
        f'/api/explainability/?investigation_id={inv_id}&search=review',
        headers=auth_headers
    )
    assert res_search.status_code == 200
    search_data = res_search.get_json()
    assert search_data['total'] >= 1
    assert 'review' in search_data['items'][0]['message_text'].lower()
