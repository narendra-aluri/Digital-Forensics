import uuid
import json
from datetime import datetime
from flask import Blueprint, request, jsonify
from app import db
from app.models.models import Investigation, TimelineEvent
from app.utils.helpers import generate_investigation_id, log_audit

investigations_bp = Blueprint('investigations', __name__, url_prefix='/api/investigations')


@investigations_bp.route('/', methods=['POST'])
def create_investigation():
    try:
        data = request.get_json()
        if not data or not data.get('name'):
            return jsonify({'success': False, 'data': None, 'message': 'Investigation name is required'}), 400

        case_num = data.get('case_number') or data.get('investigation_id') or generate_investigation_id()
        investigator_name = data.get('investigator') or 'Investigator'

        investigation = Investigation(
            id=str(uuid.uuid4()),
            name=data['name'],
            case_number=case_num,
            description=data.get('description', ''),
            investigator=investigator_name,
            status=data.get('status', 'active'),
            priority=data.get('priority', 'medium'),
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.session.add(investigation)
        db.session.commit()

        log_audit(
            action='create_investigation',
            actor=investigator_name,
            target_type='investigation',
            target_id=investigation.id,
            investigation_id=investigation.id,
            details={'name': investigation.name, 'case_number': investigation.case_number}
        )

        # Idempotent timeline event for investigation creation
        existing_tl = TimelineEvent.query.filter_by(
            investigation_id=investigation.id,
            event_type='investigation_created'
        ).first()
        if not existing_tl:
            tl = TimelineEvent(
                id=str(uuid.uuid4()),
                investigation_id=investigation.id,
                event_type='investigation_created',
                event_description=f"Investigation '{investigation.name}' ({investigation.case_number}) initiated by {investigator_name}.",
                actor=investigator_name,
                target=investigation.name,
                platform='case_management',
                source_evidence_id=None,
                timestamp=investigation.created_at or datetime.utcnow(),
                metadata_json=json.dumps({
                    'category': 'evidence_management',
                    'title': 'Investigation Created',
                    'case_number': investigation.case_number,
                    'priority': investigation.priority,
                    'status': 'success'
                })
            )
            db.session.add(tl)
            db.session.commit()

        return jsonify({
            'success': True,
            'data': investigation.to_dict(),
            'investigation': investigation.to_dict(),
            'message': 'Investigation created successfully'
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@investigations_bp.route('/', methods=['GET'])
def list_investigations():
    try:
        status_filter = request.args.get('status')
        priority_filter = request.args.get('priority')
        query = Investigation.query
        if status_filter:
            query = query.filter_by(status=status_filter)
        if priority_filter:
            query = query.filter_by(priority=priority_filter)
        investigations = query.order_by(Investigation.created_at.desc()).all()
        return jsonify({
            'success': True,
            'data': [inv.to_dict() for inv in investigations],
            'investigations': [inv.to_dict() for inv in investigations],
            'message': f'{len(investigations)} investigation(s) found'
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@investigations_bp.route('/<string:investigation_id>', methods=['GET'])
def get_investigation(investigation_id):
    try:
        investigation = Investigation.query.get(investigation_id)
        if not investigation:
            return jsonify({'success': False, 'data': None, 'message': 'Investigation not found'}), 404

        log_audit(
            action='investigation_accessed',
            event_category='investigation',
            target_type='investigation',
            target_id=investigation.id,
            investigation_id=investigation.id,
            details={'case_number': investigation.case_number, 'name': investigation.name}
        )

        return jsonify({'success': True, 'data': investigation.to_dict(), 'message': 'OK'}), 200
    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@investigations_bp.route('/<string:investigation_id>', methods=['PUT'])
def update_investigation(investigation_id):
    try:
        investigation = Investigation.query.get(investigation_id)
        if not investigation:
            return jsonify({'success': False, 'data': None, 'message': 'Investigation not found'}), 404
        data = request.get_json() or {}
        old_status = investigation.status
        for field in ['name', 'description', 'investigator', 'status', 'priority']:
            if field in data:
                setattr(investigation, field, data[field])
        investigation.updated_at = datetime.utcnow()
        if data.get('status') == 'completed' and not investigation.closed_at:
            investigation.closed_at = datetime.utcnow()
        db.session.commit()

        # Audit logging
        if 'status' in data and data['status'] != old_status:
            log_audit(
                action='investigation_status_changed',
                event_category='investigation',
                target_type='investigation',
                target_id=investigation.id,
                investigation_id=investigation.id,
                details={'old_status': old_status, 'new_status': investigation.status}
            )
        else:
            log_audit(
                action='investigation_updated',
                event_category='investigation',
                target_type='investigation',
                target_id=investigation.id,
                investigation_id=investigation.id,
                details={'updated_fields': list(data.keys())}
            )

        return jsonify({'success': True, 'data': investigation.to_dict(), 'message': 'Updated successfully'}), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@investigations_bp.route('/demo', methods=['POST'])
def load_demo_investigation():
    try:
        from app.services.demo_data import DemoDataService
        service = DemoDataService()
        result = service.create_demo_investigation(db.session)
        return jsonify({'success': True, 'data': result, 'message': 'Demo investigation loaded successfully'}), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500
