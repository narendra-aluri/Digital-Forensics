import json
from flask import Blueprint, request, jsonify, current_app
from app import db
from app.models.models import Classification, ExtractedMessage, Evidence, Investigation
from app.ml.classifier import get_classifier, classify_message, MESSAGE_CATEGORIES

explainability_bp = Blueprint('explainability', __name__, url_prefix='/api/explainability')


def _resolve_investigation_id(inv_id_or_case: str):
    """Resolve investigation id by either UUID or case_number."""
    if not inv_id_or_case:
        return None
    inv = Investigation.query.filter(
        (Investigation.id == inv_id_or_case) | (Investigation.case_number == inv_id_or_case)
    ).first()
    if inv:
        return inv.id
    return inv_id_or_case


def _compute_detailed_attribution(text: str, predicted_category: str = None):
    """
    Computes exact mathematical linear feature attribution:
    Attribution(feature_i, class_c) = TF-IDF(i) * Coefficient(c, i)
    Returns positive_features, negative_features, all_features, alternative_categories.
    """
    clf_engine = get_classifier()
    if clf_engine.msg_lr is None or clf_engine.msg_tfidf is None:
        clf_engine.load_message_classifier()

    clean_text = (text or '').strip()
    if not clean_text or len(clean_text) < 2:
        return [], [], [], []

    vec = clf_engine.msg_tfidf.transform([clean_text])
    feature_names = clf_engine.msg_tfidf.get_feature_names_out()
    classes = list(clf_engine.msg_lr.classes_)
    probabilities = clf_engine.msg_lr.predict_proba(vec)[0]

    if predicted_category and predicted_category in classes:
        best_idx = classes.index(predicted_category)
    else:
        best_idx = int(probabilities.argmax())

    nz_indices = vec.indices
    nz_data = vec.data

    positive_features = []
    negative_features = []
    all_features = []

    coef = clf_engine.msg_lr.coef_[best_idx]
    for idx, tfidf_val in zip(nz_indices, nz_data):
        coef_val = float(coef[idx])
        tfidf_f = float(tfidf_val)
        weight = round(tfidf_f * coef_val, 4)
        term = str(feature_names[idx])
        feat_dict = {
            'token': term,
            'feature': term,
            'weight': weight,
            'score': round(abs(weight), 4),
            'tfidf': round(tfidf_f, 4),
            'coefficient': round(coef_val, 4),
            'contribution': 'positive' if weight > 0 else ('negative' if weight < 0 else 'neutral')
        }
        all_features.append(feat_dict)
        if weight > 0:
            positive_features.append(feat_dict)
        elif weight < 0:
            negative_features.append(feat_dict)

    positive_features.sort(key=lambda x: x['weight'], reverse=True)
    negative_features.sort(key=lambda x: x['weight'])  # most negative first
    all_features.sort(key=lambda x: abs(x['weight']), reverse=True)

    alternative_categories = []
    for c_idx, c_name in enumerate(classes):
        if c_idx == best_idx:
            continue
        c_prob = round(float(probabilities[c_idx]), 4)
        c_coef = clf_engine.msg_lr.coef_[c_idx]
        c_tokens = []
        for idx, tfidf_val in zip(nz_indices, nz_data):
            c_weight = round(float(tfidf_val) * float(c_coef[idx]), 4)
            if c_weight > 0:
                c_tokens.append({
                    'token': str(feature_names[idx]),
                    'feature': str(feature_names[idx]),
                    'weight': c_weight,
                    'score': c_weight,
                    'tfidf': round(float(tfidf_val), 4),
                    'coefficient': round(float(c_coef[idx]), 4)
                })
        c_tokens.sort(key=lambda x: x['weight'], reverse=True)
        alternative_categories.append({
            'category': c_name,
            'probability': c_prob,
            'score': c_prob,
            'top_contributing_features': c_tokens[:5]
        })
    alternative_categories.sort(key=lambda x: x['probability'], reverse=True)

    return positive_features, negative_features, all_features, alternative_categories


@explainability_bp.route('/', methods=['GET'])
def list_explainable_artifacts():
    """
    List all classified messages for an investigation with their explainability metadata.
    Query params: investigation_id, category, search, page, per_page.
    """
    try:
        inv_param = request.args.get('investigation_id')
        category_filter = request.args.get('category')
        search_query = request.args.get('search') or request.args.get('q')
        page = max(1, int(request.args.get('page', 1)))
        per_page = min(500, max(1, int(request.args.get('per_page', 50))))

        query = db.session.query(Classification, ExtractedMessage, Evidence).join(
            ExtractedMessage, Classification.message_id == ExtractedMessage.id
        ).join(
            Evidence, ExtractedMessage.evidence_id == Evidence.id
        )

        actual_inv_id = _resolve_investigation_id(inv_param)
        if actual_inv_id:
            query = query.filter(Evidence.investigation_id == actual_inv_id)

        if category_filter and category_filter != 'ALL':
            query = query.filter(Classification.label == category_filter)

        if search_query and search_query.strip():
            term = f"%{search_query.strip()}%"
            query = query.filter(
                db.or_(
                    ExtractedMessage.message_text.ilike(term),
                    ExtractedMessage.sender.ilike(term),
                    ExtractedMessage.receiver.ilike(term),
                    ExtractedMessage.thread_id.ilike(term),
                    Classification.label.ilike(term)
                )
            )

        paginated = query.order_by(Classification.classified_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )

        items = []
        for clf, msg, ev in paginated.items:
            # Custom message id
            custom_id = None
            if msg.metadata_json:
                try:
                    m_meta = json.loads(msg.metadata_json)
                    custom_id = m_meta.get('message_id') or m_meta.get('msg_id')
                except Exception:
                    pass
            if not custom_id:
                custom_id = msg.thread_id or msg.id[:8]

            is_fallback = (clf.model_name == 'RuleBasedFallbackClassifier' or clf.explanation_method == 'fallback_rule_based')

            items.append({
                'classification_id': clf.id,
                'message_id': msg.id,
                'custom_message_id': custom_id,
                'artifact_name': f"Message {custom_id} ({msg.sender} -> {msg.receiver})",
                'message_text': msg.message_text,
                'sender': msg.sender,
                'receiver': msg.receiver,
                'platform': msg.platform,
                'timestamp': msg.timestamp.isoformat() if msg.timestamp else None,
                'predicted_category': clf.label,
                'confidence': clf.confidence,
                'model_name': clf.model_name,
                'model_version': clf.model_version or '2.0.0',
                'is_fallback': is_fallback,
                'classified_at': clf.classified_at.isoformat() if clf.classified_at else None,
                'source_evidence_filename': ev.filename if ev else None,
                'source_evidence_id': ev.id if ev else None
            })

        return jsonify({
            'success': True,
            'data': {
                'items': items,
                'total': paginated.total,
                'page': page,
                'per_page': per_page,
                'pages': paginated.pages
            },
            'items': items,
            'total': paginated.total,
            'message': f"{paginated.total} explainable classification record(s) found"
        }), 200

    except Exception as e:
        current_app.logger.exception("Error in list_explainable_artifacts: %s", e)
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@explainability_bp.route('/<string:message_id>', methods=['GET'])
def get_explanation(message_id):
    """
    Get transparent, mathematical feature attribution for a classified message.
    Supports lookup by ExtractedMessage UUID, Classification UUID, or thread_id (e.g. MSG001).
    """
    try:
        # 1. Resolve message
        message = ExtractedMessage.query.get(message_id)
        clf = None

        if not message:
            # Check if message_id was actually a Classification ID
            clf = Classification.query.get(message_id)
            if clf:
                message = clf.message
            else:
                # Try finding message by thread_id or metadata message_id
                msgs = ExtractedMessage.query.filter(
                    (ExtractedMessage.thread_id == message_id) |
                    (ExtractedMessage.id.like(f"{message_id}%")) |
                    (ExtractedMessage.metadata_json.like(f'%"message_id": "{message_id}"%'))
                ).all()
                if msgs:
                    message = msgs[0]

        if not message:
            return jsonify({
                'success': False,
                'data': None,
                'message': f"Message with ID '{message_id}' not found"
            }), 404

        # 2. Resolve classification
        if not clf:
            classifications = Classification.query.filter_by(message_id=message.id).order_by(
                Classification.classified_at.desc()
            ).all()
            if classifications:
                clf = classifications[0]

        # If no classification record exists:
        if not clf:
            allow_infer = request.args.get('allow_infer', '').lower() == 'true'
            if not allow_infer:
                return jsonify({
                    'success': False,
                    'data': None,
                    'message': f"No classification record found for message '{message_id}'. Please run AI classification first."
                }), 404

            # On-the-fly inference if explicitly allowed
            inferred = classify_message(message.message_text)
            label = inferred.get('predicted_category')
            confidence = inferred.get('confidence')
            model_name = inferred.get('model_name')
            model_version = inferred.get('model_version', '2.0.0')
            method = inferred.get('explanation_method')
            decision_text = inferred.get('explanation')
            all_scores = inferred.get('scores', {})
            is_fallback = (model_name == 'RuleBasedFallbackClassifier' or method == 'fallback_rule_based')
            classified_at = None
        else:
            label = clf.label
            confidence = clf.confidence
            model_name = clf.model_name
            model_version = clf.model_version or '2.0.0'
            method = clf.explanation_method or 'tfidf_linear_attribution'
            is_fallback = (model_name == 'RuleBasedFallbackClassifier' or method == 'fallback_rule_based')
            classified_at = clf.classified_at.isoformat() if clf.classified_at else None

            # Parse explanation data & all scores
            explanation_data = {}
            if clf.explanation_data:
                try:
                    explanation_data = json.loads(clf.explanation_data)
                except Exception:
                    explanation_data = {}

            all_scores = {}
            if clf.all_scores:
                try:
                    all_scores = json.loads(clf.all_scores)
                except Exception:
                    all_scores = {}

            decision_text = explanation_data.get('explanation') or f"Classified as '{label}' with {round(confidence * 100, 1)}% confidence."

        # 3. Compute mathematical feature attribution
        if not is_fallback:
            pos_feats, neg_feats, all_feats, alt_cats = _compute_detailed_attribution(
                message.message_text,
                predicted_category=label
            )
            feat_list = pos_feats[:5] if pos_feats else all_feats[:5]
        else:
            # Fallback rule-based attribution
            pos_feats = []
            if clf and clf.explanation_data:
                try:
                    exp_d = json.loads(clf.explanation_data)
                    pos_feats = exp_d.get('feature_importance', [])
                except Exception:
                    pass
            if not pos_feats:
                pos_feats = [{'token': 'keyword_rule', 'feature': 'keyword_rule', 'weight': 0.85, 'score': 0.85, 'tfidf': None, 'coefficient': None, 'contribution': 'positive'}]
            neg_feats = []
            all_feats = pos_feats
            alt_cats = []
            feat_list = pos_feats

        # 4. Source Evidence Metadata
        ev = message.evidence if message else None
        source_evidence = None
        if ev:
            source_evidence = {
                'id': ev.id,
                'filename': ev.filename,
                'file_size': ev.file_size,
                'file_type': ev.file_type,
                'sha256': ev.sha256_hash,
                'platform': ev.source_platform or message.platform,
                'status': ev.status,
                'investigation_id': ev.investigation_id
            }

        # 5. Custom message identifier (e.g. MSG001)
        custom_id = None
        if message.metadata_json:
            try:
                m_meta = json.loads(message.metadata_json)
                custom_id = m_meta.get('message_id') or m_meta.get('msg_id')
            except Exception:
                pass
        if not custom_id:
            custom_id = message.thread_id or message.id[:8]

        # 6. Model Transparency Metadata
        model_transparency = {
            'algorithm': 'TF-IDF Vectorizer + Multinomial Logistic Regression' if not is_fallback else 'Deterministic Keyword Heuristics',
            'model_name': model_name,
            'model_version': model_version,
            'feature_extraction': 'TF-IDF (1,000 max features, sublinear_tf=True)' if not is_fallback else 'Keyword Substring Matching',
            'ngram_range': [1, 2] if not is_fallback else [1, 1],
            'categories': MESSAGE_CATEGORIES,
            'is_fallback': is_fallback,
            'is_trained_ml': not is_fallback,
            'classifier_type': 'Trained Scikit-Learn Model' if not is_fallback else 'Rule-Based Fallback Classifier'
        }

        # 7. Analyst Interpretation Guidance & Limitations
        analyst_guidance = (
            "Algorithmic outputs represent statistical feature correlations and linguistic patterns, "
            "NOT verified forensic intent or proof of employee guilt. Forensic examiners must corroborate "
            "all classification indicators with primary bitstream records, file hashes, and investigative context."
        )

        limitations = (
            "Model is trained on corporate insider threat communication lexicons. Short messages, domain-specific "
            "acronyms, sarcasm, or obfuscated ciphertext may exhibit lower confidence or default to baseline distributions."
        )

        resp_payload = {
            'success': True,
            'data': {
                'message_id': message.id,
                'custom_message_id': custom_id,
                'message_text': message.message_text,
                'content': message.message_text,
                'sender': message.sender,
                'receiver': message.receiver,
                'platform': message.platform,
                'timestamp': message.timestamp.isoformat() if message.timestamp else None,
                'predicted_category': label,
                'confidence': confidence,
                'model_name': model_name,
                'model_version': model_version,
                'is_fallback': is_fallback,
                'classified_at': classified_at,
                'source_evidence': source_evidence,
                'source_evidence_filename': ev.filename if ev else None,
                'source_evidence_id': ev.id if ev else None,
                'text_explanation': decision_text,
                'decision_summary': decision_text,
                'feature_importance': feat_list,
                'positive_features': pos_feats,
                'negative_features': neg_feats,
                'all_features': all_feats,
                'alternative_categories': alt_cats,
                'class_probabilities': all_scores,
                'all_scores': all_scores,
                'scores': all_scores,
                'model_transparency': model_transparency,
                'analyst_guidance': analyst_guidance,
                'limitations': limitations,
                'classification': {
                    'id': clf.id if clf else None,
                    'label': label,
                    'confidence': confidence,
                    'model': model_name,
                    'model_version': model_version,
                    'classified_at': classified_at,
                    'is_fallback': is_fallback
                },
                'explanation': {
                    'method': method,
                    'formula': 'Attribution(feature_i, class_c) = TFIDF(i) * Coef(c, i)',
                    'feature_importance': feat_list,
                    'positive_features': pos_feats,
                    'negative_features': neg_feats,
                    'alternative_categories': alt_cats,
                    'class_probabilities': all_scores,
                    'decision_summary': decision_text,
                    'model_transparency': model_transparency,
                    'analyst_guidance': analyst_guidance,
                    'limitations': limitations
                }
            },
            'message': 'Explanation retrieved successfully'
        }

        try:
            from app.utils.helpers import log_audit
            log_audit(
                action='explainability_report_accessed',
                event_category='explainability',
                target_type='extracted_message',
                target_id=message.id,
                investigation_id=ev.investigation_id if ev else None,
                source_evidence_id=ev.id if ev else None,
                details={'thread_id': message.thread_id, 'predicted_category': label, 'confidence': confidence}
            )
        except Exception:
            pass

        return jsonify(resp_payload), 200

    except Exception as e:
        current_app.logger.exception("Error in get_explanation: %s", e)
        return jsonify({
            'success': False,
            'data': None,
            'message': f"Failed to retrieve explanation: {str(e)}"
        }), 500
