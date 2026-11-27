import uuid
import os
import json
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from app import db
from app.models.models import Evidence, ExtractedMessage, ExtractionJob, TimelineEvent, RecoveredArtifact, Investigation

extraction_bp = Blueprint('extraction', __name__, url_prefix='/api/extraction')


@extraction_bp.route('/start', methods=['POST'])
def start_extraction():
    try:
        data = request.get_json() or {}
        evidence_id = data.get('evidence_id')
        if not evidence_id:
            return jsonify({
                'success': False,
                'data': None,
                'message': 'evidence_id is required',
                'code': 'MISSING_EVIDENCE_ID'
            }), 400

        evidence = db.session.get(Evidence, evidence_id)
        if not evidence:
            return jsonify({
                'success': False,
                'data': None,
                'message': 'Evidence not found',
                'code': 'EVIDENCE_NOT_FOUND'
            }), 404

        if not evidence.file_path or not os.path.exists(evidence.file_path):
            return jsonify({
                'success': False,
                'data': None,
                'message': 'Evidence file missing on disk',
                'code': 'FILE_NOT_FOUND'
            }), 404

        job = ExtractionJob(
            id=str(uuid.uuid4()),
            evidence_id=evidence_id,
            job_type='extraction',
            status='running',
            progress=0,
            started_at=datetime.utcnow(),
            created_at=datetime.utcnow()
        )
        db.session.add(job)
        db.session.commit()

        # Audit log for extraction start
        from app.utils.helpers import log_audit
        log_audit(
            action='extraction_started',
            event_category='artifact_extraction',
            target_type='evidence',
            target_id=evidence_id,
            investigation_id=evidence.investigation_id,
            source_evidence_id=evidence_id,
            details={'filename': evidence.filename, 'platform': evidence.source_platform}
        )

        from app.forensic.artifact_extractor import ArtifactExtractor
        extractor = ArtifactExtractor()

        try:
            ext_res = extractor.extract_artifacts(evidence_id, db.session)
        except Exception as ext_err:
            db.session.rollback()
            current_app.logger.exception("ArtifactExtractor fatal exception for evidence %s: %s", evidence_id, ext_err)
            try:
                job.status = 'failed'
                job.completed_at = datetime.utcnow()
                job.result_summary = json.dumps({'error': str(ext_err)})
                db.session.commit()
            except Exception:
                db.session.rollback()

            return jsonify({
                'success': False,
                'data': None,
                'status': 'error',
                'message': f"Extraction error: {str(ext_err)}",
                'code': 'EXTRACTION_ERROR'
            }), 500

        status = ext_res.get('status')
        details = ext_res.get('details', {})
        total_msgs = ext_res.get('messages_extracted', 0)
        new_msgs = ext_res.get('new_messages_extracted', total_msgs)
        file_type = ext_res.get('file_type', 'unknown')

        # Format unsupported
        if status == 'unsupported':
            job.status = 'failed'
            job.completed_at = datetime.utcnow()
            job.result_summary = json.dumps(details)
            db.session.commit()
            return jsonify({
                'success': False,
                'data': None,
                'status': 'unsupported',
                'message': details.get('reason') or f"Unsupported file format for messaging extraction ({file_type})",
                'code': 'UNSUPPORTED_FORMAT'
            }), 400

        # Processing or decode error
        if status == 'error':
            job.status = 'failed'
            job.completed_at = datetime.utcnow()
            job.result_summary = json.dumps(details)
            db.session.commit()
            return jsonify({
                'success': False,
                'data': None,
                'status': 'error',
                'message': details.get('error') or "Extraction encountered a processing error",
                'code': 'EXTRACTION_FAILED'
            }), 400

        # Completed path (including no_artifacts found)
        job.status = 'completed'
        job.progress = 100
        job.completed_at = datetime.utcnow()
        job.result_summary = json.dumps({
            'messages_extracted': total_msgs,
            'new_messages': new_msgs,
            'file_type': file_type
        })
        evidence.status = 'processed'
        evidence.processed_at = datetime.utcnow()
        db.session.commit()

        from app.utils.helpers import log_audit
        if new_msgs == 0 and total_msgs > 0:
            log_audit(
                action='extraction_duplicate_prevented',
                event_category='artifact_extraction',
                target_type='evidence',
                target_id=evidence_id,
                investigation_id=evidence.investigation_id,
                source_evidence_id=evidence_id,
                details={'total_messages': total_msgs, 'new_messages': 0, 'duplicates_skipped': total_msgs}
            )
        else:
            log_audit(
                action='extraction_completed',
                event_category='artifact_extraction',
                target_type='evidence',
                target_id=evidence_id,
                investigation_id=evidence.investigation_id,
                source_evidence_id=evidence_id,
                details={'total_messages': total_msgs, 'new_messages': new_msgs, 'file_type': file_type}
            )

        if total_msgs == 0:
            msg = 'Extraction scan completed. No messaging artifacts or records were detected in this evidence.'
        elif new_msgs == 0 and total_msgs > 0:
            msg = f'Extraction verified: {total_msgs} message(s) already present (0 duplicates created).'
        else:
            msg = f'Extraction complete — {total_msgs} message(s) extracted successfully.'

        current_app.logger.info(
            "Extraction completed for evidence %s: %d total, %d new",
            evidence_id, total_msgs, new_msgs
        )

        return jsonify({
            'success': True,
            'operation_completed': True,
            'status': 'completed',
            'data': {
                'job_id': job.id,
                'messages_extracted': total_msgs,
                'new_messages_extracted': new_msgs,
                'platform': evidence.source_platform or file_type,
                'file_type': file_type
            },
            'messages_extracted': total_msgs,
            'message': msg
        }), 200

    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Unexpected error in start_extraction: %s", e)
        try:
            from app.utils.helpers import log_audit
            log_audit(
                action='extraction_failed',
                event_category='artifact_extraction',
                target_type='evidence',
                target_id=evidence_id if 'evidence_id' in locals() else None,
                investigation_id=evidence.investigation_id if ('evidence' in locals() and evidence) else None,
                source_evidence_id=evidence_id if 'evidence_id' in locals() else None,
                status='FAILURE',
                details={'error': str(e)}
            )
        except Exception:
            pass
        return jsonify({
            'success': False,
            'data': None,
            'message': f"Unexpected extraction error: {str(e)}",
            'code': 'INTERNAL_ERROR'
        }), 500


@extraction_bp.route('/results', methods=['GET'])
def get_extraction_results():
    try:
        evidence_id = request.args.get('evidence_id')
        investigation_id = request.args.get('investigation_id')
        page = int(request.args.get('page', 1))
        per_page = int(request.args.get('per_page', 200))

        query = ExtractedMessage.query
        if evidence_id:
            query = query.filter(ExtractedMessage.evidence_id == evidence_id)
        elif investigation_id:
            query = query.join(Evidence, ExtractedMessage.evidence_id == Evidence.id).outerjoin(
                Investigation, Evidence.investigation_id == Investigation.id
            ).filter(
                (Evidence.investigation_id == investigation_id) |
                (Investigation.case_number == investigation_id) |
                (Investigation.id == investigation_id)
            )

        paginated = query.order_by(ExtractedMessage.timestamp.asc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        msg_list = [m.to_dict() for m in paginated.items]

        art_query = RecoveredArtifact.query
        if evidence_id:
            art_query = art_query.filter(RecoveredArtifact.evidence_id == evidence_id)
        elif investigation_id:
            art_query = art_query.join(Evidence, RecoveredArtifact.evidence_id == Evidence.id).outerjoin(
                Investigation, Evidence.investigation_id == Investigation.id
            ).filter(
                (Evidence.investigation_id == investigation_id) |
                (Investigation.case_number == investigation_id) |
                (Investigation.id == investigation_id)
            )
        art_list = [a.to_dict() for a in art_query.all()]

        return jsonify({
            'success': True,
            'messages': msg_list,
            'artifacts': art_list,
            'data': {
                'messages': msg_list,
                'artifacts': art_list,
                'total': paginated.total,
                'page': page,
                'per_page': per_page,
                'pages': paginated.pages
            },
            'message': f'{paginated.total} message(s) retrieved'
        }), 200
    except Exception as e:
        current_app.logger.exception("Error in get_extraction_results: %s", e)
        return jsonify({
            'success': False,
            'data': None,
            'message': f"Failed to retrieve extraction results: {str(e)}"
        }), 500
