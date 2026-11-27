from datetime import datetime
from flask import Blueprint, request, jsonify, g
from app.models.models import AuditLog
from app.utils.auth import auth_required
from app.services.audit_service import AuditService, canonical_audit_dict, compute_audit_hash

audit_bp = Blueprint('audit', __name__, url_prefix='/api/audit')


@audit_bp.route('/', methods=['GET'])
@auth_required
def get_audit_logs():
    """
    Retrieve paginated audit logs with multi-attribute filtering.
    Restricted to authenticated investigators.
    """
    try:
        investigation_id = request.args.get('investigation_id')
        action_filter = request.args.get('action')
        actor_filter = request.args.get('actor')
        category_filter = request.args.get('category') or request.args.get('event_category')
        status_filter = request.args.get('status')
        search_query = request.args.get('search')
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 50))

        query = AuditLog.query

        if investigation_id:
            query = query.filter(AuditLog.investigation_id == investigation_id)

        if action_filter and action_filter.upper() != 'ALL':
            query = query.filter(AuditLog.action.ilike(f'%{action_filter}%'))

        if actor_filter:
            query = query.filter(
                (AuditLog.actor.ilike(f'%{actor_filter}%')) |
                (AuditLog.actor_username.ilike(f'%{actor_filter}%'))
            )

        if category_filter and category_filter.upper() != 'ALL':
            query = query.filter(AuditLog.event_category == category_filter)

        if status_filter and status_filter.upper() != 'ALL':
            query = query.filter(AuditLog.status == status_filter.upper())

        if search_query:
            pattern = f'%{search_query}%'
            query = query.filter(
                (AuditLog.action.ilike(pattern)) |
                (AuditLog.actor.ilike(pattern)) |
                (AuditLog.actor_username.ilike(pattern)) |
                (AuditLog.details.ilike(pattern)) |
                (AuditLog.target_id.ilike(pattern)) |
                (AuditLog.record_hash.ilike(pattern))
            )

        if date_from:
            try:
                dt_from = datetime.fromisoformat(date_from.replace('Z', ''))
                query = query.filter(AuditLog.timestamp >= dt_from)
            except ValueError:
                pass

        if date_to:
            try:
                dt_to = datetime.fromisoformat(date_to.replace('Z', ''))
                query = query.filter(AuditLog.timestamp <= dt_to)
            except ValueError:
                pass

        paginated = query.order_by(
            AuditLog.sequence_number.desc(),
            AuditLog.timestamp.desc()
        ).paginate(page=page, per_page=per_page, error_out=False)

        log_list = [log.to_dict() for log in paginated.items]

        return jsonify({
            'success': True,
            'logs': log_list,
            'audit_logs': log_list,
            'data': {
                'logs': log_list,
                'audit_logs': log_list,
                'total': paginated.total,
                'page': page,
                'per_page': per_page,
                'pages': paginated.pages
            },
            'message': f'{paginated.total} audit log(s) found'
        }), 200

    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@audit_bp.route('/summary', methods=['GET'])
@auth_required
def get_audit_summary():
    """
    Get aggregated audit log metrics and chain verification state.
    """
    try:
        inv_id = request.args.get('investigation_id')
        summary = AuditService.get_summary(investigation_id=inv_id)
        return jsonify(summary), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@audit_bp.route('/verify', methods=['GET'])
@auth_required
def verify_audit_chain():
    """
    Verify the cryptographic SHA-256 hash-chain integrity of the audit log.
    Strictly read-only.
    """
    try:
        inv_id = request.args.get('investigation_id')
        res = AuditService.verify_chain(investigation_id=inv_id)
        status_code = 200 if res['success'] or res['status'] == 'EMPTY' else 409
        return jsonify(res), status_code
    except Exception as e:
        return jsonify({
            'success': False,
            'status': 'ERROR',
            'message': str(e)
        }), 500


@audit_bp.route('/<string:audit_id>', methods=['GET'])
@auth_required
def get_audit_entry(audit_id):
    """
    Retrieve single audit record by UUID or sequence number with cryptographic verification.
    """
    try:
        entry = None
        if audit_id.isdigit():
            entry = AuditLog.query.filter_by(sequence_number=int(audit_id)).first()
        if not entry:
            entry = AuditLog.query.get(audit_id)

        if not entry:
            return jsonify({
                'success': False,
                'message': f'Audit log entry "{audit_id}" not found.'
            }), 404

        record_dict = entry.to_dict()
        canonical = canonical_audit_dict(record_dict)
        recalculated_hash = compute_audit_hash(canonical)
        is_hash_valid = (recalculated_hash == entry.record_hash)

        return jsonify({
            'success': True,
            'entry': record_dict,
            'audit_log': record_dict,
            'data': record_dict,
            'verification': {
                'recalculated_hash': recalculated_hash,
                'stored_hash': entry.record_hash,
                'previous_hash': entry.prev_hash,
                'is_valid': is_hash_valid,
                'hash_algorithm': entry.hash_algorithm or 'SHA-256'
            }
        }), 200

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500
