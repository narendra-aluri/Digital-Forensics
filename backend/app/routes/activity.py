from collections import defaultdict
from flask import Blueprint, request, jsonify
from app.models.models import ActivityPattern, ActivityFinding, ExtractedMessage, Evidence

activity_bp = Blueprint('activity', __name__, url_prefix='/api/activity')


@activity_bp.route('/', methods=['GET'])
def get_activity():
    try:
        investigation_id = request.args.get('investigation_id')
        entity = request.args.get('entity')

        # Return persisted findings if available
        findings_query = ActivityFinding.query
        if investigation_id:
            findings_query = findings_query.filter_by(investigation_id=investigation_id)
        findings = [f.to_dict() for f in findings_query.all()]

        # Return persisted patterns if available
        query = ActivityPattern.query
        if investigation_id:
            query = query.filter_by(investigation_id=investigation_id)
        if entity:
            query = query.filter(ActivityPattern.entity.ilike(f'%{entity}%'))

        patterns = query.order_by(ActivityPattern.anomaly_score.desc()).all()

        # If no patterns stored yet, compute on the fly from messages
        if not patterns and investigation_id:
            evidence_ids = [e.id for e in Evidence.query.filter_by(investigation_id=investigation_id).all()]
            messages = ExtractedMessage.query.filter(
                ExtractedMessage.evidence_id.in_(evidence_ids),
                ExtractedMessage.timestamp.isnot(None)
            ).all()

            hourly = defaultdict(lambda: defaultdict(int))
            for msg in messages:
                key = (msg.sender, msg.timestamp.hour, msg.timestamp.weekday())
                hourly[msg.sender][key] += 1

            on_the_fly = []
            for actor, buckets in hourly.items():
                for (_, hour, dow), count in buckets.items():
                    on_the_fly.append({
                        'entity': actor,
                        'hour_of_day': hour,
                        'day_of_week': dow,
                        'message_count': count,
                        'anomaly_score': 0.0,
                        'is_anomalous': False
                    })

            return jsonify({
                'success': True,
                'findings': findings,
                'patterns': on_the_fly,
                'data': {'patterns': on_the_fly, 'findings': findings, 'computed_live': True},
                'message': f'{len(on_the_fly)} activity bucket(s), {len(findings)} finding(s)'
            }), 200

        pattern_dicts = [p.to_dict() for p in patterns]
        return jsonify({
            'success': True,
            'findings': findings,
            'patterns': pattern_dicts,
            'data': {'patterns': pattern_dicts, 'findings': findings, 'computed_live': False},
            'message': f'{len(patterns)} pattern(s), {len(findings)} finding(s) found'
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500
