"""
ForensicAI — Professional Forensic Reports Blueprint
Supports 7 report types, investigation readiness preview, PDF compilation,
SHA-256 integrity verification, and tamper-evident audit logging.
"""
import os
import uuid
import hashlib
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app, send_file, g

from app import db
from app.models.models import (
    Investigation, Evidence, ExtractedMessage, Classification,
    ForensicReport, RecoveredArtifact, CorrelationResult, TimelineEvent
)
from app.utils.auth import auth_required
from app.services.audit_service import AuditService
from app.reports.pdf_generator import ForensicReportGenerator

reports_bp = Blueprint('reports', __name__, url_prefix='/api/reports')


def get_reports_dir() -> str:
    """Ensure report directory exists and return absolute path."""
    processed = current_app.config.get('PROCESSED_FOLDER', 'processed')
    reports_dir = os.path.join(processed, 'reports')
    os.makedirs(reports_dir, exist_ok=True)
    return reports_dir


# ---------------------------------------------------------------------------
# 1. Investigation Selection & Readiness Endpoints
# ---------------------------------------------------------------------------

@reports_bp.route('/investigations', methods=['GET'])
@auth_required
def list_reportable_investigations():
    """
    List all available investigations with evidentiary counts and report readiness.
    Scoped to authenticated investigator access.
    """
    try:
        investigations = Investigation.query.order_by(Investigation.created_at.desc()).all()
        result = []
        for inv in investigations:
            ev_count = Evidence.query.filter_by(investigation_id=inv.id).count()
            ev_ids = [e.id for e in Evidence.query.filter_by(investigation_id=inv.id).all()]
            msg_count = ExtractedMessage.query.filter(ExtractedMessage.evidence_id.in_(ev_ids)).count() if ev_ids else 0
            rec_count = RecoveredArtifact.query.filter(RecoveredArtifact.evidence_id.in_(ev_ids)).count() if ev_ids else 0
            clf_count = Classification.query.join(ExtractedMessage).filter(ExtractedMessage.evidence_id.in_(ev_ids)).count() if ev_ids else 0
            cor_count = CorrelationResult.query.filter_by(investigation_id=inv.id).count()
            tl_count = TimelineEvent.query.filter_by(investigation_id=inv.id).count()
            rep_count = ForensicReport.query.filter_by(investigation_id=inv.id).count()

            result.append({
                'id': inv.id,
                'name': inv.name,
                'case_number': inv.case_number,
                'status': inv.status,
                'priority': inv.priority,
                'created_at': inv.created_at.isoformat() if inv.created_at else None,
                'investigator': inv.investigator,
                'counts': {
                    'evidence': ev_count,
                    'messages': msg_count,
                    'recovered': rec_count,
                    'classifications': clf_count,
                    'correlations': cor_count,
                    'timeline_events': tl_count,
                    'reports': rep_count,
                },
                'ready_for_report': (ev_count > 0 or msg_count > 0 or tl_count > 0)
            })

        return jsonify({
            'success': True,
            'investigations': result,
            'count': len(result)
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@reports_bp.route('/preview/<string:investigation_id>', methods=['GET'])
@auth_required
def preview_report(investigation_id: str):
    """
    Preview evidentiary availability and metadata for the selected investigation.
    Ensures data strictly belongs to this investigation.
    """
    try:
        inv = Investigation.query.get(investigation_id)
        if not inv:
            return jsonify({'success': False, 'message': 'Investigation not found.'}), 404

        report_type = request.args.get('report_type', 'complete')

        evidence_items = Evidence.query.filter_by(investigation_id=inv.id).all()
        ev_ids = [e.id for e in evidence_items]

        msg_count = ExtractedMessage.query.filter(ExtractedMessage.evidence_id.in_(ev_ids)).count() if ev_ids else 0
        rec_count = RecoveredArtifact.query.filter(RecoveredArtifact.evidence_id.in_(ev_ids)).count() if ev_ids else 0
        clf_count = Classification.query.join(ExtractedMessage).filter(ExtractedMessage.evidence_id.in_(ev_ids)).count() if ev_ids else 0
        cor_count = CorrelationResult.query.filter_by(investigation_id=inv.id).count()
        tl_count = TimelineEvent.query.filter_by(investigation_id=inv.id).count()

        return jsonify({
            'success': True,
            'investigation': inv.to_dict(),
            'report_type': report_type,
            'readiness': {
                'evidence_count': len(evidence_items),
                'verified_evidence_count': sum(1 for e in evidence_items if e.integrity_verified),
                'extracted_messages_count': msg_count,
                'recovered_candidates_count': rec_count,
                'classifications_count': clf_count,
                'correlations_count': cor_count,
                'timeline_events_count': tl_count,
            }
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# ---------------------------------------------------------------------------
# 2. Report Generation Endpoint
# ---------------------------------------------------------------------------

@reports_bp.route('/generate', methods=['POST'])
@auth_required
def generate_report():
    """
    Generate a formal digital forensics PDF report.
    Computes and stores SHA-256 digest, writes PDF file, and logs audit record.
    """
    try:
        data = request.get_json() or {}
        investigation_id = data.get('investigation_id')
        report_type = data.get('report_type', 'complete')
        timezone = data.get('timezone', 'UTC')

        if not investigation_id:
            return jsonify({'success': False, 'message': 'investigation_id is required.'}), 400

        investigation = Investigation.query.get(investigation_id)
        if not investigation:
            return jsonify({'success': False, 'message': 'Investigation not found.'}), 404

        actor_user = getattr(g, 'current_user', None)
        actor_name = actor_user.username if actor_user else 'investigator'

        AuditService.log_audit(
            action='report_generation_started',
            event_category='report_generation',
            actor=actor_name,
            target_type='investigation',
            target_id=investigation_id,
            investigation_id=investigation_id,
            status='INFO',
            details={'report_type': report_type, 'case_number': investigation.case_number}
        )

        # Generate PDF bytes via ForensicReportGenerator
        generator = ForensicReportGenerator()
        pdf_bytes = generator.generate_report(
            investigation_id=investigation_id,
            db_session=db.session,
            report_type=report_type,
            timezone=timezone
        )

        # Compute SHA-256 hash of the generated PDF bytes
        pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()
        file_size = len(pdf_bytes)

        # Save to reports directory
        reports_dir = get_reports_dir()
        timestamp_str = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        report_filename = f"Forensic_Report_{investigation.case_number or investigation_id[:8]}_{report_type}_{timestamp_str}.pdf"
        report_path = os.path.join(reports_dir, report_filename)

        with open(report_path, 'wb') as f:
            f.write(pdf_bytes)

        # Write detached .sha256 sidecar file
        sidecar_path = report_path + '.sha256'
        try:
            with open(sidecar_path, 'w', encoding='utf-8') as sf:
                sf.write(f"{pdf_hash}  {report_filename}\n")
        except Exception as se:
            current_app.logger.warning(f"Failed to write sidecar .sha256 file: {se}")

        # Persist ForensicReport record
        report_title = generator.REPORT_TITLES.get(report_type, 'Forensic Report')
        report_record = ForensicReport(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            report_type=report_type,
            report_path=report_path,
            report_title=f"{report_title} — {investigation.case_number}",
            filename=report_filename,
            file_size=file_size,
            sha256_hash=pdf_hash,
            status='completed',
            generated_by=actor_name,
            summary=f"{report_title} compiled successfully with {file_size} bytes.",
            generated_at=datetime.utcnow()
        )
        db.session.add(report_record)
        db.session.commit()

        # Log completion audit event
        AuditService.log_audit(
            action='report_generated',
            event_category='report_generation',
            actor=actor_name,
            target_type='report',
            target_id=report_record.id,
            investigation_id=investigation_id,
            status='SUCCESS',
            details={
                'report_id': report_record.id,
                'filename': report_filename,
                'report_type': report_type,
                'file_size': file_size,
                'sha256_hash': pdf_hash
            }
        )

        return jsonify({
            'success': True,
            'message': 'Forensic report compiled and verified successfully.',
            'report': report_record.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        actor_name = getattr(getattr(g, 'current_user', None), 'username', 'system')
        AuditService.log_audit(
            action='report_failed',
            event_category='report_generation',
            actor=actor_name,
            target_type='investigation',
            target_id=investigation_id if 'investigation_id' in locals() else None,
            investigation_id=investigation_id if 'investigation_id' in locals() else None,
            status='FAILURE',
            details={'error': str(e)}
        )
        return jsonify({'success': False, 'message': f'Report generation failed: {str(e)}'}), 500


# ---------------------------------------------------------------------------
# 3. Report Listing & History Endpoints
# ---------------------------------------------------------------------------

@reports_bp.route('/', methods=['GET'])
@reports_bp.route('/history/<string:investigation_id>', methods=['GET'])
@auth_required
def list_reports(investigation_id: str = None):
    """List generated reports, optionally filtered by investigation_id."""
    try:
        inv_id = investigation_id or request.args.get('investigation_id')
        query = ForensicReport.query
        if inv_id:
            query = query.filter_by(investigation_id=inv_id)

        reports = query.order_by(ForensicReport.generated_at.desc()).all()
        report_list = [r.to_dict() for r in reports]

        return jsonify({
            'success': True,
            'reports': report_list,
            'data': report_list,
            'count': len(report_list)
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@reports_bp.route('/<string:report_id>', methods=['GET'])
@auth_required
def get_report(report_id: str):
    """Retrieve metadata for a single generated report."""
    try:
        report = ForensicReport.query.get(report_id)
        if not report:
            return jsonify({'success': False, 'message': 'Report not found.'}), 404

        return jsonify({
            'success': True,
            'report': report.to_dict()
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# ---------------------------------------------------------------------------
# 4. Report Download Endpoints
# ---------------------------------------------------------------------------

@reports_bp.route('/download/<string:report_id>', methods=['GET'])
@auth_required
def download_report(report_id: str):
    """Download the generated report PDF file by report ID."""
    try:
        report = ForensicReport.query.get(report_id)
        if not report:
            return jsonify({'success': False, 'message': 'Report not found.'}), 404

        if not report.report_path or not os.path.exists(report.report_path):
            return jsonify({'success': False, 'message': 'Report PDF file not found on storage vault.'}), 404

        actor_user = getattr(g, 'current_user', None)
        actor_name = actor_user.username if actor_user else 'investigator'

        AuditService.log_audit(
            action='report_downloaded',
            event_category='report_generation',
            actor=actor_name,
            target_type='report',
            target_id=report.id,
            investigation_id=report.investigation_id,
            status='SUCCESS',
            details={'filename': report.filename, 'sha256_hash': report.sha256_hash}
        )

        if request.args.get('sidecar') in ['true', '1']:
            sidecar_path = report.report_path + '.sha256'
            if not os.path.exists(sidecar_path):
                with open(sidecar_path, 'w', encoding='utf-8') as sf:
                    sf.write(f"{report.sha256_hash}  {report.filename}\n")
            return send_file(
                sidecar_path,
                as_attachment=True,
                download_name=f"{report.filename}.sha256",
                mimetype='text/plain'
            )

        dl_name = report.filename or f"Forensic_Report_{report.id[:8]}.pdf"
        return send_file(
            report.report_path,
            as_attachment=True,
            download_name=dl_name,
            mimetype='application/pdf'
        )
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


@reports_bp.route('/<string:investigation_id>/pdf', methods=['GET'])
@auth_required
def legacy_download_pdf(investigation_id: str):
    """
    Compatibility download endpoint: retrieves most recent report or compiles
    a new complete investigation report on demand.
    """
    try:
        investigation = Investigation.query.get(investigation_id)
        if not investigation:
            return jsonify({'success': False, 'message': 'Investigation not found.'}), 404

        report_type = request.args.get('report_type', 'complete')
        timezone = request.args.get('timezone', 'UTC')

        generator = ForensicReportGenerator()
        pdf_bytes = generator.generate_report(investigation_id, db.session, report_type=report_type, timezone=timezone)
        pdf_hash = hashlib.sha256(pdf_bytes).hexdigest()

        reports_dir = get_reports_dir()
        ts_str = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
        report_filename = f"Forensic_Report_{investigation.case_number or investigation_id[:8]}_{ts_str}.pdf"
        report_path = os.path.join(reports_dir, report_filename)

        with open(report_path, 'wb') as f:
            f.write(pdf_bytes)

        # Write detached .sha256 sidecar file
        sidecar_path = report_path + '.sha256'
        try:
            with open(sidecar_path, 'w', encoding='utf-8') as sf:
                sf.write(f"{pdf_hash}  {report_filename}\n")
        except Exception as se:
            current_app.logger.warning(f"Failed to write sidecar .sha256 file: {se}")

        actor_user = getattr(g, 'current_user', None)
        actor_name = actor_user.username if actor_user else 'investigator'

        report_record = ForensicReport(
            id=str(uuid.uuid4()),
            investigation_id=investigation_id,
            report_type=report_type,
            report_path=report_path,
            report_title=f"Forensic Report — {investigation.case_number}",
            filename=report_filename,
            file_size=len(pdf_bytes),
            sha256_hash=pdf_hash,
            status='completed',
            generated_by=actor_name,
            generated_at=datetime.utcnow()
        )
        db.session.add(report_record)
        db.session.commit()

        AuditService.log_audit(
            action='report_generated',
            event_category='report_generation',
            actor=actor_name,
            target_type='report',
            target_id=report_record.id,
            investigation_id=investigation_id,
            status='SUCCESS',
            details={'filename': report_filename, 'sha256_hash': pdf_hash}
        )
        AuditService.log_audit(
            action='report_downloaded',
            event_category='report_generation',
            actor=actor_name,
            target_type='report',
            target_id=report_record.id,
            investigation_id=investigation_id,
            status='SUCCESS',
            details={'filename': report_filename}
        )

        return send_file(report_path, as_attachment=True, download_name=report_filename, mimetype='application/pdf')
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


# ---------------------------------------------------------------------------
# 5. Report Integrity Verification Endpoint
# ---------------------------------------------------------------------------

@reports_bp.route('/<string:report_id>/verify', methods=['POST', 'GET'])
@auth_required
def verify_report_integrity(report_id: str):
    """
    Cryptographic verification endpoint for generated forensic PDF reports.
    Recalculates the SHA-256 digest directly from the actual PDF file on disk
    and compares it against the stored hash in SQLite.
    Never returns VALID without calculating and matching actual file bytes.
    """
    try:
        report = ForensicReport.query.get(report_id)
        if not report:
            return jsonify({
                'success': False,
                'status': 'NOT_FOUND',
                'verified': False,
                'message': 'Report record not found in database.'
            }), 404

        if not report.report_path or not os.path.exists(report.report_path):
            return jsonify({
                'success': False,
                'status': 'MISSING_FILE',
                'verified': False,
                'message': f'Report PDF file missing from vault at {report.report_path}'
            }), 404

        # Recalculate SHA-256 digest from the actual disk file
        hasher = hashlib.sha256()
        with open(report.report_path, 'rb') as f:
            while chunk := f.read(65536):
                hasher.update(chunk)
        recalculated_hash = hasher.hexdigest()

        stored_hash = report.sha256_hash or ''
        is_valid = (recalculated_hash.lower() == stored_hash.lower()) and bool(stored_hash)

        actor_user = getattr(g, 'current_user', None)
        actor_name = actor_user.username if actor_user else 'investigator'

        AuditService.log_audit(
            action='report_integrity_verified',
            event_category='report_generation',
            actor=actor_name,
            target_type='report',
            target_id=report.id,
            investigation_id=report.investigation_id,
            status='SUCCESS' if is_valid else 'FAILURE',
            details={
                'report_id': report.id,
                'stored_hash': stored_hash,
                'recalculated_hash': recalculated_hash,
                'is_valid': is_valid
            }
        )

        if is_valid:
            return jsonify({
                'success': True,
                'status': 'VALID',
                'verified': True,
                'report_id': report.id,
                'filename': report.filename,
                'stored_hash': stored_hash,
                'recalculated_hash': recalculated_hash,
                'algorithm': 'SHA-256',
                'sidecar_available': os.path.exists(report.report_path + '.sha256'),
                'verified_at': datetime.utcnow().isoformat(),
                'message': 'Report cryptographic integrity verified. No file tampering detected.'
            }), 200
        else:
            return jsonify({
                'success': False,
                'status': 'INVALID',
                'verified': False,
                'report_id': report.id,
                'filename': report.filename,
                'stored_hash': stored_hash,
                'recalculated_hash': recalculated_hash,
                'algorithm': 'SHA-256',
                'sidecar_available': os.path.exists(report.report_path + '.sha256'),
                'verified_at': datetime.utcnow().isoformat(),
                'message': 'Report integrity check FAILED: Hash mismatch indicates file was modified, truncated, or tampered with!'
            }), 400

    except Exception as e:
        return jsonify({'success': False, 'message': f'Integrity verification failed: {str(e)}'}), 500
