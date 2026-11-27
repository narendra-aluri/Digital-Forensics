import os
import json
import uuid
import hashlib
import threading
from datetime import datetime
from flask import has_request_context, request, g, current_app
from sqlalchemy import text, inspect

GENESIS_HASH = "0" * 64
_audit_chain_lock = threading.Lock()

SENSITIVE_KEYS = {
    'password', 'passphrase', 'token', 'auth_token', 'jwt',
    'secret', 'secret_key', 'api_key', 'private_key', 'access_token'
}


def sanitize_data(data):
    """Recursively redact sensitive credential keys from audit payload."""
    if isinstance(data, dict):
        sanitized = {}
        for k, v in data.items():
            if any(s in k.lower() for s in SENSITIVE_KEYS):
                sanitized[k] = '[REDACTED]'
            else:
                sanitized[k] = sanitize_data(v)
        return sanitized
    elif isinstance(data, list):
        return [sanitize_data(item) for item in data]
    return data


def canonical_audit_dict(record):
    """
    Produce a strictly ordered, canonical dictionary representation of an audit record
    for deterministic cryptographic hash computation.
    Guarantees bit-exact symmetry whether inputs are raw models, JSON strings, or dicts.
    """
    ts = record.get('timestamp')
    ts_str = ""
    if ts:
        if isinstance(ts, datetime):
            ts_str = ts.isoformat().replace(' ', 'T')
        else:
            ts_str = str(ts).replace(' ', 'T').replace('Z', '').strip()

    details_val = record.get('details')
    details_str = ""
    if details_val:
        if isinstance(details_val, str):
            try:
                parsed = json.loads(details_val)
                details_str = json.dumps(parsed, sort_keys=True, separators=(',', ':'))
            except Exception:
                details_str = details_val.strip()
        elif isinstance(details_val, (dict, list)):
            details_str = json.dumps(details_val, sort_keys=True, separators=(',', ':'))
        else:
            details_str = str(details_val).strip()

    return {
        'action': str(record.get('action') or ''),
        'actor_id': str(record.get('actor_id') or ''),
        'actor_username': str(record.get('actor_username') or ''),
        'details': details_str,
        'event_category': str(record.get('event_category') or ''),
        'id': str(record.get('id') or ''),
        'investigation_id': str(record.get('investigation_id') or ''),
        'ip_address': str(record.get('ip_address') or ''),
        'prev_hash': str(record.get('prev_hash') or GENESIS_HASH),
        'sequence_number': int(record.get('sequence_number') or 0),
        'source_evidence_id': str(record.get('source_evidence_id') or ''),
        'status': str(record.get('status') or 'SUCCESS'),
        'target_id': str(record.get('target_id') or ''),
        'target_type': str(record.get('target_type') or ''),
        'timestamp': ts_str,
        'user_agent': str(record.get('user_agent') or '')
    }


def compute_audit_hash(canonical_dict):
    """Calculate SHA-256 digest from canonical JSON representation."""
    canonical_json = json.dumps(canonical_dict, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(canonical_json.encode('utf-8')).hexdigest()


class AuditService:
    """
    Enterprise-grade, tamper-evident audit logging service for ForensicAI.
    Features:
    - Token-verified actor identity enforcement (Anti-impersonation)
    - Cryptographic SHA-256 hash chaining
    - Append-only integrity verification
    - Non-destructive database migrations
    """

    @staticmethod
    def ensure_schema(engine):
        """Safely ensure all required columns exist in SQLite without resetting data."""
        try:
            inspector = inspect(engine)
            if 'audit_logs' not in inspector.get_table_names():
                return

            columns = {col['name'] for col in inspector.get_columns('audit_logs')}
            desired_columns = [
                ('sequence_number', 'INTEGER'),
                ('actor_id', 'VARCHAR(36)'),
                ('actor_username', 'VARCHAR(255)'),
                ('event_category', 'VARCHAR(50)'),
                ('source_evidence_id', 'VARCHAR(36)'),
                ('user_agent', 'VARCHAR(255)'),
                ('status', 'VARCHAR(20) DEFAULT "SUCCESS"'),
                ('prev_hash', 'VARCHAR(64)'),
                ('record_hash', 'VARCHAR(64)'),
                ('hash_algorithm', 'VARCHAR(30) DEFAULT "SHA-256"')
            ]

            with engine.connect() as conn:
                for col_name, col_type in desired_columns:
                    if col_name not in columns:
                        conn.execute(text(f"ALTER TABLE audit_logs ADD COLUMN {col_name} {col_type};"))
                conn.commit()

            # Safely backfill and reconcile any legacy unchained records into the hash chain
            with engine.connect() as conn:
                all_logs = conn.execute(text(
                    "SELECT id, sequence_number, investigation_id, action, actor, actor_id, actor_username, "
                    "event_category, target_type, target_id, source_evidence_id, details, ip_address, user_agent, "
                    "status, timestamp, prev_hash, record_hash FROM audit_logs "
                    "ORDER BY CASE WHEN sequence_number IS NULL THEN 1 ELSE 0 END, sequence_number ASC, timestamp ASC, rowid ASC"
                )).fetchall()

                if all_logs:
                    prev_h = GENESIS_HASH
                    for idx, row in enumerate(all_logs):
                        seq = idx + 1
                        rec_id = row[0]
                        act = row[3]
                        actr = row[4] or 'system'
                        aid = row[5]
                        auname = row[6] or actr
                        cat = row[7] or AuditService.derive_event_category(act, row[8])
                        cand = {
                            'id': rec_id,
                            'sequence_number': seq,
                            'investigation_id': row[2] or '',
                            'action': act,
                            'actor_id': aid or '',
                            'actor_username': auname,
                            'event_category': cat,
                            'target_type': row[8] or '',
                            'target_id': row[9] or '',
                            'source_evidence_id': row[10] or '',
                            'details': row[11] or '',
                            'ip_address': row[12] or '',
                            'user_agent': row[13] or '',
                            'status': row[14] or 'SUCCESS',
                            'timestamp': row[15],
                            'prev_hash': prev_h
                        }
                        canonical = canonical_audit_dict(cand)
                        h = compute_audit_hash(canonical)

                        if row[1] != seq or row[16] != prev_h or row[17] != h:
                            conn.execute(text(
                                "UPDATE audit_logs SET sequence_number = :seq, prev_hash = :prev, "
                                "record_hash = :h, hash_algorithm = 'SHA-256', status = :st, "
                                "event_category = :cat, actor_username = :actr WHERE id = :id"
                            ), {
                                'seq': seq, 'prev': prev_h, 'h': h,
                                'st': row[14] or 'SUCCESS', 'cat': cat,
                                'actr': auname, 'id': rec_id
                            })
                        prev_h = h
                    conn.commit()
        except Exception as e:
            if current_app:
                current_app.logger.warning(f"Audit schema migration notice: {e}")

    @staticmethod
    def derive_event_category(action, target_type=None):
        """Automatically classify action into standard event categories."""
        action_lower = (action or '').lower()
        target_lower = (target_type or '').lower()

        if any(k in action_lower for k in ['login', 'logout', 'auth', 'session', 'unauthorized', 'token', 'credential']):
            return 'authentication'
        if any(k in action_lower for k in ['investigation', 'case']):
            return 'investigation'
        if any(k in action_lower for k in ['evidence', 'ingest', 'sha256', 'hash_verify']):
            return 'evidence'
        if any(k in action_lower for k in ['recovery', 'carv']):
            return 'file_recovery'
        if any(k in action_lower for k in ['extract', 'artifact']):
            return 'artifact_extraction'
        if any(k in action_lower for k in ['classif', 'inference', 'model_predict']):
            return 'ai_classification'
        if any(k in action_lower for k in ['explain', 'xai', 'attribution']):
            return 'explainability'
        if any(k in action_lower for k in ['correlat', 'network', 'graph']):
            return 'evidence_correlation'
        if any(k in action_lower for k in ['timeline', 'analyst_note']):
            return 'investigation_timeline'
        if any(k in action_lower for k in ['report', 'export', 'pdf']):
            return 'report_generation'
        if any(k in action_lower for k in ['user', 'profile', 'password', 'security_setting', 'preference', 'setting', 'admin_user']):
            return 'user_management'

        if target_lower in ['auth', 'investigation', 'evidence', 'user', 'timeline']:
            return target_lower

        return 'system'

    @staticmethod
    def resolve_actor_identity(supplied_actor=None):
        """
        Enforce trustworthy actor identity.
        If an authenticated request is active, always use token-verified g.current_user.
        Ignore any conflicting actor specified in client payloads.
        """
        actor_id = None
        actor_username = 'system'
        display_actor = 'system'

        if has_request_context():
            user = getattr(g, 'current_user', None)
            if user:
                actor_id = str(user.id)
                actor_username = user.username
                display_actor = user.username
            elif supplied_actor:
                # E.g., unauthenticated failed login attempt with attempted username
                actor_username = supplied_actor
                display_actor = supplied_actor
        elif supplied_actor:
            actor_username = supplied_actor
            display_actor = supplied_actor

        return actor_id, actor_username, display_actor

    @classmethod
    def log_audit(cls, action, event_category=None, actor=None, target_type=None,
                  target_id=None, investigation_id=None, source_evidence_id=None,
                  details=None, status='SUCCESS', ip_address=None, user_agent=None,
                  session=None):
        """
        Persist a cryptographically chained audit record.
        Thread-safe append-only execution.
        """
        from app import db
        from app.models.models import AuditLog

        db_session = session or db.session

        # 1. Resolve authentic actor identity
        actor_id, actor_username, effective_actor = cls.resolve_actor_identity(actor)

        # 2. Extract network context if available
        if has_request_context():
            if not ip_address:
                ip_address = request.headers.get('X-Forwarded-For', request.remote_addr)
            if not user_agent:
                user_agent = request.headers.get('User-Agent', '')[:250]

        # 3. Derive category & sanitize details
        if not event_category:
            event_category = cls.derive_event_category(action, target_type)

        clean_details = sanitize_data(details)
        details_json_str = json.dumps(clean_details) if clean_details else None

        record_id = str(uuid.uuid4())
        now_utc = datetime.utcnow()

        # 4. Critical Section: compute cryptographic hash-chain link
        with _audit_chain_lock:
            try:
                # Query the latest record to obtain previous hash and sequence number
                last_record = db_session.query(AuditLog).order_by(
                    AuditLog.sequence_number.desc(),
                    AuditLog.timestamp.desc()
                ).first()

                if last_record and last_record.record_hash:
                    prev_hash = last_record.record_hash
                    seq_num = (last_record.sequence_number or 0) + 1
                else:
                    prev_hash = GENESIS_HASH
                    seq_num = 1

                # Canonicalize
                candidate_data = {
                    'id': record_id,
                    'sequence_number': seq_num,
                    'investigation_id': investigation_id,
                    'action': action,
                    'actor_id': actor_id,
                    'actor_username': actor_username,
                    'event_category': event_category,
                    'target_type': target_type,
                    'target_id': target_id,
                    'source_evidence_id': source_evidence_id,
                    'details': details_json_str,
                    'ip_address': ip_address,
                    'user_agent': user_agent,
                    'status': status,
                    'timestamp': now_utc,
                    'prev_hash': prev_hash
                }

                canonical = canonical_audit_dict(candidate_data)
                record_hash = compute_audit_hash(canonical)

                log_entry = AuditLog(
                    id=record_id,
                    sequence_number=seq_num,
                    investigation_id=investigation_id,
                    action=action,
                    actor=effective_actor,
                    actor_id=actor_id,
                    actor_username=actor_username,
                    event_category=event_category,
                    target_type=target_type,
                    target_id=target_id,
                    source_evidence_id=source_evidence_id,
                    details=details_json_str,
                    ip_address=ip_address,
                    user_agent=user_agent,
                    status=status,
                    prev_hash=prev_hash,
                    record_hash=record_hash,
                    hash_algorithm='SHA-256',
                    timestamp=now_utc
                )

                db_session.add(log_entry)
                db_session.commit()
                return log_entry

            except Exception as e:
                db_session.rollback()
                if current_app:
                    current_app.logger.error(f"Audit log creation failed: {e}")
                return None

    @classmethod
    def verify_chain(cls, session=None, investigation_id=None):
        """
        Verify cryptographic hash-chain integrity.
        Traverses records in deterministic sequence order.
        Strictly READ-ONLY.
        """
        from app import db
        from app.models.models import AuditLog

        db_session = session or db.session
        query = db_session.query(AuditLog)
        if investigation_id:
            query = query.filter(AuditLog.investigation_id == investigation_id)

        records = query.order_by(AuditLog.sequence_number.asc(), AuditLog.timestamp.asc()).all()

        total = len(records)
        if total == 0:
            return {
                'success': True,
                'status': 'EMPTY',
                'total_records': 0,
                'valid_records': 0,
                'invalid_records': 0,
                'first_broken_link': None,
                'verification_timestamp': datetime.utcnow().isoformat() + 'Z',
                'hash_algorithm': 'SHA-256',
                'details': 'Audit log is currently empty. No entries to verify.'
            }

        valid_count = 0
        invalid_count = 0
        first_broken = None
        expected_prev_hash = GENESIS_HASH
        prev_seq = 0

        for idx, rec in enumerate(records):
            # Check for sequence gap
            current_seq = rec.sequence_number or (idx + 1)
            if idx > 0 and rec.sequence_number is not None and rec.sequence_number != prev_seq + 1:
                first_broken = {
                    'record_id': rec.id,
                    'sequence_number': current_seq,
                    'index': idx,
                    'reason': f"Sequence gap detected: expected #{prev_seq + 1}, found #{current_seq}",
                    'expected_prev_hash': expected_prev_hash,
                    'actual_prev_hash': rec.prev_hash
                }
                invalid_count = total - valid_count
                return {
                    'success': False,
                    'status': 'INCOMPLETE',
                    'total_records': total,
                    'valid_records': valid_count,
                    'invalid_records': invalid_count,
                    'first_broken_link': first_broken,
                    'verification_timestamp': datetime.utcnow().isoformat() + 'Z',
                    'hash_algorithm': 'SHA-256',
                    'details': f"Chain sequence gap detected at record #{current_seq}."
                }

            # Check prev_hash pointer link
            if idx == 0:
                # First record must point to GENESIS_HASH
                if rec.prev_hash != GENESIS_HASH:
                    first_broken = {
                        'record_id': rec.id,
                        'sequence_number': current_seq,
                        'index': 0,
                        'reason': 'Genesis link invalid: first record does not link to genesis hash',
                        'expected_prev_hash': GENESIS_HASH,
                        'actual_prev_hash': rec.prev_hash
                    }
                    invalid_count = total
                    break
            else:
                if rec.prev_hash != expected_prev_hash:
                    first_broken = {
                        'record_id': rec.id,
                        'sequence_number': current_seq,
                        'index': idx,
                        'reason': 'Hash chain link broken: previous hash does not match predecessor record hash',
                        'expected_prev_hash': expected_prev_hash,
                        'actual_prev_hash': rec.prev_hash
                    }
                    invalid_count = total - valid_count
                    break

            # Recalculate hash from stored canonical values
            canonical = canonical_audit_dict(rec.to_dict())
            recalculated_hash = compute_audit_hash(canonical)

            if recalculated_hash != rec.record_hash:
                first_broken = {
                    'record_id': rec.id,
                    'sequence_number': current_seq,
                    'index': idx,
                    'reason': 'Data tampering detected: record hash mismatch',
                    'expected_hash': recalculated_hash,
                    'actual_hash': rec.record_hash
                }
                invalid_count = total - valid_count
                break

            valid_count += 1
            expected_prev_hash = rec.record_hash
            prev_seq = current_seq

        is_valid = (valid_count == total and first_broken is None)
        status_str = 'VALID' if is_valid else 'INVALID'

        return {
            'success': is_valid,
            'status': status_str,
            'total_records': total,
            'valid_records': valid_count,
            'invalid_records': invalid_count,
            'first_broken_link': first_broken,
            'verification_timestamp': datetime.utcnow().isoformat() + 'Z',
            'hash_algorithm': 'SHA-256',
            'details': 'Cryptographic hash-chain integrity verified.' if is_valid else f"Integrity failure at record #{first_broken.get('sequence_number', '?')}."
        }

    @classmethod
    def get_summary(cls, session=None, investigation_id=None):
        """Aggregate high-level audit metrics and chain status."""
        from app import db
        from app.models.models import AuditLog

        db_session = session or db.session
        query = db_session.query(AuditLog)
        if investigation_id:
            query = query.filter(AuditLog.investigation_id == investigation_id)

        total = query.count()
        investigator_actions = query.filter(AuditLog.actor_id.isnot(None)).count()
        system_actions = query.filter(AuditLog.actor_id.is_(None)).count()
        failed_ops = query.filter(AuditLog.status.in_(['FAILURE', 'FAILED', 'ERROR'])).count()

        # Category breakdown
        category_counts = {}
        all_logs = query.with_entities(AuditLog.event_category).all()
        for (cat,) in all_logs:
            c = cat or 'system'
            category_counts[c] = category_counts.get(c, 0) + 1

        recent = [log.to_dict() for log in query.order_by(
            AuditLog.sequence_number.desc(),
            AuditLog.timestamp.desc()
        ).limit(10).all()]

        verification = cls.verify_chain(session=db_session, investigation_id=investigation_id)

        latest_record = query.order_by(
            AuditLog.sequence_number.desc(),
            AuditLog.timestamp.desc()
        ).first()

        return {
            'success': True,
            'total_events': total,
            'investigator_actions': investigator_actions,
            'system_actions': system_actions,
            'failed_operations': failed_ops,
            'event_categories': category_counts,
            'chain_status': verification['status'],
            'chain_verification': verification,
            'latest_hash': latest_record.record_hash if latest_record else GENESIS_HASH,
            'recent_activities': recent
        }
