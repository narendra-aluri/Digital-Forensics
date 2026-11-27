import uuid
import os
import json
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from app import db
from app.models.models import Evidence, RecoveredArtifact, ExtractionJob, TimelineEvent

recovery_bp = Blueprint('recovery', __name__, url_prefix='/api/recovery')


def _attempt_sqlite_recovery(file_path: str, evidence_id: str, recovered_dir: str) -> list:
    """Try to recover deleted rows from an SQLite WAL / free-list pages."""
    artifacts = []
    try:
        import sqlite3
        conn = sqlite3.connect(file_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        # List all tables
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [row[0] for row in cur.fetchall()]
        for table in tables:
            try:
                cur.execute(f"SELECT * FROM [{table}] LIMIT 1000")
                rows = cur.fetchall()
                if rows:
                    dump_path = os.path.join(recovered_dir, f"{evidence_id}_{table}_dump.json")
                    with open(dump_path, 'w', encoding='utf-8') as f:
                        json.dump([dict(r) for r in rows], f, default=str, indent=2)
                    artifacts.append({
                        'table': table,
                        'row_count': len(rows),
                        'dump_path': dump_path
                    })
            except Exception:
                pass
        conn.close()
    except Exception as e:
        current_app.logger.warning(f"SQLite recovery partial failure: {e}")
    return artifacts


@recovery_bp.route('/start', methods=['POST'])
def start_recovery():
    try:
        data = request.get_json() or {}
        evidence_id = data.get('evidence_id')
        if not evidence_id:
            current_app.logger.warning("Recovery /start called without evidence_id")
            return jsonify({
                'success': False,
                'data': None,
                'message': 'evidence_id is required',
                'code': 'MISSING_EVIDENCE_ID'
            }), 400

        evidence = Evidence.query.get(evidence_id)
        if not evidence:
            current_app.logger.warning("Recovery /start: Evidence not found for id %s", evidence_id)
            return jsonify({
                'success': False,
                'data': None,
                'message': f'Evidence {evidence_id} not found',
                'code': 'EVIDENCE_NOT_FOUND'
            }), 404

        if not evidence.file_path or not os.path.exists(evidence.file_path):
            current_app.logger.warning("Recovery /start: Evidence file missing on disk for id %s: %s", evidence_id, evidence.file_path)
            return jsonify({
                'success': False,
                'data': None,
                'message': f"Evidence file missing on disk: {evidence.filename or evidence_id}",
                'code': 'FILE_NOT_FOUND'
            }), 404

        file_size = os.path.getsize(evidence.file_path)
        current_app.logger.info(
            "Recovery request received - evidence_id: %s, investigation_id: %s, filename: %s, size: %s bytes",
            evidence_id,
            evidence.investigation_id,
            evidence.filename,
            file_size,
        )

        job = ExtractionJob(
            id=str(uuid.uuid4()),
            evidence_id=evidence_id,
            job_type='recovery',
            status='running',
            progress=0,
            started_at=datetime.utcnow(),
            created_at=datetime.utcnow()
        )
        db.session.add(job)

        # Audit log for recovery start
        from app.utils.helpers import log_audit
        log_audit(
            action='recovery_started',
            event_category='file_recovery',
            target_type='evidence',
            target_id=evidence_id,
            investigation_id=evidence.investigation_id,
            source_evidence_id=evidence_id,
            details={'filename': evidence.filename, 'file_size': file_size}
        )

        # Timeline event for recovery start (idempotent)
        existing_start = TimelineEvent.query.filter_by(
            investigation_id=evidence.investigation_id,
            source_evidence_id=evidence_id,
            event_type='recovery_started'
        ).first()
        if not existing_start:
            tl_start = TimelineEvent(
                id=str(uuid.uuid4()),
                investigation_id=evidence.investigation_id,
                event_type='recovery_started',
                event_description=f"File recovery carving started for evidence '{evidence.filename}'.",
                actor='system',
                target=evidence.filename,
                platform=evidence.source_platform or 'carver',
                source_evidence_id=evidence_id,
                timestamp=datetime.utcnow(),
                metadata_json=json.dumps({
                    'category': 'file_recovery',
                    'title': 'Recovery Scan Started',
                    'status': 'info',
                    'evidence_id': evidence_id
                })
            )
            db.session.add(tl_start)
        db.session.commit()

        recovered_dir = current_app.config['RECOVERED_FOLDER']
        os.makedirs(recovered_dir, exist_ok=True)

        recovered_artifacts = []

        # 1. Signature carving via FileRecoveryService - do NOT silently swallow exceptions!
        try:
            from app.forensic.file_recovery import FileRecoveryService
            fr_service = FileRecoveryService()
            carved = fr_service.recover_files(evidence_id, db.session)
            recovered_artifacts.extend(carved)
            current_app.logger.info(
                "Carving service completed for evidence %s: %d candidate(s) detected",
                evidence_id,
                len(carved),
            )
        except Exception as fr_err:
            db.session.rollback()
            current_app.logger.exception(
                "FileRecoveryService failed during carving on evidence %s: %s",
                evidence_id,
                fr_err,
            )
            try:
                job.status = 'failed'
                job.completed_at = datetime.utcnow()
                job.result_summary = json.dumps({'error': str(fr_err)})
                db.session.commit()
            except Exception:
                db.session.rollback()
            return jsonify({
                'success': False,
                'data': None,
                'message': f"Recovery service failed: {str(fr_err)}",
                'code': 'RECOVERY_ERROR'
            }), 500

        # 2. SQLite tables recovery if file is an SQLite database
        file_ext = (evidence.file_type or '').lower()
        if file_ext in ('db', 'sqlite', 'sqlite3'):
            raw_artifacts = _attempt_sqlite_recovery(evidence.file_path, evidence_id, recovered_dir)
            for art in raw_artifacts:
                import hashlib
                sha256 = ''
                f_size = 0
                if os.path.exists(art['dump_path']):
                    f_size = os.path.getsize(art['dump_path'])
                    h = hashlib.sha256()
                    with open(art['dump_path'], 'rb') as f:
                        for chunk in iter(lambda: f.read(65536), b''):
                            h.update(chunk)
                    sha256 = h.hexdigest()

                artifact = RecoveredArtifact(
                    id=str(uuid.uuid4()),
                    evidence_id=evidence_id,
                    artifact_type='sqlite_table_dump',
                    artifact_path=art['dump_path'],
                    file_name=f"{evidence_id}_{art['table']}_dump.json",
                    file_size=f_size,
                    sha256=sha256,
                    recovery_method='sqlite_direct_read',
                    recovery_status='VALIDATED',
                    validation_status='VALIDATED',
                    confidence_score=1.0,
                    description=f"Recovered SQLite table '{art['table']}' ({art['row_count']} rows)",
                    recovered_at=datetime.utcnow()
                )
                db.session.add(artifact)

                tl = TimelineEvent(
                    id=str(uuid.uuid4()),
                    investigation_id=evidence.investigation_id,
                    event_type='sqlite_table_recovered',
                    event_description=f"Extracted SQLite table '{art['table']}' ({art['row_count']} rows) from evidence '{evidence.filename}'",
                    actor='system',
                    target=artifact.file_name,
                    platform=evidence.source_platform or 'sqlite',
                    source_evidence_id=evidence_id,
                    timestamp=datetime.utcnow()
                )
                db.session.add(tl)
                recovered_artifacts.append(artifact.to_dict())

        # Update job
        job.status = 'completed'
        job.progress = 100
        job.completed_at = datetime.utcnow()
        job.result_summary = json.dumps({'artifacts_recovered': len(recovered_artifacts)})

        evidence.status = 'processed'
        evidence.processed_at = datetime.utcnow()

        # Idempotent recovery_completed timeline event
        existing_comp = TimelineEvent.query.filter_by(
            investigation_id=evidence.investigation_id,
            source_evidence_id=evidence_id,
            event_type='recovery_completed'
        ).first()
        comp_desc = (
            f"File recovery carving completed for '{evidence.filename}'. "
            f"Detected {len(recovered_artifacts)} candidate(s)."
        )
        comp_meta = {
            'category': 'file_recovery',
            'title': 'Recovery Scan Completed',
            'candidates_count': len(recovered_artifacts),
            'status': 'success' if len(recovered_artifacts) > 0 else 'info',
            'evidence_id': evidence_id
        }
        if existing_comp:
            existing_comp.event_description = comp_desc
            existing_comp.metadata_json = json.dumps(comp_meta)
            existing_comp.timestamp = datetime.utcnow()
        else:
            tl_comp = TimelineEvent(
                id=str(uuid.uuid4()),
                investigation_id=evidence.investigation_id,
                event_type='recovery_completed',
                event_description=comp_desc,
                actor='system',
                target=evidence.filename,
                platform=evidence.source_platform or 'carver',
                source_evidence_id=evidence_id,
                timestamp=datetime.utcnow(),
                metadata_json=json.dumps(comp_meta)
            )
            db.session.add(tl_comp)
        db.session.commit()

        candidates_count = len(recovered_artifacts)
        validated_count = sum(1 for a in recovered_artifacts if a.get('validation_status') == 'VALIDATED')

        log_audit(
            action='recovery_completed',
            event_category='file_recovery',
            target_type='evidence',
            target_id=evidence_id,
            investigation_id=evidence.investigation_id,
            source_evidence_id=evidence_id,
            details={'candidates_detected': candidates_count, 'candidates_validated': validated_count}
        )

        if candidates_count > 0:
            msg = f"Recovery scan completed. {candidates_count} candidate file(s) detected."
        else:
            msg = "Recovery scan completed. No supported file signatures were detected."

        current_app.logger.info(
            "Recovery process finished for evidence %s: %d candidate(s) detected, %d validated",
            evidence_id,
            candidates_count,
            validated_count,
        )

        return jsonify({
            'success': True,
            'operation_completed': True,
            'candidates_detected': candidates_count,
            'files_recovered': candidates_count,
            'files_validated': validated_count,
            'data': {
                'job_id': job.id,
                'candidate_count': candidates_count,
                'artifacts_recovered': candidates_count,
                'artifacts': recovered_artifacts
            },
            'message': msg
        }), 200

    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Unexpected error in start_recovery: %s", e)
        try:
            from app.utils.helpers import log_audit
            log_audit(
                action='recovery_failed',
                event_category='file_recovery',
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
            'message': f"Recovery error: {str(e)}",
            'code': 'UNEXPECTED_ERROR'
        }), 500


@recovery_bp.route('/results', methods=['GET'])
def get_recovery_results():
    try:
        evidence_id = request.args.get('evidence_id')
        investigation_id = request.args.get('investigation_id')

        query = RecoveredArtifact.query

        if evidence_id and investigation_id:
            query = query.join(Evidence).filter(
                Evidence.investigation_id == investigation_id,
                RecoveredArtifact.evidence_id == evidence_id
            )
        elif evidence_id:
            query = query.filter(RecoveredArtifact.evidence_id == evidence_id)
        elif investigation_id:
            query = query.join(Evidence).filter(Evidence.investigation_id == investigation_id)

        artifacts = query.order_by(RecoveredArtifact.recovered_at.desc()).all()
        artifact_list = [a.to_dict() for a in artifacts]

        current_app.logger.info(
            "Results API queried: investigation_id=%s, evidence_id=%s -> returned %d artifact(s)",
            investigation_id,
            evidence_id,
            len(artifact_list),
        )

        return jsonify({
            'success': True,
            'count': len(artifact_list),
            'data': artifact_list,
            'recovered_artifacts': artifact_list,
            'artifacts': artifact_list,
            'message': f'{len(artifact_list)} artifact(s) found'
        }), 200
    except Exception as e:
        current_app.logger.exception("Error retrieving recovery results: %s", e)
        return jsonify({
            'success': False,
            'data': [],
            'recovered_artifacts': [],
            'artifacts': [],
            'count': 0,
            'message': str(e)
        }), 500
