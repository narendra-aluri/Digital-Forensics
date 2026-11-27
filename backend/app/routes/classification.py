import uuid
import json
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from app import db
from app.models.models import (
    ExtractedMessage, Classification, ExtractionJob,
    Evidence, Investigation, TimelineEvent, AuditLog
)
from app.ml.classifier import classify_message, get_classifier, MESSAGE_CATEGORIES

classification_bp = Blueprint('classification', __name__, url_prefix='/api/classification')


@classification_bp.route('/start', methods=['POST'])
def start_classification():
    try:
        data = request.get_json() or {}
        evidence_id = data.get('evidence_id')
        investigation_id = data.get('investigation_id')
        message_ids = data.get('message_ids')

        if not evidence_id and not investigation_id and not message_ids:
            return jsonify({
                'success': False,
                'data': None,
                'message': 'Missing required parameter: investigation_id, evidence_id, or message_ids is required.'
            }), 400

        if investigation_id:
            inv = Investigation.query.filter(
                (Investigation.id == investigation_id) |
                (Investigation.case_number == investigation_id)
            ).first()
            if not inv:
                return jsonify({
                    'success': False,
                    'data': None,
                    'message': f"Investigation '{investigation_id}' not found."
                }), 404

        # Query messages to classify
        query = ExtractedMessage.query
        if message_ids and isinstance(message_ids, list):
            query = query.filter(ExtractedMessage.id.in_(message_ids))
        elif evidence_id:
            query = query.filter(ExtractedMessage.evidence_id == evidence_id)
        elif investigation_id:
            query = query.join(Evidence, ExtractedMessage.evidence_id == Evidence.id).outerjoin(
                Investigation, Evidence.investigation_id == Investigation.id
            ).filter(
                (Evidence.investigation_id == investigation_id) |
                (Investigation.case_number == investigation_id) |
                (Investigation.id == investigation_id)
            )

        messages = query.order_by(ExtractedMessage.timestamp.asc()).all()

        if not messages:
            return jsonify({
                'success': False,
                'data': None,
                'message': 'No extracted messages found to classify. Please extract messaging artifacts first.',
                'code': 'NO_MESSAGES'
            }), 404

        first_evidence_id = evidence_id or messages[0].evidence_id
        first_inv_id = investigation_id or (messages[0].evidence.investigation_id if messages[0].evidence else None)

        job = ExtractionJob(
            id=str(uuid.uuid4()),
            evidence_id=first_evidence_id,
            job_type='classification',
            status='running',
            progress=0,
            started_at=datetime.utcnow(),
            created_at=datetime.utcnow()
        )
        db.session.add(job)
        db.session.commit()

        # Audit log for classification start
        from app.utils.helpers import log_audit
        log_audit(
            action='classification_initiated',
            event_category='ai_classification',
            target_type='investigation',
            target_id=first_inv_id,
            investigation_id=first_inv_id,
            source_evidence_id=first_evidence_id,
            details={
                'model_version': '2.0.0',
                'algorithm': 'TF-IDF + Logistic Regression',
                'messages_queued': len(messages)
            }
        )

        clf_engine = get_classifier()
        new_count = 0
        already_count = 0
        label_counts = {cat: 0 for cat in MESSAGE_CATEGORIES}
        results_preview = []

        for msg in messages:
            res = clf_engine.predict_message(msg.message_text)
            pred_cat = res['predicted_category']
            conf = res['confidence']
            m_name = res['model_name']
            m_ver = res['model_version']

            label_counts[pred_cat] = label_counts.get(pred_cat, 0) + 1
            results_preview.append({
                'message_id': msg.id,
                'predicted_category': pred_cat,
                'confidence': conf,
                'model_name': m_name,
                'model_version': m_ver,
                'feature_importance': res.get('feature_importance', []),
                'explanation': res.get('explanation', '')
            })

            # Duplicate Prevention: Check if already classified with this model version
            existing_clf = Classification.query.filter_by(
                message_id=msg.id,
                model_name=m_name,
                model_version=m_ver
            ).first()

            exp_payload = {
                'feature_importance': res.get('feature_importance', []),
                'positive_features': res.get('positive_features', []),
                'negative_features': res.get('negative_features', []),
                'all_features': res.get('all_features', []),
                'alternative_categories': res.get('alternative_categories', []),
                'explanation': res.get('explanation', ''),
                'scores': res.get('scores', {})
            }

            if existing_clf:
                # Update existing record without creating duplicate rows
                existing_clf.label = pred_cat
                existing_clf.confidence = conf
                existing_clf.all_scores = json.dumps(res['scores'])
                existing_clf.explanation_method = res['explanation_method']
                existing_clf.explanation_data = json.dumps(exp_payload)
                existing_clf.classified_at = datetime.utcnow()
                already_count += 1
            else:
                clf = Classification(
                    id=str(uuid.uuid4()),
                    message_id=msg.id,
                    model_name=m_name,
                    model_version=m_ver,
                    label=pred_cat,
                    confidence=conf,
                    all_scores=json.dumps(res['scores']),
                    explanation_method=res['explanation_method'],
                    explanation_data=json.dumps(exp_payload),
                    classified_at=datetime.utcnow()
                )
                db.session.add(clf)
                new_count += 1

        total_classified = len(messages)

        # Log timeline event (idempotent duplicate prevention)
        if first_inv_id:
            existing_clf_tl = TimelineEvent.query.filter_by(
                investigation_id=first_inv_id,
                source_evidence_id=first_evidence_id,
                event_type='ai_classification'
            ).first()
            clf_desc = f"AI classified {total_classified} communication records ({new_count} new, {already_count} verified)"
            clf_meta = {
                'category': 'ai_classification',
                'title': 'AI Classification Completed',
                'total_classified': total_classified,
                'new_classifications': new_count,
                'already_classified': already_count,
                'label_distribution': label_counts,
                'status': 'success',
                'evidence_id': first_evidence_id
            }
            if existing_clf_tl:
                existing_clf_tl.event_description = clf_desc
                existing_clf_tl.metadata_json = json.dumps(clf_meta)
                existing_clf_tl.timestamp = datetime.utcnow()
            else:
                tl = TimelineEvent(
                    id=str(uuid.uuid4()),
                    investigation_id=first_inv_id,
                    event_type='ai_classification',
                    event_description=clf_desc,
                    actor='system',
                    target='extracted_messages',
                    platform='ai_inference',
                    source_evidence_id=first_evidence_id,
                    timestamp=datetime.utcnow(),
                    metadata_json=json.dumps(clf_meta)
                )
                db.session.add(tl)

            from app.utils.helpers import log_audit
            log_audit(
                action='ai_classification_completed',
                event_category='ai_classification',
                target_type='investigation',
                target_id=first_inv_id,
                investigation_id=first_inv_id,
                source_evidence_id=first_evidence_id,
                details={
                    'model_version': '2.0.0',
                    'total_classified': total_classified,
                    'new_classifications': new_count,
                    'already_classified': already_count,
                    'label_distribution': label_counts
                }
            )

        job.status = 'completed'
        job.progress = 100
        job.completed_at = datetime.utcnow()
        job.result_summary = json.dumps({
            'classified': total_classified,
            'new_classifications': new_count,
            'already_classified': already_count,
            'label_distribution': label_counts
        })
        db.session.commit()

        if already_count > 0 and new_count == 0:
            msg_text = f"Classification verified: {total_classified} message(s) already classified (0 duplicates created)."
        else:
            msg_text = f"Classification complete — {total_classified} message(s) processed ({new_count} new)."

        return jsonify({
            'success': True,
            'operation_completed': True,
            'status': 'completed',
            'data': {
                'job_id': job.id,
                'messages_classified': total_classified,
                'total_analyzed': total_classified,
                'classified_count': total_classified,
                'new_classifications': new_count,
                'already_classified': already_count,
                'skipped_count': already_count,
                'label_distribution': label_counts,
                'model_name': 'TFIDF_LogisticRegression_InsiderThreat',
                'model_version': '2.0.0',
                'results': results_preview
            },
            'results': results_preview,
            'total_analyzed': total_classified,
            'classified_count': total_classified,
            'messages_classified': total_classified,
            'message': msg_text
        }), 200

    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Error in start_classification: %s", e)
        try:
            from app.utils.helpers import log_audit
            log_audit(
                action='classification_failed',
                event_category='ai_classification',
                target_type='investigation',
                target_id=first_inv_id if 'first_inv_id' in locals() else None,
                investigation_id=first_inv_id if 'first_inv_id' in locals() else None,
                status='FAILURE',
                details={'error': str(e)}
            )
        except Exception:
            pass
        return jsonify({
            'success': False,
            'data': None,
            'message': f"Classification failed: {str(e)}",
            'code': 'CLASSIFICATION_FAILED'
        }), 500


@classification_bp.route('/results', methods=['GET'])
def get_classification_results():
    try:
        evidence_id = request.args.get('evidence_id')
        investigation_id = request.args.get('investigation_id')
        label_filter = request.args.get('category') or request.args.get('label')
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 200))

        query = Classification.query
        if label_filter:
            query = query.filter(Classification.label == label_filter)

        if evidence_id:
            query = query.join(ExtractedMessage, Classification.message_id == ExtractedMessage.id).filter(
                ExtractedMessage.evidence_id == evidence_id
            )
        elif investigation_id:
            query = query.join(ExtractedMessage, Classification.message_id == ExtractedMessage.id).join(
                Evidence, ExtractedMessage.evidence_id == Evidence.id
            ).outerjoin(
                Investigation, Evidence.investigation_id == Investigation.id
            ).filter(
                (Evidence.investigation_id == investigation_id) |
                (Investigation.case_number == investigation_id) |
                (Investigation.id == investigation_id)
            )

        paginated = query.order_by(Classification.classified_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        classifications_list = [c.to_dict() for c in paginated.items]

        # Category distribution
        dist = {}
        for c in classifications_list:
            cat = c.get('predicted_category') or c.get('label') or 'Unknown'
            dist[cat] = dist.get(cat, 0) + 1

        return jsonify({
            'success': True,
            'items': classifications_list,
            'total': paginated.total,
            'classifications': classifications_list,
            'data': {
                'items': classifications_list,
                'classifications': classifications_list,
                'total': paginated.total,
                'page': page,
                'per_page': per_page,
                'pages': paginated.pages,
                'distribution': dist
            },
            'message': f"{paginated.total} classification(s) retrieved"
        }), 200

    except Exception as e:
        current_app.logger.exception("Error in get_classification_results: %s", e)
        return jsonify({
            'success': False,
            'data': None,
            'message': f"Failed to retrieve classification results: {str(e)}"
        }), 500


@classification_bp.route('/summary', methods=['GET'])
def get_classification_summary():
    try:
        investigation_id = request.args.get('investigation_id')
        evidence_id = request.args.get('evidence_id')

        query = Classification.query
        if evidence_id:
            query = query.join(ExtractedMessage, Classification.message_id == ExtractedMessage.id).filter(
                ExtractedMessage.evidence_id == evidence_id
            )
        elif investigation_id:
            query = query.join(ExtractedMessage, Classification.message_id == ExtractedMessage.id).join(
                Evidence, ExtractedMessage.evidence_id == Evidence.id
            ).outerjoin(
                Investigation, Evidence.investigation_id == Investigation.id
            ).filter(
                (Evidence.investigation_id == investigation_id) |
                (Investigation.case_number == investigation_id) |
                (Investigation.id == investigation_id)
            )

        all_items = query.all()
        total = len(all_items)
        distribution = {}
        confidences = []
        threat_count = 0

        for item in all_items:
            cat = item.label or 'Unknown'
            distribution[cat] = distribution.get(cat, 0) + 1
            if item.confidence is not None:
                confidences.append(item.confidence)
            if cat != 'Normal / Benign communication' and cat != 'Unknown / Requires analyst review':
                threat_count += 1

        mean_conf = round(float(sum(confidences) / len(confidences)), 4) if confidences else 0.0

        return jsonify({
            'success': True,
            'data': {
                'total_classified': total,
                'category_distribution': distribution,
                'threat_indicators': threat_count,
                'threat_indicators_count': threat_count,
                'benign_count': distribution.get('Normal / Benign communication', 0),
                'mean_confidence': mean_conf,
                'model_name': 'TFIDF_LogisticRegression_InsiderThreat',
                'model_version': '2.0.0'
            },
            'message': 'Classification summary computed'
        }), 200

    except Exception as e:
        current_app.logger.exception("Error in get_classification_summary: %s", e)
        return jsonify({
            'success': False,
            'data': None,
            'message': f"Failed to get summary: {str(e)}"
        }), 500
