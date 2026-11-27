import hashlib
import os
import shutil
import uuid
import json
import re
from datetime import datetime
from flask import current_app


def calculate_sha256(file_path: str) -> str:
    """Calculate SHA-256 hash of a file."""
    sha256 = hashlib.sha256()
    try:
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(65536), b''):
                sha256.update(chunk)
        return sha256.hexdigest()
    except (IOError, OSError) as e:
        current_app.logger.error(f"SHA256 calculation failed for {file_path}: {e}")
        return ''


def calculate_md5(file_path: str) -> str:
    """Calculate MD5 hash of a file."""
    md5 = hashlib.md5()
    try:
        with open(file_path, 'rb') as f:
            for chunk in iter(lambda: f.read(65536), b''):
                md5.update(chunk)
        return md5.hexdigest()
    except (IOError, OSError) as e:
        current_app.logger.error(f"MD5 calculation failed for {file_path}: {e}")
        return ''


def verify_sha256(file_path: str, expected_hash: str) -> bool:
    """Verify file integrity by comparing SHA-256 hashes."""
    if not expected_hash:
        return False
    actual = calculate_sha256(file_path)
    return actual.lower() == expected_hash.lower()


def safe_filename(filename: str) -> str:
    """Sanitise a filename: remove dangerous characters, limit length."""
    if not filename:
        return 'unnamed_file'
    # Remove path separators and null bytes
    filename = re.sub(r'[/\\:\*\?"<>\|]', '_', filename)
    filename = filename.replace('\x00', '')
    # Trim to 200 chars while preserving extension
    name, ext = os.path.splitext(filename)
    if len(name) > 190:
        name = name[:190]
    return name + ext


def allowed_file(filename: str) -> bool:
    """Check whether the file extension is in the allowed set."""
    allowed = current_app.config.get(
        'ALLOWED_EXTENSIONS',
        {'zip', 'db', 'json', 'jpg', 'jpeg', 'png', 'pdf', 'docx', 'txt',
         'raw', 'img', 'dd', 'sqlite', 'sqlite3'}
    )
    if '.' not in filename:
        return False
    ext = filename.rsplit('.', 1)[1].lower()
    return ext in allowed


def generate_investigation_id() -> str:
    """Generate a unique, human-readable investigation ID."""
    timestamp = datetime.utcnow().strftime('%Y%m%d')
    short_uuid = str(uuid.uuid4()).replace('-', '')[:8].upper()
    return f"INV-{timestamp}-{short_uuid}"


def get_file_signature(file_path: str) -> str:
    """Read the first 16 bytes of a file and return their hex representation (magic bytes)."""
    try:
        with open(file_path, 'rb') as f:
            header = f.read(16)
        hex_sig = header.hex().upper()
        # Map common magic bytes to human-readable labels
        signatures = {
            '504B0304': 'ZIP',
            '25504446': 'PDF',
            'FFD8FF': 'JPEG',
            '89504E47': 'PNG',
            '53514C697465': 'SQLite',
            '504B': 'ZIP/DOCX',
            '7F454C46': 'ELF',
            '4D5A': 'PE/EXE',
        }
        for sig, label in signatures.items():
            if hex_sig.startswith(sig):
                return label
        return hex_sig[:16]
    except (IOError, OSError):
        return 'unknown'


def format_file_size(size_bytes: int) -> str:
    """Convert a byte count to a human-readable string."""
    if size_bytes is None:
        return 'Unknown'
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"


def create_working_copy(source_path: str, dest_dir: str, evidence_id: str) -> str:
    """
    Copy an evidence file into the processed directory so the original is
    never modified during analysis.  Returns the path to the working copy.
    """
    os.makedirs(dest_dir, exist_ok=True)
    ext = os.path.splitext(source_path)[1]
    dest_filename = f"{evidence_id}_working_copy{ext}"
    dest_path = os.path.join(dest_dir, dest_filename)
    try:
        shutil.copy2(source_path, dest_path)
        current_app.logger.info(f"Working copy created: {dest_path}")
        return dest_path
    except (IOError, OSError) as e:
        current_app.logger.error(f"Failed to create working copy: {e}")
        raise


def log_audit(action: str, actor: str = None, target_type: str = None,
              target_id: str = None, investigation_id: str = None,
              details: dict = None, ip_address: str = None,
              event_category: str = None, source_evidence_id: str = None,
              status: str = 'SUCCESS', user_agent: str = None,
              session=None):
    """
    Persist a cryptographically chained audit-log entry using AuditService.
    Import is deferred to avoid circular imports.
    """
    try:
        from app.services.audit_service import AuditService
        return AuditService.log_audit(
            action=action,
            event_category=event_category,
            actor=actor,
            target_type=target_type,
            target_id=target_id,
            investigation_id=investigation_id,
            source_evidence_id=source_evidence_id,
            details=details,
            status=status,
            ip_address=ip_address,
            user_agent=user_agent,
            session=session
        )
    except Exception as e:
        if current_app:
            current_app.logger.error(f"Audit log failed: {e}")
        return None
