import uuid
import os
import json
from datetime import datetime
from flask import Blueprint, request, jsonify, current_app
from werkzeug.utils import secure_filename
from app import db
from app.models.models import Evidence, Investigation
from app.utils.auth import auth_required
from app.utils.helpers import (calculate_sha256, calculate_md5, verify_sha256,
                               safe_filename, allowed_file, get_file_signature,
                               format_file_size, log_audit)

evidence_bp = Blueprint('evidence', __name__, url_prefix='/api/evidence')


@evidence_bp.route('/upload', methods=['POST'])
@auth_required
def upload_evidence():
    try:
        if 'file' not in request.files:
            return jsonify({'success': False, 'data': None, 'message': 'No file part in request'}), 400
        file = request.files['file']
        if file.filename == '':
            return jsonify({'success': False, 'data': None, 'message': 'No file selected'}), 400
        if not allowed_file(file.filename):
            return jsonify({'success': False, 'data': None, 'message': 'File type not allowed'}), 400

        investigation_id = request.form.get('investigation_id')
        if not investigation_id:
            return jsonify({'success': False, 'data': None, 'message': 'investigation_id is required'}), 400
        investigation = Investigation.query.get(investigation_id)
        if not investigation:
            return jsonify({'success': False, 'data': None, 'message': 'Investigation not found'}), 404

        evidence_id = str(uuid.uuid4())
        original_filename = file.filename
        safe_name = safe_filename(secure_filename(original_filename))
        stored_filename = f"{evidence_id}_{safe_name}"
        upload_path = os.path.join(current_app.config['UPLOAD_FOLDER'], stored_filename)
        file.save(upload_path)

        sha256 = calculate_sha256(upload_path)
        md5 = calculate_md5(upload_path)
        file_sig = get_file_signature(upload_path)
        file_size = os.path.getsize(upload_path)
        mime_type = file.content_type or 'application/octet-stream'
        file_ext = os.path.splitext(original_filename)[1].lstrip('.').lower()

        platform = request.form.get('source_platform') or request.form.get('source_type') or 'unknown'
        evidence = Evidence(
            id=evidence_id,
            investigation_id=investigation_id,
            filename=stored_filename,
            original_filename=original_filename,
            file_path=upload_path,
            file_size=file_size,
            file_type=file_ext,
            mime_type=mime_type,
            sha256_hash=sha256,
            md5_hash=md5,
            file_signature=file_sig,
            source_platform=platform,
            status='uploaded',
            notes=request.form.get('notes', ''),
            uploaded_at=datetime.utcnow()
        )
        db.session.add(evidence)
        db.session.commit()

        # Create isolated working copy in processed folder
        try:
            from app.utils.helpers import create_working_copy
            create_working_copy(upload_path, current_app.config['PROCESSED_FOLDER'], evidence_id)
        except Exception as copy_err:
            current_app.logger.warning(f"Working copy creation note: {copy_err}")

        log_audit(
            action='evidence_uploaded',
            event_category='evidence',
            target_type='evidence',
            target_id=evidence_id,
            investigation_id=investigation_id,
            source_evidence_id=evidence_id,
            details={'filename': original_filename, 'sha256': sha256, 'size': file_size}
        )

        from app.models.models import TimelineEvent
        existing_up = TimelineEvent.query.filter_by(
            investigation_id=investigation_id,
            source_evidence_id=evidence_id,
            event_type='evidence_uploaded'
        ).first()
        up_meta = {
            'category': 'evidence_management',
            'title': 'Evidence Ingested',
            'filename': original_filename,
            'sha256': sha256,
            'file_size': file_size,
            'status': 'success'
        }
        if existing_up:
            existing_up.timestamp = datetime.utcnow()
            existing_up.metadata_json = json.dumps(up_meta)
        else:
            tl = TimelineEvent(
                id=str(uuid.uuid4()),
                investigation_id=investigation_id,
                event_type='evidence_uploaded',
                event_description=f"Evidence file '{original_filename}' ({format_file_size(file_size)}) ingested with SHA-256 {sha256[:16]}...",
                actor='investigator',
                target=original_filename,
                platform=platform,
                source_evidence_id=evidence_id,
                timestamp=datetime.utcnow(),
                metadata_json=json.dumps(up_meta)
            )
            db.session.add(tl)
        db.session.commit()

        return jsonify({
            'success': True,
            'data': {**evidence.to_dict(), 'file_size_human': format_file_size(file_size)},
            'evidence': {**evidence.to_dict(), 'file_size_human': format_file_size(file_size)},
            'message': 'Evidence uploaded successfully'
        }), 201
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@evidence_bp.route('/', methods=['GET'])
@auth_required
def list_evidence():
    try:
        investigation_id = request.args.get('investigation_id')
        query = Evidence.query
        if investigation_id:
            query = query.filter_by(investigation_id=investigation_id)
        items = query.order_by(Evidence.uploaded_at.desc()).all()
        return jsonify({
            'success': True,
            'data': [e.to_dict() for e in items],
            'evidence': [e.to_dict() for e in items],
            'message': f'{len(items)} evidence item(s) found'
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@evidence_bp.route('/<string:evidence_id>', methods=['GET'])
@auth_required
def get_evidence(evidence_id):
    try:
        evidence = Evidence.query.get(evidence_id)
        if not evidence:
            return jsonify({'success': False, 'data': None, 'message': 'Evidence not found'}), 404
        data = evidence.to_dict()
        data['file_size_human'] = format_file_size(evidence.file_size)
        return jsonify({'success': True, 'data': data, 'message': 'OK'}), 200
    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@evidence_bp.route('/<string:evidence_id>/verify', methods=['POST'])
@auth_required
def verify_evidence(evidence_id):
    try:
        evidence = Evidence.query.get(evidence_id)
        if not evidence:
            return jsonify({'success': False, 'data': None, 'message': 'Evidence not found'}), 404
        if not evidence.file_path or not os.path.exists(evidence.file_path):
            return jsonify({'success': False, 'data': None, 'message': 'Evidence file not found on disk'}), 404

        verified = verify_sha256(evidence.file_path, evidence.sha256_hash)
        evidence.integrity_verified = verified
        evidence.integrity_verified_at = datetime.utcnow()
        db.session.commit()

        log_audit(
            action='evidence_hash_verified',
            event_category='evidence',
            target_type='evidence',
            target_id=evidence_id,
            investigation_id=evidence.investigation_id,
            source_evidence_id=evidence_id,
            status='SUCCESS' if verified else 'FAILURE',
            details={'verified': verified, 'sha256': evidence.sha256_hash, 'result': 'MATCH' if verified else 'MISMATCH'}
        )

        # Timeline event for SHA-256 verification (with duplicate update)
        from app.models.models import TimelineEvent
        existing_v = TimelineEvent.query.filter_by(
            investigation_id=evidence.investigation_id,
            source_evidence_id=evidence_id,
            event_type='sha256_verified'
        ).first()
        v_desc = (
            f"SHA-256 integrity verification {'PASSED' if verified else 'FAILED'} for evidence '{evidence.filename}'. "
            f"Hash: {evidence.sha256_hash[:16]}..."
        )
        v_meta = {
            'category': 'evidence_management',
            'title': 'SHA-256 Verified',
            'verified': verified,
            'sha256': evidence.sha256_hash,
            'status': 'success' if verified else 'warning',
            'evidence_id': evidence_id
        }
        if existing_v:
            existing_v.timestamp = datetime.utcnow()
            existing_v.event_description = v_desc
            existing_v.metadata_json = json.dumps(v_meta)
        else:
            tl = TimelineEvent(
                id=str(uuid.uuid4()),
                investigation_id=evidence.investigation_id,
                event_type='sha256_verified',
                event_description=v_desc,
                actor='investigator',
                target=evidence.filename,
                platform=evidence.source_platform or 'filesystem',
                source_evidence_id=evidence.id,
                timestamp=datetime.utcnow(),
                metadata_json=json.dumps(v_meta)
            )
            db.session.add(tl)
        db.session.commit()

        return jsonify({
            'success': True,
            'verified': verified,
            'integrity_verified': verified,
            'data': {'evidence_id': evidence_id, 'verified': verified, 'integrity_verified': verified, 'sha256': evidence.sha256_hash},
            'message': 'Integrity verified' if verified else 'Integrity check FAILED — file may have been tampered with'
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500


@evidence_bp.route('/<string:evidence_id>/download', methods=['GET'])
@auth_required
def download_evidence(evidence_id):
    try:
        from flask import send_file
        evidence = Evidence.query.get(evidence_id)
        if not evidence or not evidence.file_path or not os.path.exists(evidence.file_path):
            return jsonify({'success': False, 'data': None, 'message': 'Evidence file missing on disk'}), 404
        return send_file(
            evidence.file_path,
            as_attachment=True,
            download_name=evidence.original_filename or evidence.filename
        )
    except Exception as e:
        return jsonify({'success': False, 'data': None, 'message': str(e)}), 500
