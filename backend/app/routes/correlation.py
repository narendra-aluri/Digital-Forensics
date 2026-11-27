import uuid
import json
import logging
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from app import db
from app.models.models import (
    Investigation, Evidence, ExtractedMessage,
    CorrelationResult, NetworkNode, TimelineEvent, AuditLog
)
from app.correlation.engine import CorrelationEngine

logger = logging.getLogger(__name__)

correlation_bp = Blueprint('correlation', __name__, url_prefix='/api/correlation')


def _resolve_investigation(inv_identifier: str):
    """Resolves an investigation by UUID or case_number."""
    if not inv_identifier:
        return None
    return Investigation.query.filter(
        (Investigation.id == inv_identifier) |
        (Investigation.case_number == inv_identifier)
    ).first()


@correlation_bp.route('/start', methods=['POST'])
def start_correlation():
    try:
        data = request.get_json() or {}
        investigation_id = data.get('investigation_id')

        if not investigation_id:
            return jsonify({
                'success': False,
                'data': None,
                'message': 'investigation_id is required'
            }), 400

        investigation = _resolve_investigation(investigation_id)
        if not investigation:
            return jsonify({
                'success': False,
                'data': None,
                'message': f"Investigation '{investigation_id}' not found"
            }), 404

        actual_inv_id = investigation.id

        # Audit log for correlation start
        from app.utils.helpers import log_audit
        log_audit(
            action='correlation_started',
            event_category='evidence_correlation',
            target_type='investigation',
            target_id=actual_inv_id,
            investigation_id=actual_inv_id,
            details={'investigation_name': investigation.name, 'case_number': investigation.case_number}
        )

        # Verify messages exist
        evidence_ids = [e.id for e in Evidence.query.filter_by(investigation_id=actual_inv_id).all()]
        messages_count = ExtractedMessage.query.filter(ExtractedMessage.evidence_id.in_(evidence_ids)).count() if evidence_ids else 0

        if messages_count == 0:
            return jsonify({
                'success': False,
                'data': None,
                'message': 'No extracted messages found to correlate. Please extract artifacts first.',
                'code': 'NO_MESSAGES'
            }), 404

        # Run Correlation Engine
        engine = CorrelationEngine()
        corr_data = engine.run_correlation(actual_inv_id, db.session)

        # Log timeline event (idempotent duplicate prevention)
        existing_corr_tl = TimelineEvent.query.filter_by(
            investigation_id=actual_inv_id,
            event_type='evidence_correlation'
        ).first()
        corr_desc = (
            f"Generated {corr_data['correlation_count']} cross-evidence correlations across "
            f"{corr_data['node_count']} nodes ({corr_data['new_correlations']} new, "
            f"{corr_data['updated_correlations']} verified)."
        )
        corr_meta = {
            'category': 'evidence_correlation',
            'title': 'Evidence Correlation Completed',
            'correlation_count': corr_data['correlation_count'],
            'node_count': corr_data['node_count'],
            'edge_count': corr_data['edge_count'],
            'category_summary': corr_data.get('category_summary', {}),
            'status': 'success'
        }
        if existing_corr_tl:
            existing_corr_tl.event_description = corr_desc
            existing_corr_tl.metadata_json = json.dumps(corr_meta)
            existing_corr_tl.timestamp = datetime.utcnow()
        else:
            tl = TimelineEvent(
                id=str(uuid.uuid4()),
                investigation_id=actual_inv_id,
                event_type='evidence_correlation',
                event_description=corr_desc,
                actor='system',
                target='correlation_graph',
                platform='forensic_engine',
                source_evidence_id=evidence_ids[0] if evidence_ids else None,
                timestamp=datetime.utcnow(),
                metadata_json=json.dumps(corr_meta)
            )
            db.session.add(tl)

        # Audit log
        from app.utils.helpers import log_audit
        log_audit(
            action='evidence_correlation_completed',
            event_category='evidence_correlation',
            target_type='investigation',
            target_id=actual_inv_id,
            investigation_id=actual_inv_id,
            details={
                'correlation_count': corr_data['correlation_count'],
                'category_summary': corr_data['category_summary'],
                'node_count': corr_data['node_count'],
                'edge_count': corr_data['edge_count']
            }
        )

        return jsonify({
            'success': True,
            'operation_completed': True,
            'status': 'completed',
            'data': corr_data,
            'correlations': corr_data['correlations'],
            'nodes': corr_data['nodes'],
            'edges': corr_data['edges'],
            'findings': corr_data['findings'],
            'summary': corr_data['category_summary'],
            'message': (
                f"Evidence correlation complete — {corr_data['correlation_count']} relationships identified "
                f"across {corr_data['node_count']} forensic entities."
            )
        }), 200

    except Exception as e:
        db.session.rollback()
        current_app.logger.exception(f"Error executing correlation: {e}")
        try:
            from app.utils.helpers import log_audit
            log_audit(
                action='correlation_failed',
                event_category='evidence_correlation',
                target_type='investigation',
                target_id=actual_inv_id if 'actual_inv_id' in locals() else None,
                investigation_id=actual_inv_id if 'actual_inv_id' in locals() else None,
                status='FAILURE',
                details={'error': str(e)}
            )
        except Exception:
            pass
        return jsonify({
            'success': False,
            'data': None,
            'message': f"Correlation execution failed: {str(e)}",
            'code': 'CORRELATION_FAILED'
        }), 500


@correlation_bp.route('/results', methods=['GET'])
def get_correlation_results():
    try:
        inv_id_param = request.args.get('investigation_id')
        category_param = request.args.get('category')
        type_param = request.args.get('type') or request.args.get('relationship_type')

        actual_inv_id = None
        if inv_id_param:
            inv = _resolve_investigation(inv_id_param)
            if inv:
                actual_inv_id = inv.id
            else:
                actual_inv_id = inv_id_param

        query = CorrelationResult.query
        if actual_inv_id:
            query = query.filter_by(investigation_id=actual_inv_id)

        all_results = query.order_by(CorrelationResult.strength.desc()).all()
        results_dicts = [r.to_dict() for r in all_results]

        # Apply category filter in-memory or via SQL
        if category_param:
            results_dicts = [
                r for r in results_dicts
                if r.get('category') == category_param or r.get('correlation_type') == category_param
            ]

        if type_param:
            results_dicts = [
                r for r in results_dicts
                if r.get('relationship_type') == type_param
            ]

        # Retrieve nodes if investigation is specified
        nodes_list = []
        if actual_inv_id:
            db_nodes = NetworkNode.query.filter_by(investigation_id=actual_inv_id).all()
            nodes_list = [n.to_dict() for n in db_nodes]

        # Build edges from correlations
        edges_list = []
        for c in results_dicts:
            edges_list.append({
                'source': c.get('source') or c.get('source_entity'),
                'target': c.get('target') or c.get('target_entity'),
                'relationship_type': c.get('relationship_type'),
                'confidence': c.get('confidence'),
                'strength': c.get('strength'),
                'reason': c.get('reason') or c.get('explanation')
            })

        return jsonify({
            'success': True,
            'correlations': results_dicts,
            'items': results_dicts,
            'nodes': nodes_list,
            'edges': edges_list,
            'total': len(results_dicts),
            'data': {
                'correlations': results_dicts,
                'items': results_dicts,
                'nodes': nodes_list,
                'edges': edges_list,
                'total': len(results_dicts)
            },
            'message': f"{len(results_dicts)} correlation(s) retrieved"
        }), 200

    except Exception as e:
        current_app.logger.exception(f"Error fetching correlation results: {e}")
        return jsonify({
            'success': False,
            'data': None,
            'message': f"Failed to retrieve correlations: {str(e)}"
        }), 500


@correlation_bp.route('/summary', methods=['GET'])
def get_correlation_summary():
    try:
        inv_id_param = request.args.get('investigation_id')
        if not inv_id_param:
            return jsonify({
                'success': False,
                'data': None,
                'message': 'investigation_id query parameter is required'
            }), 400

        inv = _resolve_investigation(inv_id_param)
        if not inv:
            return jsonify({
                'success': False,
                'data': None,
                'message': f"Investigation '{inv_id_param}' not found"
            }), 404

        actual_inv_id = inv.id

        correlations = CorrelationResult.query.filter_by(investigation_id=actual_inv_id).all()
        corr_dicts = [c.to_dict() for c in correlations]
        nodes = NetworkNode.query.filter_by(investigation_id=actual_inv_id).all()

        category_counts = {
            'participant_correlation': 0,
            'temporal_correlation': 0,
            'evidence_correlation': 0,
            'classification_correlation': 0
        }

        participants_set = set()
        hub_participants = []

        for c in corr_dicts:
            cat = c.get('category') or c.get('correlation_type') or 'other'
            category_counts[cat] = category_counts.get(cat, 0) + 1

            for p in c.get('participants', []):
                participants_set.add(p)

            if c.get('relationship_type') == 'shared_participant_hub':
                hub_participants.append(c.get('source'))

        return jsonify({
            'success': True,
            'data': {
                'investigation_id': actual_inv_id,
                'total_correlations': len(correlations),
                'category_distribution': category_counts,
                'node_count': len(nodes),
                'edge_count': len(correlations),
                'unique_participants': sorted(list(participants_set)),
                'participant_count': len(participants_set),
                'hub_participants': sorted(list(set(hub_participants)))
            },
            'message': 'Correlation summary computed'
        }), 200

    except Exception as e:
        current_app.logger.exception(f"Error computing correlation summary: {e}")
        return jsonify({
            'success': False,
            'data': None,
            'message': f"Failed to compute correlation summary: {str(e)}"
        }), 500
