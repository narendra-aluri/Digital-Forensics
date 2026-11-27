"""
File Recovery Service
Performs signature-based file carving on evidence files.
"""
import os
import hashlib
import subprocess
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

# File signatures (magic bytes)
FILE_SIGNATURES = {
    'PDF':  (b'%PDF', '.pdf'),
    'JPG':  (b'\xff\xd8\xff', '.jpg'),
    'PNG':  (b'\x89PNG\r\n\x1a\n', '.png'),
    'ZIP':  (b'PK\x03\x04', '.zip'),
    'DOCX': (b'PK\x03\x04', '.docx'),  # DOCX is a ZIP; differentiated below
}


def _calculate_sha256(path: str) -> str:
    h = hashlib.sha256()
    try:
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(65536), b''):
                h.update(chunk)
    except Exception:
        pass
    return h.hexdigest()


def _is_docx(data: bytes) -> bool:
    """Check if a ZIP file contains [Content_Types].xml (making it a DOCX/Office)."""
    try:
        import zipfile, io
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            return '[Content_Types].xml' in z.namelist()
    except Exception:
        return False


def _scan_signatures(file_path: str, recovered_dir: str) -> list:
    """Scan binary data for known file signatures; return list of found-file dicts."""
    found = []
    try:
        with open(file_path, 'rb') as f:
            data = f.read()
    except Exception as e:
        logger.error(f"Cannot read file for signature scanning: {e}")
        return found

    scan_map = [
        ('PDF', b'%PDF', '.pdf'),
        ('JPG', b'\xff\xd8\xff', '.jpg'),
        ('PNG', b'\x89PNG\r\n\x1a\n', '.png'),
        ('ZIP', b'PK\x03\x04', '.zip'),
    ]

    for file_type, sig, ext in scan_map:
        offset = 0
        idx = 0
        while True:
            pos = data.find(sig, offset)
            if pos == -1:
                break
            # Carve a chunk (up to 10 MB or end of data)
            chunk = data[pos:pos + 10 * 1024 * 1024]
            # For ZIP/DOCX: check if it's Office XML
            if file_type == 'ZIP' and _is_docx(chunk):
                actual_type = 'DOCX'
                actual_ext = '.docx'
            else:
                actual_type = file_type
                actual_ext = ext

            out_name = f"carved_{actual_type}_{idx}{actual_ext}"
            out_path = os.path.join(recovered_dir, out_name)
            try:
                with open(out_path, 'wb') as out_f:
                    out_f.write(chunk)
                sha256 = _calculate_sha256(out_path)
                found.append({
                    'file_type': actual_type,
                    'file_name': out_name,
                    'file_path': out_path,
                    'offset': pos,
                    'size': len(chunk),
                    'sha256': sha256,
                    'recovery_method': 'signature_carving',
                })
                idx += 1
            except Exception as e:
                logger.warning(f"Could not write carved file: {e}")
            offset = pos + len(sig)

    return found


def _run_foremost(file_path: str, output_dir: str) -> list:
    """Try foremost tool; return list of recovered file dicts."""
    results = []
    try:
        result = subprocess.run(
            ['foremost', '-i', file_path, '-o', output_dir, '-T'],
            capture_output=True, text=True, timeout=120
        )
        # Walk output directory
        for root, _, files in os.walk(output_dir):
            for fname in files:
                if fname == 'audit.txt':
                    continue
                fpath = os.path.join(root, fname)
                sha256 = _calculate_sha256(fpath)
                results.append({
                    'file_type': os.path.splitext(fname)[1].lstrip('.').upper() or 'UNKNOWN',
                    'file_name': fname,
                    'file_path': fpath,
                    'offset': 0,
                    'size': os.path.getsize(fpath),
                    'sha256': sha256,
                    'recovery_method': 'foremost',
                })
    except FileNotFoundError:
        logger.info("foremost not found on PATH; skipping")
    except subprocess.TimeoutExpired:
        logger.warning("foremost timed out")
    except Exception as e:
        logger.warning(f"foremost error: {e}")
    return results


def _run_binwalk(file_path: str, output_dir: str) -> list:
    """Try binwalk tool; return list of recovered file dicts."""
    results = []
    try:
        result = subprocess.run(
            ['binwalk', '--extract', '--directory', output_dir, file_path],
            capture_output=True, text=True, timeout=120
        )
        for root, _, files in os.walk(output_dir):
            for fname in files:
                fpath = os.path.join(root, fname)
                sha256 = _calculate_sha256(fpath)
                results.append({
                    'file_type': os.path.splitext(fname)[1].lstrip('.').upper() or 'UNKNOWN',
                    'file_name': fname,
                    'file_path': fpath,
                    'offset': 0,
                    'size': os.path.getsize(fpath),
                    'sha256': sha256,
                    'recovery_method': 'binwalk',
                })
    except FileNotFoundError:
        logger.info("binwalk not found on PATH; skipping")
    except subprocess.TimeoutExpired:
        logger.warning("binwalk timed out")
    except Exception as e:
        logger.warning(f"binwalk error: {e}")
    return results


class FileRecoveryService:
    """Signature-based file recovery / carving service."""

    def recover_files(self, evidence_id: str, db_session) -> list:
        """
        Main entry point.

        Parameters
        ----------
        evidence_id : str
            Primary key of the Evidence row.
        db_session : SQLAlchemy session (db.session)

        Returns
        -------
        list of dicts describing each recovered file.
        """
        from app.models.models import (
            Evidence, RecoveredArtifact, TimelineEvent, AuditLog
        )

        evidence = db_session.get(Evidence, evidence_id)
        if not evidence:
            raise ValueError(f"Evidence {evidence_id} not found")

        file_path = evidence.file_path
        if not file_path or not os.path.exists(file_path):
            raise FileNotFoundError(f"Evidence file not found on disk: {file_path}")

        # Recovered output directory
        from config import Config
        recovered_dir = os.path.join(
            Config.RECOVERED_FOLDER,
            evidence_id
        )
        os.makedirs(recovered_dir, exist_ok=True)

        # 1. Signature-based scanning
        logger.info(f"Starting signature scan for evidence {evidence_id}")
        carved_files = _scan_signatures(file_path, recovered_dir)

        # 2. Try foremost
        foremost_dir = os.path.join(recovered_dir, 'foremost_out')
        os.makedirs(foremost_dir, exist_ok=True)
        foremost_files = _run_foremost(file_path, foremost_dir)

        # 3. Try binwalk (only if foremost found nothing)
        binwalk_files = []
        if not foremost_files:
            binwalk_dir = os.path.join(recovered_dir, 'binwalk_out')
            os.makedirs(binwalk_dir, exist_ok=True)
            binwalk_files = _run_binwalk(file_path, binwalk_dir)

        all_files = carved_files + foremost_files + binwalk_files

        # 4. Persist RecoveredArtifact records
                # 4. Persist RecoveredArtifact records
        result_dicts = []

        for rec in all_files:
            artifact = RecoveredArtifact(
                evidence_id=evidence_id,
                artifact_type=rec.get('file_type'),
                artifact_path=rec.get('file_path'),
                file_name=rec.get('file_name'),
                file_size=rec.get('size'),
                sha256=rec.get('sha256'),
                recovery_method=rec.get('recovery_method'),
                file_offset=rec.get('offset'),
                recovery_status='UNKNOWN',
                validation_status='NOT_VALIDATED',
                confidence_score=None,
                description=(
                    f"Candidate {rec.get('file_type')} detected "
                    f"using {rec.get('recovery_method')}. "
                    f"File structure has not yet been validated."
                ),
                recovered_at=datetime.utcnow()
            )

            db_session.add(artifact)

            event = TimelineEvent(
                investigation_id=evidence.investigation_id,
                event_type='file_recovery',
                event_description=(
                    f"Candidate {rec.get('file_type')} detected "
                    f"from evidence '{evidence.filename}'. "
                    f"Validation pending."
                ),
                actor='system',
                target=rec.get('file_name'),
                platform=evidence.source_platform or 'unknown',
                source_evidence_id=evidence_id,
                timestamp=datetime.utcnow()
            )

            db_session.add(event)
            result_dicts.append(artifact.to_dict())

        # 5. Audit log
        
        except Exception as e:
            db_session.rollback()
            logger.error(f"DB commit failed in file recovery: {e}")
            raise

        logger.info(
            f"File recovery complete for evidence {evidence_id}: "
            f"{len(result_dicts)} files recovered"
        )
        return result_dicts
            # 5. Timeline entry
            event = TimelineEvent(
                investigation_id=evidence.investigation_id,
                event_type='file_recovery',
                event_description=(
                    f"Recovered {rec['file_type']} file '{rec['file_name']}' "
                    f"from evidence '{evidence.filename}' using {rec['recovery_method']}"
                ),
                actor='system',
                target=rec['file_name'],
                platform=evidence.source_platform or 'unknown',
                source_evidence_id=evidence_id,
                timestamp=datetime.utcnow(),
            )
            db_session.add(event)

            result_dicts.append({
                'file_type': rec['file_type'],
                'file_name': rec['file_name'],
                'file_path': rec['file_path'],
                'size': rec.get('size', 0),
                'sha256': rec['sha256'],
                'recovery_method': rec['recovery_method'],
                'confidence': artifact.confidence_score,
            })

        # 6. Audit log
        audit = AuditLog(
            investigation_id=evidence.investigation_id,
            action='file_recovery_completed',
            actor='system',
            target_type='evidence',
            target_id=evidence_id,
            details=(
                f'{{"recovered_count": {len(all_files)}, '
                f'"methods": ["signature_carving", "foremost", "binwalk"]}}'
            ),
            timestamp=datetime.utcnow(),
        )
        db_session.add(audit)

        # Update evidence status
        evidence.status = 'processed'
        evidence.processed_at = datetime.utcnow()

        try:
            db_session.commit()
        except Exception as e:
            db_session.rollback()
            logger.error(f"DB commit failed in file recovery: {e}")
            raise

        logger.info(
            f"File recovery complete for evidence {evidence_id}: "
            f"{len(result_dicts)} files recovered"
        )
        return result_dicts