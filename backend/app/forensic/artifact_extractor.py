"""
Artifact Extractor
Extracts messages and structured data from SQLite databases,
JSON exports, synthetic messaging datasets, and ZIP archives.
"""
import os
import json
import uuid
import zipfile
import sqlite3
import logging
import hashlib
from datetime import datetime

logger = logging.getLogger(__name__)


def _sha256(path: str) -> str:
    h = hashlib.sha256()
    try:
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(65536), b''):
                h.update(chunk)
    except Exception:
        pass
    return h.hexdigest()


def _detect_file_type(file_path: str) -> str:
    """Return one of: sqlite, json, zip, pdf, unknown."""
    try:
        with open(file_path, 'rb') as f:
            header = f.read(16)
    except Exception:
        return 'unknown'
    if header[:6] == b'SQLite':
        return 'sqlite'
    if header[:4] == b'PK\x03\x04':
        return 'zip'
    if header[:1] in (b'{', b'[') or header[:3] == b'\xef\xbb\xbf':
        return 'json'
    # Try reading as text JSON
    try:
        with open(file_path, 'r', encoding='utf-8-sig', errors='ignore') as f:
            first = f.read(10).strip()
        if first.startswith('{') or first.startswith('['):
            return 'json'
    except Exception:
        pass
    # Extension fallbacks
    ext = os.path.splitext(file_path)[1].lower()
    if ext in ('.json', '.jsondump'):
        return 'json'
    if ext in ('.db', '.sqlite', '.sqlite3'):
        return 'sqlite'
    if ext in ('.zip', '.tar', '.gz'):
        return 'zip'
    return 'unknown'


def _parse_iso_timestamp(ts_val):
    """Safely parse various datetime formats into a naive UTC datetime."""
    if not ts_val:
        return None
    if isinstance(ts_val, datetime):
        return ts_val.replace(tzinfo=None) if ts_val.tzinfo else ts_val
    if isinstance(ts_val, (int, float)):
        # Epoch seconds or milliseconds
        try:
            val = float(ts_val)
            if val > 1e11:  # Milliseconds
                val /= 1000.0
            return datetime.utcfromtimestamp(val)
        except Exception:
            return None

    s = str(ts_val).strip()
    if not s:
        return None

    # Strip Z or z
    if s.endswith('Z') or s.endswith('z'):
        s_clean = s[:-1]
    else:
        s_clean = s

    for fmt in (
        '%Y-%m-%dT%H:%M:%S.%f',
        '%Y-%m-%dT%H:%M:%S',
        '%Y-%m-%d %H:%M:%S',
        '%Y-%m-%d %H:%M',
        '%Y-%m-%d',
    ):
        try:
            return datetime.strptime(s_clean, fmt)
        except (ValueError, TypeError):
            continue

    try:
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is not None:
            dt = dt.replace(tzinfo=None)
        return dt
    except Exception:
        pass

    return None


# ---------------------------------------------------------------------------
# Synthetic Dataset Detector and Parser
# ---------------------------------------------------------------------------

def _is_synthetic_messaging_json(data) -> bool:
    """
    Detect whether data matches the synthetic messaging dataset structure:
    Top-level: case_id, platform, messages [...]
    Messages: message_id, sender, receiver, timestamp, message
    """
    if not isinstance(data, dict):
        return False
    messages = data.get('messages')
    if not isinstance(messages, list) or len(messages) == 0:
        return False

    first = messages[0]
    if not isinstance(first, dict):
        return False

    if 'message_id' in first and ('message' in first or 'content' in first or 'text' in first):
        return True
    if 'platform' in data and ('sender' in first or 'receiver' in first) and ('message' in first or 'text' in first):
        return True
    if 'case_id' in data and ('sender' in first or 'receiver' in first):
        return True

    return False


def _extract_synthetic_json(data: dict, evidence_id: str, db_session, existing_index: dict) -> tuple:
    """
    Extract from Synthetic Messaging Dataset format.
    Validates required fields, associates evidence_id, thread_id, metadata,
    and applies duplicate-prevention index.
    Returns (messages, new_count).
    """
    from app.models.models import ExtractedMessage
    messages = []
    new_count = 0
    raw_messages = data.get('messages', [])
    platform = str(data.get('platform') or 'Synthetic Messaging Dataset').strip()
    case_id = str(data.get('case_id') or '').strip()

    for idx, item in enumerate(raw_messages):
        if not isinstance(item, dict):
            continue

        msg_id = str(item.get('message_id') or item.get('msg_id') or f"MSG{idx+1:03d}").strip()
        sender = str(item.get('sender') or 'unknown').strip()
        receiver = str(item.get('receiver') or 'unknown').strip()
        text = str(item.get('message') or item.get('content') or item.get('text') or '').strip()
        ts_raw = item.get('timestamp') or item.get('date') or item.get('time')
        dt = _parse_iso_timestamp(ts_raw)

        dup_key_id = ('id', msg_id)
        dup_key_content = ('content', sender, receiver, text, str(dt))

        if dup_key_id in existing_index:
            messages.append(existing_index[dup_key_id])
            continue
        if dup_key_content in existing_index:
            messages.append(existing_index[dup_key_content])
            continue

        meta = {
            'message_id': msg_id,
            'case_id': case_id,
            'platform': platform,
            'original_timestamp': str(ts_raw) if ts_raw else None,
            'source_format': 'synthetic_json'
        }

        m = ExtractedMessage(
            evidence_id=evidence_id,
            platform=platform,
            sender=sender,
            receiver=receiver,
            message_text=text,
            message_type='text',
            timestamp=dt,
            thread_id=msg_id,
            metadata_json=json.dumps(meta)
        )
        db_session.add(m)
        messages.append(m)
        new_count += 1

        existing_index[dup_key_id] = m
        existing_index[dup_key_content] = m

    logger.info(f"Synthetic JSON: extracted {len(messages)} messages ({new_count} new)")
    return messages, new_count


# ---------------------------------------------------------------------------
# Telegram & WhatsApp JSON Parsers
# ---------------------------------------------------------------------------

def _extract_telegram_json(data: dict, evidence_id: str, db_session, existing_index: dict) -> tuple:
    """Extract from Telegram JSON export format."""
    from app.models.models import ExtractedMessage
    messages = []
    new_count = 0
    raw_messages = data.get('messages', [])
    chat_name = data.get('name', 'Unknown')

    for item in raw_messages:
        if not isinstance(item, dict) or item.get('type') != 'message':
            continue
        text = item.get('text', '')
        if isinstance(text, list):
            text = ' '.join(
                p.get('text', '') if isinstance(p, dict) else str(p) for p in text
            )
        msg_id = str(item.get('id') or '')
        sender = str(item.get('from', 'unknown'))
        receiver = str(chat_name)
        dt = _parse_iso_timestamp(item.get('date', ''))

        dup_key_id = ('id', msg_id) if msg_id else None
        dup_key_content = ('content', sender, receiver, text, str(dt))

        if dup_key_id and dup_key_id in existing_index:
            messages.append(existing_index[dup_key_id])
            continue
        if dup_key_content in existing_index:
            messages.append(existing_index[dup_key_content])
            continue

        meta = {
            'msg_id': item.get('id'),
            'message_id': msg_id,
            'forwarded_from': item.get('forwarded_from'),
            'media_type': item.get('media_type'),
            'file': item.get('file'),
            'source_format': 'telegram_json'
        }

        m = ExtractedMessage(
            evidence_id=evidence_id,
            platform='telegram',
            sender=sender,
            receiver=receiver,
            message_text=text,
            message_type='text',
            timestamp=dt,
            thread_id=chat_name,
            metadata_json=json.dumps(meta),
        )
        db_session.add(m)
        messages.append(m)
        new_count += 1

        if dup_key_id:
            existing_index[dup_key_id] = m
        existing_index[dup_key_content] = m

    logger.info(f"Telegram JSON: extracted {len(messages)} messages ({new_count} new)")
    return messages, new_count


def _extract_whatsapp_json(data, evidence_id: str, db_session, existing_index: dict) -> tuple:
    """Extract from WhatsApp JSON export (array of message objects)."""
    from app.models.models import ExtractedMessage
    messages = []
    new_count = 0
    items = data if isinstance(data, list) else data.get('messages', [])

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        msg_id = str(item.get('id') or item.get('message_id') or f"WA-{idx+1:03d}").strip()
        sender = str(item.get('from', item.get('sender', 'unknown'))).strip()
        receiver = str(item.get('to', item.get('receiver', 'unknown'))).strip()
        text = str(item.get('body', item.get('text', item.get('message', '')))).strip()
        msg_type = str(item.get('type', 'text')).strip()
        dt = _parse_iso_timestamp(item.get('timestamp') or item.get('date'))

        dup_key_id = ('id', msg_id)
        dup_key_content = ('content', sender, receiver, text, str(dt))

        if dup_key_id in existing_index:
            messages.append(existing_index[dup_key_id])
            continue
        if dup_key_content in existing_index:
            messages.append(existing_index[dup_key_content])
            continue

        meta = dict(item)
        meta['message_id'] = msg_id
        meta['source_format'] = 'whatsapp_json'

        m = ExtractedMessage(
            evidence_id=evidence_id,
            platform='whatsapp',
            sender=sender,
            receiver=receiver,
            message_text=text,
            message_type=msg_type,
            timestamp=dt,
            thread_id=str(item.get('thread_id', item.get('chat', msg_id))),
            metadata_json=json.dumps(meta),
        )
        db_session.add(m)
        messages.append(m)
        new_count += 1

        existing_index[dup_key_id] = m
        existing_index[dup_key_content] = m

    logger.info(f"WhatsApp JSON: extracted {len(messages)} messages ({new_count} new)")
    return messages, new_count


def _extract_generic_json_data(items: list, evidence_id: str, db_session, platform: str, existing_index: dict) -> tuple:
    """Extract messages from arbitrary JSON arrays."""
    from app.models.models import ExtractedMessage
    messages = []
    new_count = 0

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        msg_id = str(item.get('id') or item.get('message_id') or item.get('mid') or f"GEN-{idx+1:03d}").strip()
        sender = str(item.get('sender') or item.get('from') or item.get('user') or 'unknown').strip()
        receiver = str(item.get('receiver') or item.get('to') or 'unknown').strip()
        text = str(item.get('message') or item.get('content') or item.get('text') or item.get('body') or '').strip()
        if not text and not item.get('type'):
            continue
        msg_type = str(item.get('type', 'text')).strip()
        dt = _parse_iso_timestamp(item.get('timestamp') or item.get('date') or item.get('time'))

        dup_key_id = ('id', msg_id)
        dup_key_content = ('content', sender, receiver, text, str(dt))

        if dup_key_id in existing_index:
            messages.append(existing_index[dup_key_id])
            continue
        if dup_key_content in existing_index:
            messages.append(existing_index[dup_key_content])
            continue

        meta = {
            'message_id': msg_id,
            'source_format': 'generic_json',
            'raw': item
        }

        m = ExtractedMessage(
            evidence_id=evidence_id,
            platform=platform or 'generic',
            sender=sender,
            receiver=receiver,
            message_text=text,
            message_type=msg_type,
            timestamp=dt,
            thread_id=msg_id,
            metadata_json=json.dumps(meta)
        )
        db_session.add(m)
        messages.append(m)
        new_count += 1

        existing_index[dup_key_id] = m
        existing_index[dup_key_content] = m

    logger.info(f"Generic JSON: extracted {len(messages)} messages ({new_count} new)")
    return messages, new_count


# ---------------------------------------------------------------------------
# SQLite extraction helpers
# ---------------------------------------------------------------------------

def _extract_whatsapp_sqlite(conn, evidence_id: str, db_session, existing_index: dict) -> tuple:
    """Extract from WhatsApp msgstore.db schema."""
    from app.models.models import ExtractedMessage
    messages = []
    new_count = 0
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT key_id, key_from_me, key_remote_jid, data, timestamp, media_name "
            "FROM messages ORDER BY timestamp"
        )
        rows = cur.fetchall()
        for row in rows:
            key_id, from_me, remote_jid, data, ts, media_name = row
            try:
                dt = datetime.utcfromtimestamp(ts / 1000.0) if ts else datetime.utcnow()
            except Exception:
                dt = datetime.utcnow()
            sender = 'me' if from_me else str(remote_jid)
            receiver = str(remote_jid) if from_me else 'me'
            msg_type = 'document' if media_name else 'text'
            msg_id = str(key_id or '')
            text = data or ''

            dup_key_id = ('id', msg_id) if msg_id else None
            dup_key_content = ('content', sender, receiver, text, str(dt))

            if dup_key_id and dup_key_id in existing_index:
                messages.append(existing_index[dup_key_id])
                continue
            if dup_key_content in existing_index:
                messages.append(existing_index[dup_key_content])
                continue

            m = ExtractedMessage(
                evidence_id=evidence_id,
                platform='whatsapp',
                sender=sender,
                receiver=receiver,
                message_text=text,
                message_type=msg_type,
                timestamp=dt,
                thread_id=str(remote_jid),
                metadata_json=json.dumps({'key_id': key_id, 'message_id': key_id, 'media_name': media_name}),
            )
            db_session.add(m)
            messages.append(m)
            new_count += 1

            if dup_key_id:
                existing_index[dup_key_id] = m
            existing_index[dup_key_content] = m

        logger.info(f"WhatsApp SQLite: extracted {len(messages)} messages ({new_count} new)")
        return messages, new_count
    except sqlite3.OperationalError as e:
        logger.debug(f"WhatsApp schema not matched: {e}")
        return [], 0


def _extract_telegram_sqlite(conn, evidence_id: str, db_session, existing_index: dict) -> tuple:
    """Extract from Telegram SQLite schema."""
    from app.models.models import ExtractedMessage
    messages = []
    new_count = 0
    cur = conn.cursor()
    try:
        cur.execute(
            "SELECT mid, uid, date, message, media_type FROM messages ORDER BY date"
        )
        rows = cur.fetchall()
        for row in rows:
            mid, uid, ts, text, media_type = row
            try:
                dt = datetime.utcfromtimestamp(ts) if ts else datetime.utcnow()
            except Exception:
                dt = datetime.utcnow()

            msg_id = str(mid or '')
            sender = str(uid)
            receiver = ''
            msg_text = text or ''

            dup_key_id = ('id', msg_id) if msg_id else None
            dup_key_content = ('content', sender, receiver, msg_text, str(dt))

            if dup_key_id and dup_key_id in existing_index:
                messages.append(existing_index[dup_key_id])
                continue
            if dup_key_content in existing_index:
                messages.append(existing_index[dup_key_content])
                continue

            m = ExtractedMessage(
                evidence_id=evidence_id,
                platform='telegram',
                sender=sender,
                receiver=receiver,
                message_text=msg_text,
                message_type='media' if media_type else 'text',
                timestamp=dt,
                thread_id=str(uid),
                metadata_json=json.dumps({'mid': mid, 'message_id': mid, 'media_type': media_type}),
            )
            db_session.add(m)
            messages.append(m)
            new_count += 1

            if dup_key_id:
                existing_index[dup_key_id] = m
            existing_index[dup_key_content] = m

        logger.info(f"Telegram SQLite: extracted {len(messages)} messages ({new_count} new)")
        return messages, new_count
    except sqlite3.OperationalError as e:
        logger.debug(f"Telegram SQLite schema not matched: {e}")
        return [], 0


def _extract_generic_sqlite(conn, evidence_id: str, db_session, existing_index: dict) -> tuple:
    """Generic extraction: dump text columns from tables."""
    from app.models.models import ExtractedMessage
    messages = []
    new_count = 0
    cur = conn.cursor()
    try:
        cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = [r[0] for r in cur.fetchall()]
        for table in tables:
            try:
                cur.execute(f'SELECT * FROM "{table}" LIMIT 500')
                cols = [d[0] for d in cur.description]
                rows = cur.fetchall()
                for row_idx, row in enumerate(rows):
                    text_parts = [str(v) for v, c in zip(row, cols) if isinstance(v, str) and v.strip()]
                    if not text_parts:
                        continue
                    text = ' | '.join(text_parts)
                    msg_id = f"{table}_{row_idx}"
                    dt = datetime.utcnow()

                    dup_key_id = ('id', msg_id)
                    dup_key_content = ('content', 'unknown', 'unknown', text, str(dt))

                    if dup_key_id in existing_index:
                        messages.append(existing_index[dup_key_id])
                        continue
                    if dup_key_content in existing_index:
                        messages.append(existing_index[dup_key_content])
                        continue

                    m = ExtractedMessage(
                        evidence_id=evidence_id,
                        platform='generic',
                        sender='unknown',
                        receiver='unknown',
                        message_text=text,
                        message_type='text',
                        timestamp=dt,
                        thread_id=table,
                        metadata_json=json.dumps({'table': table, 'columns': cols, 'message_id': msg_id}),
                    )
                    db_session.add(m)
                    messages.append(m)
                    new_count += 1

                    existing_index[dup_key_id] = m
                    existing_index[dup_key_content] = m
            except Exception as e:
                logger.debug(f"Generic SQLite table {table} skip: {e}")
    except Exception as e:
        logger.warning(f"Generic SQLite extraction error: {e}")
    logger.info(f"Generic SQLite: extracted {len(messages)} records ({new_count} new)")
    return messages, new_count


# ---------------------------------------------------------------------------
# Main Extractor Class
# ---------------------------------------------------------------------------

class ArtifactExtractor:
    """Extract structured messaging artifacts from forensic evidence files."""

    def extract_artifacts(self, evidence_id: str, db_session) -> dict:
        """
        Parameters
        ----------
        evidence_id : str
            Primary key of the Evidence row.
        db_session : SQLAlchemy db.session

        Returns
        -------
        dict with keys: status, messages_extracted, new_messages_extracted, file_type, details
        """
        from app.models.models import Evidence, ExtractedMessage, TimelineEvent, AuditLog

        evidence = db_session.get(Evidence, evidence_id)
        if not evidence:
            raise ValueError(f"Evidence {evidence_id} not found")

        file_path = evidence.file_path
        if not file_path or not os.path.exists(file_path):
            raise FileNotFoundError(f"Evidence file not found on disk: {file_path}")

        file_type = _detect_file_type(file_path)
        logger.info(f"Artifact extraction started: evidence={evidence_id}, detected_type={file_type}")

        # Build existing index for idempotency across repeated runs
        existing_rows = db_session.query(ExtractedMessage).filter_by(evidence_id=evidence_id).all()
        existing_index = {}
        for row in existing_rows:
            meta = {}
            if row.metadata_json:
                try:
                    meta = json.loads(row.metadata_json)
                except Exception:
                    pass
            msg_id = (
                meta.get('message_id') or meta.get('msg_id') or
                meta.get('key_id') or meta.get('mid') or row.thread_id
            )
            if msg_id:
                existing_index[('id', str(msg_id))] = row
            existing_index[('content', str(row.sender), str(row.receiver), str(row.message_text), str(row.timestamp))] = row

        messages_extracted = []
        new_messages_count = 0
        status = 'completed'
        details = {}

        try:
            if file_type == 'sqlite':
                messages_extracted, new_messages_count, status, details = self._handle_sqlite(
                    file_path, evidence_id, db_session, evidence, existing_index
                )
            elif file_type == 'json':
                messages_extracted, new_messages_count, status, details = self._handle_json(
                    file_path, evidence_id, db_session, existing_index
                )
            elif file_type == 'zip':
                messages_extracted, new_messages_count, status, details = self._handle_zip(
                    file_path, evidence_id, db_session, evidence, existing_index
                )
            else:
                status = 'unsupported'
                details = {'reason': f"File format or signature ({file_type}) not supported for messaging artifact extraction"}
        except Exception as e:
            status = 'error'
            details = {'error': str(e)}
            logger.error(f"Extraction error for evidence {evidence_id}: {e}")

        # If unsupported or fatal error, rollback and return
        if status in ('unsupported', 'error'):
            db_session.rollback()
            return {
                'status': status,
                'messages_extracted': 0,
                'new_messages_extracted': 0,
                'file_type': file_type,
                'details': details,
            }

        # Timeline events: Individual message communication timestamps (preserving original event times)
        for msg_item in messages_extracted:
            if msg_item.timestamp:
                existing_msg_tl = db_session.query(TimelineEvent).filter_by(
                    investigation_id=evidence.investigation_id,
                    source_evidence_id=evidence_id,
                    event_type='message_extracted',
                    actor=msg_item.sender,
                    target=msg_item.receiver,
                    timestamp=msg_item.timestamp
                ).first()
                if not existing_msg_tl:
                    tl_msg = TimelineEvent(
                        id=str(uuid.uuid4()),
                        investigation_id=evidence.investigation_id,
                        event_type='message_extracted',
                        event_description=f"[{msg_item.platform}] {msg_item.sender} -> {msg_item.receiver}: {msg_item.message_text[:120]}",
                        actor=msg_item.sender,
                        target=msg_item.receiver,
                        platform=msg_item.platform,
                        source_evidence_id=evidence_id,
                        timestamp=msg_item.timestamp,
                        metadata_json=json.dumps({
                            'category': 'artifact_extraction',
                            'title': f"{str(msg_item.platform).capitalize()} Message",
                            'message_id': msg_item.id,
                            'sender': msg_item.sender,
                            'receiver': msg_item.receiver,
                            'preview': msg_item.message_text[:140],
                            'status': 'info'
                        })
                    )
                    db_session.add(tl_msg)

        # Timeline event — extraction completed summary (idempotent)
        existing_ext = db_session.query(TimelineEvent).filter_by(
            investigation_id=evidence.investigation_id,
            source_evidence_id=evidence_id,
            event_type='artifact_extraction_completed'
        ).first()
        ext_desc = (
            f"Extracted {len(messages_extracted)} messages ({new_messages_count} new) from "
            f"'{evidence.filename}' (type={file_type}, status={status})"
        )
        ext_meta = {
            'category': 'artifact_extraction',
            'title': 'Artifact Extraction Completed',
            'total_messages': len(messages_extracted),
            'new_messages': new_messages_count,
            'file_type': file_type,
            'status': 'success' if len(messages_extracted) > 0 else 'info',
            'evidence_id': evidence_id
        }
        if existing_ext:
            existing_ext.event_description = ext_desc
            existing_ext.metadata_json = json.dumps(ext_meta)
            existing_ext.timestamp = datetime.utcnow()
        else:
            tl = TimelineEvent(
                id=str(uuid.uuid4()),
                investigation_id=evidence.investigation_id,
                event_type='artifact_extraction_completed',
                event_description=ext_desc,
                actor='system',
                target=evidence.filename,
                platform=evidence.source_platform or file_type,
                source_evidence_id=evidence_id,
                timestamp=datetime.utcnow(),
                metadata_json=json.dumps(ext_meta)
            )
            db_session.add(tl)

        # Audit log entry
        from app.utils.helpers import log_audit
        log_audit(
            action='artifact_extraction_completed',
            event_category='artifact_extraction',
            target_type='evidence',
            target_id=evidence_id,
            investigation_id=evidence.investigation_id,
            source_evidence_id=evidence_id,
            details={
                'total_messages': len(messages_extracted),
                'new_messages': new_messages_count,
                'file_type': file_type,
                'status': status,
            },
            session=db_session
        )

        evidence.status = 'processed'
        evidence.processed_at = datetime.utcnow()

        try:
            db_session.commit()
        except Exception as e:
            db_session.rollback()
            logger.error(f"DB commit error in extraction: {e}")
            raise

        return {
            'status': status,
            'messages_extracted': len(messages_extracted),
            'new_messages_extracted': new_messages_count,
            'file_type': file_type,
            'details': details,
        }

    # ------------------------------------------------------------------

    def _handle_sqlite(self, file_path, evidence_id, db_session, evidence, existing_index):
        try:
            conn = sqlite3.connect(file_path)
            conn.row_factory = sqlite3.Row
        except Exception as e:
            return [], 0, 'error', {'error': f'Cannot open SQLite: {e}'}

        try:
            conn.execute("SELECT count(*) FROM sqlite_master")
        except sqlite3.DatabaseError:
            conn.close()
            return [], 0, 'error', {'error': 'SQLite database appears encrypted or corrupt'}

        messages = []
        new_count = 0

        # 1. WhatsApp schema
        messages, new_count = _extract_whatsapp_sqlite(conn, evidence_id, db_session, existing_index)
        if not messages:
            # 2. Telegram schema
            messages, new_count = _extract_telegram_sqlite(conn, evidence_id, db_session, existing_index)
        if not messages:
            # 3. Generic SQLite
            messages, new_count = _extract_generic_sqlite(conn, evidence_id, db_session, existing_index)

        conn.close()

        if not messages:
            return [], 0, 'no_artifacts', {'reason': 'No recognisable messaging schema or text rows found in SQLite'}

        return messages, new_count, 'completed', {'schema': 'detected'}

    def _handle_json(self, file_path, evidence_id, db_session, existing_index):
        try:
            with open(file_path, 'r', encoding='utf-8-sig', errors='replace') as f:
                content = f.read().strip()
                if content.startswith('\ufeff'):
                    content = content[1:].strip()
                if not content:
                    return [], 0, 'no_artifacts', {'reason': 'JSON file is empty'}
                data = json.loads(content)
        except json.JSONDecodeError as e:
            return [], 0, 'error', {'error': f'Invalid JSON format: {e}'}
        except Exception as e:
            return [], 0, 'error', {'error': f'Unable to read JSON file: {e}'}

        messages = []
        new_count = 0

        # 1. Synthetic messaging dataset: {"case_id": "...", "platform": "...", "messages": [...]}
        if _is_synthetic_messaging_json(data):
            messages, new_count = _extract_synthetic_json(data, evidence_id, db_session, existing_index)
        # 2. Telegram export: {"messages": [...]} where messages have 'type' == 'message'
        elif isinstance(data, dict) and 'messages' in data:
            messages, new_count = _extract_telegram_json(data, evidence_id, db_session, existing_index)
            if not messages and isinstance(data.get('messages'), list):
                messages, new_count = _extract_generic_json_data(
                    data['messages'], evidence_id, db_session, data.get('platform') or 'generic', existing_index
                )
        # 3. List of message objects
        elif isinstance(data, list):
            messages, new_count = _extract_whatsapp_json(data, evidence_id, db_session, existing_index)
            if not messages:
                messages, new_count = _extract_generic_json_data(data, evidence_id, db_session, 'generic', existing_index)

        if not messages:
            return [], 0, 'no_artifacts', {'reason': 'No recognisable messaging artifacts found in JSON export'}

        return messages, new_count, 'completed', {'format': 'json'}

    def _handle_zip(self, file_path, evidence_id, db_session, evidence, existing_index):
        from config import Config
        extract_dir = os.path.join(Config.PROCESSED_FOLDER, evidence_id, 'zip_contents')
        os.makedirs(extract_dir, exist_ok=True)

        all_messages = []
        total_new = 0
        try:
            with zipfile.ZipFile(file_path, 'r') as zf:
                zf.extractall(extract_dir)
        except zipfile.BadZipFile:
            return [], 0, 'error', {'error': 'Bad or corrupt ZIP file'}

        file_count = 0
        for root, _, files in os.walk(extract_dir):
            for fname in files:
                file_count += 1
                fpath = os.path.join(root, fname)
                ft = _detect_file_type(fpath)
                if ft == 'sqlite':
                    try:
                        conn = sqlite3.connect(fpath)
                        msgs, n_count = _extract_whatsapp_sqlite(conn, evidence_id, db_session, existing_index)
                        if not msgs:
                            msgs, n_count = _extract_telegram_sqlite(conn, evidence_id, db_session, existing_index)
                        if not msgs:
                            msgs, n_count = _extract_generic_sqlite(conn, evidence_id, db_session, existing_index)
                        conn.close()
                        all_messages.extend(msgs)
                        total_new += n_count
                    except Exception as e:
                        logger.warning(f"ZIP inner SQLite {fname}: {e}")
                elif ft == 'json':
                    try:
                        with open(fpath, 'r', encoding='utf-8-sig', errors='ignore') as jf:
                            data = json.load(jf)
                        if _is_synthetic_messaging_json(data):
                            msgs, n_count = _extract_synthetic_json(data, evidence_id, db_session, existing_index)
                        elif isinstance(data, dict) and 'messages' in data:
                            msgs, n_count = _extract_telegram_json(data, evidence_id, db_session, existing_index)
                            if not msgs:
                                msgs, n_count = _extract_generic_json_data(data['messages'], evidence_id, db_session, 'generic', existing_index)
                        else:
                            msgs, n_count = _extract_whatsapp_json(data, evidence_id, db_session, existing_index)
                            if not msgs and isinstance(data, list):
                                msgs, n_count = _extract_generic_json_data(data, evidence_id, db_session, 'generic', existing_index)
                        all_messages.extend(msgs)
                        total_new += n_count
                    except Exception as e:
                        logger.warning(f"ZIP inner JSON {fname}: {e}")

        if not all_messages:
            return [], 0, 'no_artifacts', {'reason': 'No recognizable messaging artifacts found inside ZIP archive'}

        return all_messages, total_new, 'completed', {'zip_files_processed': file_count}
