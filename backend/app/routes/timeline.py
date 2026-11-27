import uuid
import json
from datetime import datetime, date, time
from flask import Blueprint, request, jsonify
from app import db
from app.models.models import TimelineEvent, Investigation, Evidence

timeline_bp = Blueprint('timeline', __name__, url_prefix='/api/timeline')

CATEGORY_TAXONOMY = {
    'evidence_management': [
        'investigation_created',
        'evidence_uploaded',
        'evidence_registered',
        'sha256_verified',
        'upload',
        'evidence_ingested'
    ],
    'file_recovery': [
        'file_recovery',
        'recovery_started',
        'recovery_completed',
        'candidate_detected',
        'sqlite_table_recovered',
        'recovery'
    ],
    'artifact_extraction': [
        'artifact_extraction',
        'artifact_extraction_completed',
        'message_extracted',
        'communication',
        'extraction'
    ],
    'ai_classification': [
        'ai_classification',
        'ai_classification_completed',
        'classification'
    ],
    'evidence_correlation': [
        'evidence_correlation',
        'correlation_completed',
        'correlation'
    ],
    'analyst_activity': [
        'analyst_note',
        'case_reviewed',
        'analyst_activity',
        'note'
    ]
}


def _parse_filter_date(val: str, is_end: bool = False):
    """Safely parse ISO datetime string or YYYY-MM-DD date."""
    if not val:
        return None
    val = val.strip()
    try:
        # Try full ISO datetime
        dt = datetime.fromisoformat(val.replace('Z', '+00:00'))
        if dt.tzinfo:
            dt = dt.replace(tzinfo=None)
        return dt
    except Exception:
        pass

    try:
        # Try YYYY-MM-DD
        d = datetime.strptime(val[:10], '%Y-%m-%d').date()
        if is_end:
            return datetime.combine(d, time.max)
        return datetime.combine(d, time.min)
    except Exception:
        return None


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


def _build_timeline_query(investigation_id=None):
    """Helper to build and filter timeline queries."""
    query = TimelineEvent.query

    actual_inv_id = _resolve_investigation_id(investigation_id)
    if actual_inv_id:
        query = query.filter_by(investigation_id=actual_inv_id)

    # Event Type
    event_type = request.args.get('event_type')
    if event_type:
        query = query.filter_by(event_type=event_type)

    # Category / Event Category
    cat = (request.args.get('category') or request.args.get('event_category') or '').strip().lower()
    if cat and cat != 'all':
        matching_types = CATEGORY_TAXONOMY.get(cat, [])
        query = query.filter(
            db.or_(
                TimelineEvent.event_type.in_(matching_types),
                TimelineEvent.metadata_json.like(f'%"category": "{cat}"%')
            )
        )

    # Evidence ID
    evidence_id = request.args.get('evidence_id') or request.args.get('source_evidence_id')
    if evidence_id:
        query = query.filter_by(source_evidence_id=evidence_id)

    # Actor
    actor = request.args.get('actor')
    if actor:
        query = query.filter(TimelineEvent.actor.ilike(f'%{actor.strip()}%'))

    # Platform
    platform = request.args.get('platform')
    if platform and platform.lower() != 'all':
        query = query.filter(TimelineEvent.platform.ilike(f'%{platform.strip()}%'))

    # Search Query
    search = request.args.get('search') or request.args.get('q')
    if search and search.strip():
        term = f'%{search.strip()}%'
        query = query.filter(
            db.or_(
                TimelineEvent.event_description.ilike(term),
                TimelineEvent.actor.ilike(term),
                TimelineEvent.target.ilike(term),
                TimelineEvent.platform.ilike(term),
                TimelineEvent.metadata_json.ilike(term)
            )
        )

    # Date range filters
    start_date_str = request.args.get('start_date') or request.args.get('start')
    if start_date_str:
        start_dt = _parse_filter_date(start_date_str, is_end=False)
        if start_dt:
            query = query.filter(TimelineEvent.timestamp >= start_dt)

    end_date_str = request.args.get('end_date') or request.args.get('end')
    if end_date_str:
        end_dt = _parse_filter_date(end_date_str, is_end=True)
        if end_dt:
            query = query.filter(TimelineEvent.timestamp <= end_dt)

    return query, actual_inv_id


@timeline_bp.route('/', methods=['GET'])
def get_timeline():
    try:
        inv_param = request.args.get('investigation_id')
        query, actual_inv_id = _build_timeline_query(inv_param)

        # Sorting
        sort_dir = (request.args.get('sort') or 'asc').lower()
        if sort_dir == 'desc':
            query = query.order_by(TimelineEvent.timestamp.desc(), TimelineEvent.created_at.desc())
        else:
            query = query.order_by(TimelineEvent.timestamp.asc(), TimelineEvent.created_at.asc())

        # Pagination
        page = max(1, int(request.args.get('page', 1)))
        per_page = min(500, max(1, int(request.args.get('per_page', 100))))

        paginated = query.paginate(page=page, per_page=per_page, error_out=False)
        event_list = [e.to_dict() for e in paginated.items]

        # Category Breakdown computation across full investigation
        cat_counts = {c: 0 for c in CATEGORY_TAXONOMY.keys()}
        base_inv_query = TimelineEvent.query
        if actual_inv_id:
            base_inv_query = base_inv_query.filter_by(investigation_id=actual_inv_id)
        all_inv_events = base_inv_query.all()

        for ev in all_inv_events:
            c = ev.category
            cat_counts[c] = cat_counts.get(c, 0) + 1

        earliest = all_inv_events[0].timestamp.isoformat() if all_inv_events else None
        latest = all_inv_events[-1].timestamp.isoformat() if all_inv_events else None

        return jsonify({
            'success': True,
            'events': event_list,
            'timeline_events': event_list,
            'data': {
                'events': event_list,
                'timeline_events': event_list,
                'total': paginated.total,
                'page': page,
                'per_page': per_page,
                'pages': paginated.pages,
                'categories': cat_counts
            },
            'summary': {
                'total_events': paginated.total,
                'investigation_total_events': len(all_inv_events),
                'earliest_timestamp': earliest,
                'latest_timestamp': latest,
                'category_counts': cat_counts
            },
            'message': f'{paginated.total} timeline event(s) found'
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@timeline_bp.route('/<string:investigation_id>', methods=['GET'])
def get_timeline_by_investigation(investigation_id):
    try:
        query, actual_inv_id = _build_timeline_query(investigation_id)

        # Sorting
        sort_dir = (request.args.get('sort') or 'asc').lower()
        if sort_dir == 'desc':
            query = query.order_by(TimelineEvent.timestamp.desc(), TimelineEvent.created_at.desc())
        else:
            query = query.order_by(TimelineEvent.timestamp.asc(), TimelineEvent.created_at.asc())

        # Pagination
        page = max(1, int(request.args.get('page', 1)))
        per_page = min(500, max(1, int(request.args.get('per_page', 100))))

        paginated = query.paginate(page=page, per_page=per_page, error_out=False)
        event_list = [e.to_dict() for e in paginated.items]

        # Category Breakdown computation across this investigation
        cat_counts = {c: 0 for c in CATEGORY_TAXONOMY.keys()}
        base_inv_query = TimelineEvent.query.filter_by(investigation_id=actual_inv_id)
        all_inv_events = base_inv_query.all()

        for ev in all_inv_events:
            c = ev.category
            cat_counts[c] = cat_counts.get(c, 0) + 1

        earliest = all_inv_events[0].timestamp.isoformat() if all_inv_events else None
        latest = all_inv_events[-1].timestamp.isoformat() if all_inv_events else None

        return jsonify({
            'success': True,
            'events': event_list,
            'timeline_events': event_list,
            'data': {
                'events': event_list,
                'timeline_events': event_list,
                'total': paginated.total,
                'page': page,
                'per_page': per_page,
                'pages': paginated.pages,
                'categories': cat_counts
            },
            'summary': {
                'total_events': paginated.total,
                'investigation_total_events': len(all_inv_events),
                'earliest_timestamp': earliest,
                'latest_timestamp': latest,
                'category_counts': cat_counts
            },
            'message': f'{paginated.total} timeline event(s) found'
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@timeline_bp.route('/', methods=['POST'])
def create_timeline_event():
    """Create a manual analyst timeline event or review note."""
    try:
        data = request.get_json() or {}
        inv_id_or_case = data.get('investigation_id')
        if not inv_id_or_case:
            return jsonify({'success': False, 'data': None, 'message': 'investigation_id is required'}), 400

        actual_inv_id = _resolve_investigation_id(inv_id_or_case)
        inv = Investigation.query.get(actual_inv_id)
        if not inv:
            return jsonify({'success': False, 'data': None, 'message': f'Investigation {inv_id_or_case} not found'}), 404

        description = data.get('event_description') or data.get('description') or data.get('note')
        if not description:
            return jsonify({'success': False, 'data': None, 'message': 'event_description is required'}), 400

        event_type = data.get('event_type') or 'analyst_note'
        category = data.get('category') or data.get('event_category') or 'analyst_activity'
        actor = data.get('actor') or 'investigator'
        target = data.get('target') or inv.name
        platform = data.get('platform') or 'analyst_console'
        source_evidence_id = data.get('source_evidence_id') or data.get('evidence_id')
        status = data.get('status') or 'info'

        raw_ts = data.get('timestamp')
        if raw_ts:
            ts = _parse_filter_date(raw_ts) or datetime.utcnow()
        else:
            ts = datetime.utcnow()

        meta = data.get('metadata') or {}
        if not isinstance(meta, dict):
            meta = {'raw': str(meta)}
        meta.setdefault('category', category)
        meta.setdefault('title', data.get('title') or event_type.replace('_', ' ').title())
        meta.setdefault('status', status)
        if source_evidence_id:
            meta.setdefault('evidence_id', source_evidence_id)

        event = TimelineEvent(
            id=str(uuid.uuid4()),
            investigation_id=actual_inv_id,
            event_type=event_type,
            event_description=description,
            actor=actor,
            target=target,
            platform=platform,
            source_evidence_id=source_evidence_id,
            timestamp=ts,
            metadata_json=json.dumps(meta),
            created_at=datetime.utcnow()
        )
        db.session.add(event)
        db.session.commit()

        from app.utils.helpers import log_audit
        log_audit(
            action='timeline_note_created' if event_type == 'analyst_note' else 'timeline_event_created',
            event_category='investigation_timeline',
            actor=actor,
            target_type='timeline_event',
            target_id=event.id,
            investigation_id=actual_inv_id,
            source_evidence_id=source_evidence_id,
            details={'event_type': event_type, 'description': description}
        )

        return jsonify({
            'success': True,
            'data': event.to_dict(),
            'event': event.to_dict(),
            'message': 'Timeline event created successfully'
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500
