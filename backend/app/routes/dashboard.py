from flask import Blueprint, request, jsonify
from app import db
from app.models.models import (Investigation, Evidence, ExtractedMessage, Classification,
                                RecoveredArtifact, TimelineEvent, AuditLog, ExtractionJob, ActivityFinding)

dashboard_bp = Blueprint('dashboard', __name__, url_prefix='/api/dashboard')


@dashboard_bp.route('/summary', methods=['GET'])
def get_summary():
    try:
        investigation_id = request.args.get('investigation_id')

        # Global counts
        total_investigations = Investigation.query.count()
        active_investigations = Investigation.query.filter_by(status='active').count()

        if investigation_id:
            evidence_items = Evidence.query.filter_by(investigation_id=investigation_id).all()
            evidence_ids = [e.id for e in evidence_items]
            total_evidence = len(evidence_items)
            total_messages = ExtractedMessage.query.filter(ExtractedMessage.evidence_id.in_(evidence_ids)).count() if evidence_ids else 0
            total_recovered = RecoveredArtifact.query.filter(RecoveredArtifact.evidence_id.in_(evidence_ids)).count() if evidence_ids else 0
            total_classifications = Classification.query.join(ExtractedMessage).filter(ExtractedMessage.evidence_id.in_(evidence_ids)).count() if evidence_ids else 0
            total_findings = ActivityFinding.query.filter_by(investigation_id=investigation_id).count()

            # Label distribution for selected investigation
            label_rows = db.session.query(
                Classification.label, db.func.count(Classification.id)
            ).join(ExtractedMessage).filter(
                ExtractedMessage.evidence_id.in_(evidence_ids)
            ).group_by(Classification.label).all() if evidence_ids else []

            # File type distribution for selected investigation
            file_type_rows = db.session.query(
                Evidence.file_type, db.func.count(Evidence.id)
            ).filter(Evidence.investigation_id == investigation_id).group_by(Evidence.file_type).all()

            # Priority distribution
            priority_rows = db.session.query(
                ActivityFinding.priority, db.func.count(ActivityFinding.id)
            ).filter(ActivityFinding.investigation_id == investigation_id).group_by(ActivityFinding.priority).all()

            # Timeline events for selected investigation
            timeline_events = TimelineEvent.query.filter_by(investigation_id=investigation_id).order_by(TimelineEvent.timestamp.asc()).all()
        else:
            total_evidence = Evidence.query.count()
            total_messages = ExtractedMessage.query.count()
            total_recovered = RecoveredArtifact.query.count()
            total_classifications = Classification.query.count()
            total_findings = ActivityFinding.query.count()

            label_rows = db.session.query(
                Classification.label, db.func.count(Classification.id)
            ).group_by(Classification.label).all()

            file_type_rows = db.session.query(
                Evidence.file_type, db.func.count(Evidence.id)
            ).group_by(Evidence.file_type).all()

            priority_rows = db.session.query(
                ActivityFinding.priority, db.func.count(ActivityFinding.id)
            ).group_by(ActivityFinding.priority).all()

            timeline_events = TimelineEvent.query.order_by(TimelineEvent.timestamp.asc()).limit(100).all()

        # Real label distribution
        label_distribution = {}
        for label, count in label_rows:
            label_distribution[label] = count

        category_distribution = [
            {'name': label.capitalize() if label else 'Unknown', 'value': count}
            for label, count in label_distribution.items()
        ]

        # Real file type distribution
        file_type_distribution = [
            {'name': (ft or 'Binary').upper(), 'count': count}
            for ft, count in file_type_rows
        ]

        # Real priority distribution
        priority_distribution = [
            {'name': (p or 'Medium').capitalize(), 'value': count}
            for p, count in priority_rows
        ]

        # Real timeline activity trend (grouped by date)
        from collections import defaultdict
        date_counts = defaultdict(int)
        for ev in timeline_events:
            if ev.timestamp:
                d_str = ev.timestamp.strftime('%Y-%m-%d')
                date_counts[d_str] += 1

        timeline_trend = [
            {'date': d, 'events': count}
            for d, count in sorted(date_counts.items())
        ]

        # Unified summary dictionary with real numbers only
        summary = {
            'total_investigations': total_investigations,
            'active_investigations': active_investigations,
            'total_evidence_files': total_evidence,
            'total_evidence': total_evidence,
            'recovered_files': total_recovered,
            'total_recovered_artifacts': total_recovered,
            'classified_artifacts': total_classifications,
            'total_classifications': total_classifications,
            'extracted_messages': total_messages,
            'total_messages': total_messages,
            'activity_findings': total_findings,
            'threat_count': label_distribution.get('threat', 0)
        }

        inv_data = None
        if investigation_id:
            inv = Investigation.query.get(investigation_id)
            if inv:
                inv_data = {
                    'investigation': inv.to_dict(),
                    'evidence_count': total_evidence,
                    'message_count': total_messages,
                    'threat_count': label_distribution.get('threat', 0)
                }

        recent_jobs_query = ExtractionJob.query
        if investigation_id and evidence_ids:
            recent_jobs_query = recent_jobs_query.filter(ExtractionJob.evidence_id.in_(evidence_ids))
        recent_jobs = recent_jobs_query.order_by(ExtractionJob.created_at.desc()).limit(10).all()

        return jsonify({
            'success': True,
            'summary': summary,
            'category_distribution': category_distribution,
            'file_type_distribution': file_type_distribution,
            'timeline_trend': timeline_trend,
            'priority_distribution': priority_distribution,
            'data': {
                'summary': summary,
                'global': summary,
                'category_distribution': category_distribution,
                'file_type_distribution': file_type_distribution,
                'timeline_trend': timeline_trend,
                'priority_distribution': priority_distribution,
                'investigation': inv_data,
                'recent_jobs': [j.to_dict() for j in recent_jobs]
            },
            'message': 'Dashboard summary retrieved'
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500
