"""
ForensicAI — SQLAlchemy ORM Models
Accurately mapped to SQLite database schema in backend/database/forensics.db.
"""
import os
import uuid
import json
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
from app import db


# ---------------------------------------------------------------------------
# User / Authentication
# ---------------------------------------------------------------------------

class User(db.Model):
    __tablename__ = 'users'

    id            = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username      = db.Column(db.String(100), unique=True, nullable=False, index=True)
    email         = db.Column(db.String(255), nullable=True)
    full_name     = db.Column(db.String(255), nullable=True)
    badge_number  = db.Column(db.String(50), nullable=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role          = db.Column(db.String(50), nullable=False, default='investigator')
    status        = db.Column(db.String(20), nullable=False, default='active')
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    last_login    = db.Column(db.DateTime, nullable=True)

    def set_password(self, password: str):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            'id':           self.id,
            'username':     self.username,
            'email':        self.email,
            'full_name':    self.full_name,
            'badge_number': self.badge_number,
            'role':         self.role,
            'status':       self.status,
            'created_at':   self.created_at.isoformat() if self.created_at else None,
            'last_login':   self.last_login.isoformat() if self.last_login else None,
            'preferences':  self.preferences.to_dict() if getattr(self, 'preferences', None) else None,
        }


# ---------------------------------------------------------------------------
# User Preferences / Settings
# ---------------------------------------------------------------------------

class UserPreference(db.Model):
    __tablename__ = 'user_preferences'

    id                     = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id                = db.Column(db.String(36), db.ForeignKey('users.id'), unique=True, nullable=False, index=True)
    theme                  = db.Column(db.String(50), default='cyber-dark')
    date_format            = db.Column(db.String(50), default='YYYY-MM-DD')
    timezone               = db.Column(db.String(100), default='UTC')
    page_size              = db.Column(db.Integer, default=25)
    notifications_enabled  = db.Column(db.Boolean, default=True)
    sound_alerts           = db.Column(db.Boolean, default=False)
    export_notifications   = db.Column(db.Boolean, default=True)
    default_dashboard_view = db.Column(db.String(50), default='all')
    created_at             = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at             = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = db.relationship('User', backref=db.backref('preferences', uselist=False, cascade='all, delete-orphan'))

    def to_dict(self):
        return {
            'id':                     self.id,
            'user_id':                self.user_id,
            'theme':                  self.theme or 'cyber-dark',
            'date_format':            self.date_format or 'YYYY-MM-DD',
            'timezone':               self.timezone or 'UTC',
            'page_size':              self.page_size or 25,
            'notifications_enabled':  bool(self.notifications_enabled) if self.notifications_enabled is not None else True,
            'sound_alerts':           bool(self.sound_alerts) if self.sound_alerts is not None else False,
            'export_notifications':   bool(self.export_notifications) if self.export_notifications is not None else True,
            'default_dashboard_view': self.default_dashboard_view or 'all',
            'created_at':             self.created_at.isoformat() if self.created_at else None,
            'updated_at':             self.updated_at.isoformat() if self.updated_at else None,
        }


# ---------------------------------------------------------------------------
# Investigation
# ---------------------------------------------------------------------------

class Investigation(db.Model):
    __tablename__ = 'investigations'

    id            = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name          = db.Column(db.String(255), nullable=False)
    case_number   = db.Column(db.String(100), unique=True, nullable=True, index=True)
    description   = db.Column(db.Text, nullable=True)
    investigator  = db.Column(db.String(255), nullable=True)
    status        = db.Column(db.String(50), default='active', index=True)
    priority      = db.Column(db.String(20), default='medium')
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at    = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    closed_at     = db.Column(db.DateTime, nullable=True)

    # Relationships
    evidence_files  = db.relationship('Evidence',          backref='investigation', lazy=True, cascade='all, delete-orphan')
    timeline_events = db.relationship('TimelineEvent',     backref='investigation', lazy=True, cascade='all, delete-orphan')
    audit_logs      = db.relationship('AuditLog',          backref='investigation', lazy=True, cascade='all, delete-orphan')
    correlation_results = db.relationship('CorrelationResult', backref='investigation', lazy=True, cascade='all, delete-orphan')
    network_nodes   = db.relationship('NetworkNode',       backref='investigation', lazy=True, cascade='all, delete-orphan')
    activity_patterns = db.relationship('ActivityPattern', backref='investigation', lazy=True, cascade='all, delete-orphan')
    activity_findings = db.relationship('ActivityFinding', backref='investigation', lazy=True, cascade='all, delete-orphan')
    forensic_reports  = db.relationship('ForensicReport',  backref='investigation', lazy=True, cascade='all, delete-orphan')

    def to_dict(self):
        return {
            'id':           self.id,
            'name':         self.name,
            'case_number':  self.case_number,
            'description':  self.description,
            'investigator': self.investigator,
            'status':       self.status,
            'priority':     self.priority,
            'created_at':   self.created_at.isoformat() if self.created_at else None,
            'updated_at':   self.updated_at.isoformat() if self.updated_at else None,
            'closed_at':    self.closed_at.isoformat() if self.closed_at else None,
        }


# ---------------------------------------------------------------------------
# Evidence
# ---------------------------------------------------------------------------

class Evidence(db.Model):
    __tablename__ = 'evidence'

    id                    = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    investigation_id      = db.Column(db.String(36), db.ForeignKey('investigations.id'), nullable=False, index=True)
    filename              = db.Column(db.String(500), nullable=False)
    original_filename     = db.Column(db.String(500), nullable=True)
    file_path             = db.Column(db.String(1000), nullable=True)
    file_size             = db.Column(db.BigInteger, default=0)
    file_type             = db.Column(db.String(100), nullable=True)
    mime_type             = db.Column(db.String(100), nullable=True)
    sha256_hash           = db.Column(db.String(64), nullable=True, index=True)
    md5_hash              = db.Column(db.String(32), nullable=True)
    file_signature        = db.Column(db.String(100), nullable=True)
    source_platform       = db.Column(db.String(100), nullable=True)
    integrity_verified    = db.Column(db.Boolean, default=False)
    integrity_verified_at = db.Column(db.DateTime, nullable=True)
    status                = db.Column(db.String(50), default='uploaded')
    notes                 = db.Column(db.Text, nullable=True)
    uploaded_at           = db.Column(db.DateTime, default=datetime.utcnow)
    processed_at          = db.Column(db.DateTime, nullable=True)

    # Relationships
    extracted_messages  = db.relationship('ExtractedMessage',  backref='evidence', lazy=True, cascade='all, delete-orphan')
    recovered_artifacts = db.relationship('RecoveredArtifact', backref='evidence', lazy=True, cascade='all, delete-orphan')
    extraction_jobs     = db.relationship('ExtractionJob',     backref='evidence', lazy=True, cascade='all, delete-orphan')
    attachments         = db.relationship('Attachment',        backref='evidence', lazy=True, cascade='all, delete-orphan')

    @property
    def sha256(self):
        return self.sha256_hash

    @sha256.setter
    def sha256(self, val):
        self.sha256_hash = val

    def to_dict(self):
        return {
            'id':                    self.id,
            'investigation_id':      self.investigation_id,
            'filename':              self.filename,
            'file_name':             self.filename,
            'original_filename':     self.original_filename,
            'file_path':             self.file_path,
            'file_size':             self.file_size,
            'file_type':             self.file_type,
            'mime_type':             self.mime_type,
            'sha256':                self.sha256_hash,
            'sha256_hash':           self.sha256_hash,
            'md5_hash':              self.md5_hash,
            'file_signature':        self.file_signature,
            'source_platform':       self.source_platform,
            'integrity_verified':    bool(self.integrity_verified),
            'verified':              bool(self.integrity_verified),
            'integrity_verified_at': self.integrity_verified_at.isoformat() if self.integrity_verified_at else None,
            'status':                self.status,
            'notes':                 self.notes,
            'uploaded_at':           self.uploaded_at.isoformat() if self.uploaded_at else None,
            'processed_at':          self.processed_at.isoformat() if self.processed_at else None,
        }


# ---------------------------------------------------------------------------
# Extracted Messages
# ---------------------------------------------------------------------------

class ExtractedMessage(db.Model):
    __tablename__ = 'extracted_messages'

    id            = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    evidence_id   = db.Column(db.String(36), db.ForeignKey('evidence.id'), nullable=False, index=True)
    platform      = db.Column(db.String(100), nullable=True)
    sender        = db.Column(db.String(500), nullable=True)
    receiver      = db.Column(db.String(500), nullable=True)
    message_text  = db.Column(db.Text, nullable=True)
    message_type  = db.Column(db.String(50), default='text')
    timestamp     = db.Column(db.DateTime, nullable=True)
    thread_id     = db.Column(db.String(200), nullable=True)
    is_deleted    = db.Column(db.Boolean, default=False)
    is_recovered  = db.Column(db.Boolean, default=False)
    metadata_json = db.Column(db.Text, nullable=True)
    extracted_at  = db.Column(db.DateTime, default=datetime.utcnow)

    # Relationships
    classifications = db.relationship('Classification', backref='message', lazy=True, cascade='all, delete-orphan')

    # Compatibility aliases
    @property
    def content(self):
        return self.message_text

    @content.setter
    def content(self, val):
        self.message_text = val

    @property
    def recipient(self):
        return self.receiver

    @recipient.setter
    def recipient(self, val):
        self.receiver = val

    @property
    def message_id(self):
        parsed_meta = {}
        if self.metadata_json:
            try:
                parsed_meta = json.loads(self.metadata_json)
            except Exception:
                parsed_meta = {}
        if isinstance(parsed_meta, dict):
            msg_id = (
                parsed_meta.get('message_id') or
                parsed_meta.get('msg_id') or
                parsed_meta.get('key_id') or
                parsed_meta.get('mid')
            )
            if msg_id:
                return msg_id
        return self.thread_id or self.id

    @property
    def investigation_id(self):
        if self.evidence:
            return self.evidence.investigation_id
        return None

    def to_dict(self):
        parsed_meta = {}
        if self.metadata_json:
            try:
                parsed_meta = json.loads(self.metadata_json)
            except Exception:
                parsed_meta = {'raw': self.metadata_json}

        msg_id = None
        if isinstance(parsed_meta, dict):
            msg_id = (
                parsed_meta.get('message_id') or
                parsed_meta.get('msg_id') or
                parsed_meta.get('key_id') or
                parsed_meta.get('mid')
            )
        if not msg_id:
            msg_id = self.thread_id or self.id

        ev_filename = self.evidence.filename if self.evidence else None
        inv_id = self.evidence.investigation_id if self.evidence else None

        return {
            'id':                     self.id,
            'message_id':             msg_id,
            'evidence_id':            self.evidence_id,
            'source_evidence':        ev_filename or self.evidence_id,
            'evidence_filename':      ev_filename,
            'investigation_id':       inv_id,
            'platform':               self.platform,
            'app_type':               self.platform,
            'sender':                 self.sender,
            'receiver':               self.receiver,
            'recipient':              self.receiver,
            'message_text':           self.message_text,
            'content':                self.message_text,
            'message':                self.message_text,
            'message_type':           self.message_type,
            'timestamp':              self.timestamp.isoformat() if self.timestamp else None,
            'thread_id':              self.thread_id,
            'is_deleted':             bool(self.is_deleted),
            'is_recovered':           bool(self.is_recovered),
            'metadata':               parsed_meta,
            'metadata_json':          self.metadata_json,
            'extracted_at':           self.extracted_at.isoformat() if self.extracted_at else None,
        }


# ---------------------------------------------------------------------------
# Recovered Artifact (File Recovery)
# ---------------------------------------------------------------------------

class RecoveredArtifact(db.Model):
    __tablename__ = 'recovered_artifacts'

    id                 = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    evidence_id        = db.Column(db.String(36), db.ForeignKey('evidence.id'), nullable=False, index=True)
    artifact_type      = db.Column(db.String(100), nullable=True)
    artifact_path      = db.Column(db.String(1000), nullable=True)
    description        = db.Column(db.Text, nullable=True)
    recovery_method    = db.Column(db.String(200), nullable=True)
    confidence_score   = db.Column(db.Float, nullable=True)
    original_timestamp = db.Column(db.DateTime, nullable=True)
    recovered_at       = db.Column(db.DateTime, default=datetime.utcnow)

    # Added migration columns
    file_name          = db.Column(db.Text, nullable=True)
    file_size          = db.Column(db.Integer, nullable=True)
    sha256             = db.Column(db.Text, nullable=True)
    recovery_status    = db.Column(db.Text, nullable=True)
    file_offset        = db.Column(db.Integer, nullable=True)
    validation_status  = db.Column(db.Text, nullable=True)

    @property
    def sha256_hash(self):
        return self.sha256

    @sha256_hash.setter
    def sha256_hash(self, val):
        self.sha256 = val

    @property
    def status(self):
        return self.recovery_status

    @status.setter
    def status(self, val):
        self.recovery_status = val

    def to_dict(self):
        return {
            'id':                 self.id,
            'evidence_id':        self.evidence_id,
            'investigation_id':   self.evidence.investigation_id if self.evidence else None,
            'artifact_type':      self.artifact_type,
            'file_type':          self.artifact_type,
            'artifact_path':      self.artifact_path,
            'file_path':          self.artifact_path,
            'description':        self.description,
            'recovery_method':    self.recovery_method,
            'confidence':         self.confidence_score,
            'confidence_score':   self.confidence_score,
            'original_timestamp': self.original_timestamp.isoformat() if self.original_timestamp else None,
            'recovered_at':       self.recovered_at.isoformat() if self.recovered_at else None,
            'filename':           self.file_name,
            'file_name':          self.file_name,
            'file_size':          self.file_size,
            'size':               self.file_size,
            'sha256':             self.sha256,
            'recovery_status':    self.recovery_status,
            'file_offset':        self.file_offset,
            'offset':             self.file_offset,
            'validation_status':  self.validation_status,
        }


# ---------------------------------------------------------------------------
# Classification (ML Results)
# ---------------------------------------------------------------------------

class Classification(db.Model):
    __tablename__ = 'classifications'

    id                 = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    message_id         = db.Column(db.String(36), db.ForeignKey('extracted_messages.id'), nullable=False, index=True)
    model_name         = db.Column(db.String(200), nullable=True)
    model_version      = db.Column(db.String(50), nullable=True)
    label              = db.Column(db.String(100), nullable=True)
    confidence         = db.Column(db.Float, default=0.0)
    all_scores         = db.Column(db.Text, nullable=True)
    explanation_method = db.Column(db.String(100), nullable=True)
    explanation_data   = db.Column(db.Text, nullable=True)
    classified_at      = db.Column(db.DateTime, default=datetime.utcnow)

    # Compatibility aliases
    @property
    def features_json(self):
        return self.explanation_data

    @features_json.setter
    def features_json(self, val):
        self.explanation_data = val

    @property
    def explanation_json(self):
        return self.explanation_data

    @explanation_json.setter
    def explanation_json(self, val):
        self.explanation_data = val

    @property
    def predicted_category(self):
        return self.label

    @predicted_category.setter
    def predicted_category(self, val):
        self.label = val

    @property
    def created_at(self):
        return self.classified_at

    @created_at.setter
    def created_at(self, val):
        self.classified_at = val

    @property
    def investigation_id(self):
        if self.message and self.message.evidence:
            return self.message.evidence.investigation_id
        return None

    @property
    def evidence_id(self):
        if self.message:
            return self.message.evidence_id
        return None

    def to_dict(self):
        scores = {}
        if self.all_scores:
            try:
                scores = json.loads(self.all_scores)
            except Exception:
                scores = {'raw': self.all_scores}

        explanation = {}
        if self.explanation_data:
            try:
                explanation = json.loads(self.explanation_data)
            except Exception:
                explanation = {'raw': self.explanation_data}

        msg = self.message
        ev = msg.evidence if msg else None
        inv_id = ev.investigation_id if ev else None
        ev_id = msg.evidence_id if msg else None
        ev_filename = ev.filename if ev else None

        msg_custom_id = None
        if msg and msg.metadata_json:
            try:
                m_meta = json.loads(msg.metadata_json)
                msg_custom_id = m_meta.get('message_id') or m_meta.get('msg_id')
            except Exception:
                pass
        if not msg_custom_id and msg:
            msg_custom_id = msg.thread_id or msg.id

        return {
            'id':                       self.id,
            'message_id':               self.message_id,
            'custom_message_id':        msg_custom_id,
            'artifact_id':              self.message_id,
            'investigation_id':         inv_id,
            'evidence_id':              ev_id,
            'source_evidence':          ev_filename or ev_id,
            'source_evidence_id':       ev_id,
            'source_evidence_filename': ev_filename,
            'message_text':             msg.message_text if msg else None,
            'content':                  msg.message_text if msg else None,
            'sender':                   msg.sender if msg else None,
            'receiver':                 msg.receiver if msg else None,
            'platform':                 msg.platform if msg else None,
            'timestamp':                msg.timestamp.isoformat() if (msg and msg.timestamp) else None,
            'model_name':               self.model_name,
            'model_version':            self.model_version,
            'model_used':               self.model_name,
            'label':                    self.label,
            'predicted_category':       self.label,
            'confidence':               self.confidence,
            'confidence_score':         self.confidence,
            'all_scores':               scores,
            'scores':                   scores,
            'explanation_method':       self.explanation_method,
            'explanation_data':         explanation,
            'explanation':              explanation,
            'classified_at':            self.classified_at.isoformat() if self.classified_at else None,
        }


# ---------------------------------------------------------------------------
# Correlation Result
# ---------------------------------------------------------------------------

class CorrelationResult(db.Model):
    __tablename__ = 'correlation_results'

    id                = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    investigation_id  = db.Column(db.String(36), db.ForeignKey('investigations.id'), nullable=False, index=True)
    source_entity     = db.Column(db.String(500), nullable=True)
    target_entity     = db.Column(db.String(500), nullable=True)
    relationship_type = db.Column(db.String(100), nullable=True)
    strength          = db.Column(db.Float, default=1.0)
    confidence        = db.Column(db.Float, default=1.0)
    reason            = db.Column(db.Text, nullable=True)
    evidence_count    = db.Column(db.Integer, default=1)
    details           = db.Column(db.Text, nullable=True)
    computed_at       = db.Column(db.DateTime, default=datetime.utcnow)

    # Compatibility aliases
    @property
    def source(self):
        return self.source_entity

    @property
    def target(self):
        return self.target_entity

    @property
    def weight(self):
        return self.strength

    @property
    def category(self):
        if self.details:
            try:
                d = json.loads(self.details)
                if 'category' in d:
                    return d['category']
            except Exception:
                pass
        return self.relationship_type or 'Communication'

    @category.setter
    def category(self, val):
        d = {}
        if self.details:
            try:
                d = json.loads(self.details)
            except Exception:
                pass
        d['category'] = val
        self.details = json.dumps(d)

    def to_dict(self):
        parsed_details = {}
        if self.details:
            try:
                parsed_details = json.loads(self.details)
            except Exception:
                parsed_details = {'raw': self.details}

        category = parsed_details.get('category') or parsed_details.get('correlation_type') or self.relationship_type
        desc = parsed_details.get('description') or self.reason or f"Correlation between {self.source_entity} and {self.target_entity}"
        explanation = parsed_details.get('relationship_explanation') or parsed_details.get('explanation') or self.reason
        observations = parsed_details.get('supporting_observations') or []
        msg_ids = parsed_details.get('related_message_ids') or parsed_details.get('message_ids') or []
        ev_ids = parsed_details.get('related_evidence_ids') or parsed_details.get('evidence_ids') or []
        participants = parsed_details.get('participants') or []
        nature = parsed_details.get('nature') or ('direct_evidence' if 'direct' in (self.reason or '').lower() else 'inferred_relationship')

        return {
            'id':                       self.id,
            'correlation_id':           self.id,
            'investigation_id':         self.investigation_id,
            'source_entity':            self.source_entity,
            'source':                   self.source_entity,
            'target_entity':            self.target_entity,
            'target':                   self.target_entity,
            'relationship_type':        self.relationship_type,
            'correlation_type':         category,
            'category':                 category,
            'description':              desc,
            'supporting_observations':  observations,
            'observations':             observations,
            'relationship_explanation': explanation,
            'explanation':              explanation,
            'related_message_ids':      msg_ids,
            'message_ids':              msg_ids,
            'related_evidence_ids':     ev_ids,
            'evidence_ids':             ev_ids,
            'participants':             participants,
            'nature':                   nature,
            'is_direct_evidence':       nature == 'direct_evidence',
            'strength':                 self.strength,
            'weight':                   self.strength,
            'confidence':               self.confidence,
            'confidence_score':         self.confidence,
            'reason':                   self.reason,
            'evidence_count':           self.evidence_count,
            'details':                  parsed_details,
            'earliest_timestamp':       parsed_details.get('earliest_timestamp'),
            'latest_timestamp':         parsed_details.get('latest_timestamp'),
            'total_span_minutes':       parsed_details.get('total_span_minutes'),
            'total_span_seconds':       parsed_details.get('total_span_seconds'),
            'response_delay_minutes':   parsed_details.get('response_delay_minutes'),
            'response_delay_seconds':   parsed_details.get('response_delay_seconds'),
            'computed_at':              self.computed_at.isoformat() if self.computed_at else None,
            'created_at':               self.computed_at.isoformat() if self.computed_at else None,
            'timestamp':                self.computed_at.isoformat() if self.computed_at else None,
        }


# ---------------------------------------------------------------------------
# Timeline Event
# ---------------------------------------------------------------------------

class TimelineEvent(db.Model):
    __tablename__ = 'timeline_events'

    id                 = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    investigation_id   = db.Column(db.String(36), db.ForeignKey('investigations.id'), nullable=False, index=True)
    event_type         = db.Column(db.String(100), nullable=True, index=True)
    event_description  = db.Column(db.Text, nullable=True)
    actor              = db.Column(db.String(500), nullable=True)
    target             = db.Column(db.String(500), nullable=True)
    platform           = db.Column(db.String(100), nullable=True)
    source_evidence_id = db.Column(db.String(36), nullable=True)
    timestamp          = db.Column(db.DateTime, nullable=False, index=True)
    metadata_json      = db.Column(db.Text, nullable=True)
    created_at         = db.Column(db.DateTime, default=datetime.utcnow)

    # Compatibility aliases
    @property
    def description(self):
        return self.event_description

    @description.setter
    def description(self, val):
        self.event_description = val

    @property
    def evidence_id(self):
        return self.source_evidence_id

    @evidence_id.setter
    def evidence_id(self, val):
        self.source_evidence_id = val

    @property
    def recorded_at(self):
        return self.created_at

    @recorded_at.setter
    def recorded_at(self, val):
        self.created_at = val

    def derive_category(self):
        t = (self.event_type or '').lower()
        if any(k in t for k in ['upload', 'verified', 'sha256', 'investigation_created', 'evidence_registered']):
            return 'evidence_management'
        if any(k in t for k in ['recovery', 'carve', 'candidate', 'sqlite_table']):
            return 'file_recovery'
        if any(k in t for k in ['extraction', 'message', 'chat', 'communication']):
            return 'artifact_extraction'
        if any(k in t for k in ['classification', 'classifier', 'ai_']):
            return 'ai_classification'
        if any(k in t for k in ['correlation', 'network', 'graph']):
            return 'evidence_correlation'
        if any(k in t for k in ['note', 'analyst', 'review']):
            return 'analyst_activity'
        return 'evidence_management'

    def derive_title(self):
        t = (self.event_type or '').replace('_', ' ').title()
        return t or 'Forensic Event'

    @property
    def category(self):
        if self.metadata_json:
            try:
                meta = json.loads(self.metadata_json)
                if meta.get('category'):
                    return meta.get('category')
            except Exception:
                pass
        return self.derive_category()

    @category.setter
    def category(self, val):
        m = {}
        if self.metadata_json:
            try:
                m = json.loads(self.metadata_json)
            except Exception:
                pass
        m['category'] = val
        self.metadata_json = json.dumps(m)

    @property
    def event_category(self):
        return self.category

    @event_category.setter
    def event_category(self, val):
        self.category = val

    @property
    def title(self):
        if self.metadata_json:
            try:
                meta = json.loads(self.metadata_json)
                if meta.get('title'):
                    return meta.get('title')
            except Exception:
                pass
        return self.derive_title()

    @title.setter
    def title(self, val):
        m = {}
        if self.metadata_json:
            try:
                m = json.loads(self.metadata_json)
            except Exception:
                pass
        m['title'] = val
        self.metadata_json = json.dumps(m)

    @property
    def status(self):
        if self.metadata_json:
            try:
                meta = json.loads(self.metadata_json)
                if meta.get('status'):
                    return meta.get('status')
            except Exception:
                pass
        return 'success'

    def to_dict(self):
        parsed_meta = {}
        if self.metadata_json:
            try:
                parsed_meta = json.loads(self.metadata_json)
            except Exception:
                parsed_meta = {'raw': self.metadata_json}

        cat = parsed_meta.get('category') or self.derive_category()
        title = parsed_meta.get('title') or self.derive_title()
        status = parsed_meta.get('status') or 'success'
        related_id = (
            parsed_meta.get('related_artifact_id') or
            parsed_meta.get('message_id') or
            parsed_meta.get('evidence_id') or
            self.source_evidence_id
        )

        return {
            'id':                     self.id,
            'investigation_id':       self.investigation_id,
            'event_type':             self.event_type,
            'event_category':         cat,
            'category':               cat,
            'title':                  title,
            'status':                 status,
            'event_description':      self.event_description,
            'description':            self.event_description,
            'actor':                  self.actor,
            'target':                 self.target,
            'platform':               self.platform,
            'source_evidence_id':     self.source_evidence_id,
            'evidence_id':            self.source_evidence_id,
            'timestamp':              self.timestamp.isoformat() if self.timestamp else None,
            'recorded_at':            self.created_at.isoformat() if self.created_at else None,
            'created_at':             self.created_at.isoformat() if self.created_at else None,
            'metadata':               parsed_meta,
            'metadata_json':          self.metadata_json,
            'related_artifact_id':    related_id,
        }


# ---------------------------------------------------------------------------
# Network Node (Correlation Graph)
# ---------------------------------------------------------------------------

class NetworkNode(db.Model):
    __tablename__ = 'network_nodes'

    id                    = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    investigation_id      = db.Column(db.String(36), db.ForeignKey('investigations.id'), nullable=False, index=True)
    node_id               = db.Column(db.String(500), nullable=False)
    node_type             = db.Column(db.String(100), nullable=True)
    platform              = db.Column(db.String(100), nullable=True)
    display_name          = db.Column(db.String(500), nullable=True)
    message_count         = db.Column(db.Integer, default=0)
    degree_centrality     = db.Column(db.Float, default=0.0)
    betweenness_centrality= db.Column(db.Float, default=0.0)
    is_suspect            = db.Column(db.Boolean, default=False)
    metadata_json         = db.Column(db.Text, nullable=True)
    created_at            = db.Column(db.DateTime, default=datetime.utcnow)

    # Compatibility alias
    @property
    def label(self):
        return self.display_name or self.node_id

    def to_dict(self):
        parsed_meta = {}
        if self.metadata_json:
            try:
                parsed_meta = json.loads(self.metadata_json)
            except Exception:
                parsed_meta = {'raw': self.metadata_json}

        return {
            'id':                     self.id,
            'investigation_id':       self.investigation_id,
            'node_id':                self.node_id,
            'node_type':              self.node_type,
            'platform':               self.platform,
            'display_name':           self.display_name,
            'label':                  self.display_name or self.node_id,
            'message_count':          self.message_count,
            'degree_centrality':      self.degree_centrality,
            'betweenness_centrality': self.betweenness_centrality,
            'is_suspect':             bool(self.is_suspect),
            'metadata':               parsed_meta,
            'created_at':             self.created_at.isoformat() if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# Forensic Report
# ---------------------------------------------------------------------------

class ForensicReport(db.Model):
    __tablename__ = 'forensic_reports'

    id               = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    investigation_id = db.Column(db.String(36), db.ForeignKey('investigations.id'), nullable=False, index=True)
    report_type      = db.Column(db.String(100), default='complete')
    report_path      = db.Column(db.String(1000), nullable=True)
    report_title     = db.Column(db.String(500), nullable=True)
    filename         = db.Column(db.String(255), nullable=True)
    file_size        = db.Column(db.BigInteger, default=0)
    sha256_hash      = db.Column(db.String(64), nullable=True)
    status           = db.Column(db.String(50), default='completed')
    generated_by     = db.Column(db.String(255), nullable=True)
    summary          = db.Column(db.Text, nullable=True)
    generated_at     = db.Column(db.DateTime, default=datetime.utcnow)

    # Compatibility aliases
    @property
    def file_path(self):
        return self.report_path

    @file_path.setter
    def file_path(self, val):
        self.report_path = val

    @property
    def sha256(self):
        return self.sha256_hash

    @sha256.setter
    def sha256(self, val):
        self.sha256_hash = val

    def to_dict(self):
        return {
            'id':               self.id,
            'investigation_id': self.investigation_id,
            'report_type':      self.report_type,
            'report_path':      self.report_path,
            'file_path':        self.report_path,
            'report_title':     self.report_title,
            'filename':         self.filename or (os.path.basename(self.report_path) if self.report_path else None),
            'file_size':        self.file_size or 0,
            'sha256':           self.sha256_hash,
            'sha256_hash':      self.sha256_hash,
            'status':           self.status or 'completed',
            'generated_by':     self.generated_by,
            'summary':          self.summary,
            'generated_at':     self.generated_at.isoformat() if self.generated_at else None,
        }


# ---------------------------------------------------------------------------
# Audit Log
# ---------------------------------------------------------------------------

class AuditLog(db.Model):
    __tablename__ = 'audit_logs'

    id                 = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    sequence_number    = db.Column(db.Integer, nullable=True, index=True)
    investigation_id   = db.Column(db.String(36), db.ForeignKey('investigations.id'), nullable=True, index=True)
    action             = db.Column(db.String(200), nullable=False, index=True)
    actor              = db.Column(db.String(255), nullable=True, index=True)
    actor_id           = db.Column(db.String(36), nullable=True, index=True)
    actor_username     = db.Column(db.String(255), nullable=True, index=True)
    event_category     = db.Column(db.String(50), nullable=True, index=True)
    target_type        = db.Column(db.String(100), nullable=True)
    target_id          = db.Column(db.String(36), nullable=True)
    source_evidence_id = db.Column(db.String(36), nullable=True, index=True)
    details            = db.Column(db.Text, nullable=True)
    ip_address         = db.Column(db.String(50), nullable=True)
    user_agent         = db.Column(db.String(255), nullable=True)
    status             = db.Column(db.String(20), default='SUCCESS', nullable=False, index=True)
    prev_hash          = db.Column(db.String(64), nullable=True)
    record_hash        = db.Column(db.String(64), nullable=True, index=True)
    hash_algorithm     = db.Column(db.String(30), default='SHA-256', nullable=True)
    timestamp          = db.Column(db.DateTime, default=datetime.utcnow, index=True)

    # Compatibility alias
    @property
    def details_json(self):
        return self.details

    @details_json.setter
    def details_json(self, val):
        self.details = val

    @property
    def action_type(self):
        return self.action

    @action_type.setter
    def action_type(self, val):
        self.action = val

    @property
    def previous_hash(self):
        return self.prev_hash

    @previous_hash.setter
    def previous_hash(self, val):
        self.prev_hash = val

    @property
    def current_hash(self):
        return self.record_hash

    @current_hash.setter
    def current_hash(self, val):
        self.record_hash = val

    @property
    def evidence_id(self):
        return self.source_evidence_id

    @evidence_id.setter
    def evidence_id(self, val):
        self.source_evidence_id = val

    @property
    def recorded_at(self):
        return self.created_at

    @recorded_at.setter
    def recorded_at(self, val):
        self.created_at = val

    def to_dict(self):
        parsed_details = self.details
        if self.details:
            try:
                parsed_details = json.loads(self.details)
            except Exception:
                parsed_details = self.details

        effective_actor = self.actor or self.actor_username or 'system'

        return {
            'id':                 self.id,
            'sequence_number':    self.sequence_number,
            'investigation_id':   self.investigation_id,
            'action':             self.action,
            'action_type':        self.action,
            'actor':              effective_actor,
            'actor_id':           self.actor_id,
            'actor_username':     self.actor_username or effective_actor,
            'event_category':     self.event_category or 'system',
            'target_type':        self.target_type,
            'target_id':          self.target_id,
            'source_evidence_id': self.source_evidence_id,
            'evidence_id':        self.source_evidence_id,
            'details':            parsed_details,
            'details_json':       self.details,
            'ip_address':         self.ip_address,
            'user_agent':         self.user_agent,
            'status':             self.status or 'SUCCESS',
            'prev_hash':          self.prev_hash,
            'previous_hash':      self.prev_hash,
            'record_hash':        self.record_hash,
            'current_hash':       self.record_hash,
            'hash_algorithm':     self.hash_algorithm or 'SHA-256',
            'timestamp':          self.timestamp.isoformat() if self.timestamp else None,
        }


from sqlalchemy import event

@event.listens_for(AuditLog, 'before_insert')
def _audit_log_before_insert(mapper, connection, target):
    if not target.record_hash:
        from app.services.audit_service import (
            GENESIS_HASH, canonical_audit_dict, compute_audit_hash,
            _audit_chain_lock, AuditService
        )
        with _audit_chain_lock:
            if not target.id:
                target.id = str(uuid.uuid4())
            actor_id, actor_username, effective_actor = AuditService.resolve_actor_identity(target.actor)
            if actor_id:
                target.actor_id = actor_id
                target.actor_username = actor_username
                target.actor = effective_actor
            elif not target.actor_username:
                target.actor_username = target.actor or 'system'

            if not target.event_category:
                target.event_category = AuditService.derive_event_category(target.action, target.target_type)

            if not target.status:
                target.status = 'SUCCESS'

            if not target.timestamp:
                target.timestamp = datetime.utcnow()

            from sqlalchemy import text
            row = connection.execute(text(
                "SELECT sequence_number, record_hash FROM audit_logs "
                "WHERE record_hash IS NOT NULL AND sequence_number IS NOT NULL "
                "ORDER BY sequence_number DESC LIMIT 1"
            )).first()

            if row and row[1]:
                target.sequence_number = (row[0] or 0) + 1
                target.prev_hash = row[1]
            else:
                target.sequence_number = 1
                target.prev_hash = GENESIS_HASH

            target.hash_algorithm = 'SHA-256'
            canonical = canonical_audit_dict(target.to_dict())
            target.record_hash = compute_audit_hash(canonical)


# ---------------------------------------------------------------------------
# Activity Pattern
# ---------------------------------------------------------------------------

class ActivityPattern(db.Model):
    __tablename__ = 'activity_patterns'

    id                 = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    investigation_id   = db.Column(db.String(36), db.ForeignKey('investigations.id'), nullable=False, index=True)
    entity             = db.Column(db.String(500), nullable=True)
    platform           = db.Column(db.String(100), nullable=True)
    hour_of_day        = db.Column(db.Integer, nullable=True)
    day_of_week        = db.Column(db.Integer, nullable=True)
    message_count      = db.Column(db.Integer, default=0)
    avg_message_length = db.Column(db.Float, default=0.0)
    anomaly_score      = db.Column(db.Float, default=0.0)
    is_anomalous       = db.Column(db.Boolean, default=False)
    computed_at        = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id':                 self.id,
            'investigation_id':   self.investigation_id,
            'entity':             self.entity,
            'platform':           self.platform,
            'hour_of_day':        self.hour_of_day,
            'day_of_week':        self.day_of_week,
            'message_count':      self.message_count,
            'avg_message_length': self.avg_message_length,
            'anomaly_score':      self.anomaly_score,
            'is_anomalous':       bool(self.is_anomalous),
            'computed_at':        self.computed_at.isoformat() if self.computed_at else None,
        }


# ---------------------------------------------------------------------------
# Activity Finding
# ---------------------------------------------------------------------------

class ActivityFinding(db.Model):
    __tablename__ = 'activity_findings'

    id               = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    investigation_id = db.Column(db.String(36), db.ForeignKey('investigations.id'), nullable=False, index=True)
    finding_type     = db.Column(db.String(100), nullable=True)
    title            = db.Column(db.String(500), nullable=True)
    description      = db.Column(db.Text, nullable=True)
    priority         = db.Column(db.String(50), default='medium')
    confidence       = db.Column(db.Float, default=0.0)
    details          = db.Column(db.Text, nullable=True)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        parsed_details = {}
        if self.details:
            try:
                parsed_details = json.loads(self.details)
            except Exception:
                parsed_details = {'raw': self.details}

        return {
            'id':               self.id,
            'investigation_id': self.investigation_id,
            'finding_type':     self.finding_type,
            'title':            self.title,
            'description':      self.description,
            'priority':         self.priority,
            'confidence':       self.confidence,
            'details':          parsed_details,
            'created_at':       self.created_at.isoformat() if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# Attachment
# ---------------------------------------------------------------------------

class Attachment(db.Model):
    __tablename__ = 'attachments'

    id          = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    message_id  = db.Column(db.String(36), nullable=True)
    evidence_id = db.Column(db.String(36), db.ForeignKey('evidence.id'), nullable=False, index=True)
    filename    = db.Column(db.String(500), nullable=True)
    file_path   = db.Column(db.String(1000), nullable=True)
    file_type   = db.Column(db.String(100), nullable=True)
    file_size   = db.Column(db.BigInteger, default=0)
    sha256_hash = db.Column(db.String(64), nullable=True)
    created_at  = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id':          self.id,
            'message_id':  self.message_id,
            'evidence_id': self.evidence_id,
            'filename':    self.filename,
            'file_path':   self.file_path,
            'file_type':   self.file_type,
            'file_size':   self.file_size,
            'sha256_hash': self.sha256_hash,
            'created_at':  self.created_at.isoformat() if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# Extraction Job
# ---------------------------------------------------------------------------

class ExtractionJob(db.Model):
    __tablename__ = 'extraction_jobs'

    id             = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    evidence_id    = db.Column(db.String(36), db.ForeignKey('evidence.id'), nullable=False, index=True)
    job_type       = db.Column(db.String(100), nullable=True)
    status         = db.Column(db.String(50), default='pending')
    progress       = db.Column(db.Integer, default=0)
    result_summary = db.Column(db.Text, nullable=True)
    error_message  = db.Column(db.Text, nullable=True)
    started_at     = db.Column(db.DateTime, nullable=True)
    completed_at   = db.Column(db.DateTime, nullable=True)
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        summary = {}
        if self.result_summary:
            try:
                summary = json.loads(self.result_summary)
            except Exception:
                summary = {'raw': self.result_summary}

        return {
            'id':             self.id,
            'evidence_id':    self.evidence_id,
            'job_type':       self.job_type,
            'status':         self.status,
            'progress':       self.progress,
            'result_summary': summary,
            'error_message':  self.error_message,
            'started_at':     self.started_at.isoformat() if self.started_at else None,
            'completed_at':   self.completed_at.isoformat() if self.completed_at else None,
            'created_at':     self.created_at.isoformat() if self.created_at else None,
        }


# ---------------------------------------------------------------------------
# ML Model Registry
# ---------------------------------------------------------------------------

class MLModel(db.Model):
    __tablename__ = 'ml_models'

    id               = db.Column(db.String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name             = db.Column(db.String(200), nullable=False)
    version          = db.Column(db.String(50), nullable=True)
    model_type       = db.Column(db.String(100), nullable=True)
    algorithm        = db.Column(db.String(100), nullable=True)
    model_path       = db.Column(db.String(1000), nullable=True)
    accuracy         = db.Column(db.Float, nullable=True)
    precision        = db.Column(db.Float, nullable=True)
    recall           = db.Column(db.Float, nullable=True)
    f1_score         = db.Column(db.Float, nullable=True)
    training_samples = db.Column(db.Integer, default=0)
    is_active        = db.Column(db.Boolean, default=True)
    trained_at       = db.Column(db.DateTime, nullable=True)
    created_at       = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id':               self.id,
            'name':             self.name,
            'version':          self.version,
            'model_type':       self.model_type,
            'algorithm':        self.algorithm,
            'model_path':       self.model_path,
            'accuracy':         self.accuracy,
            'precision':        self.precision,
            'recall':           self.recall,
            'f1_score':         self.f1_score,
            'training_samples': self.training_samples,
            'is_active':        bool(self.is_active),
            'trained_at':       self.trained_at.isoformat() if self.trained_at else None,
            'created_at':       self.created_at.isoformat() if self.created_at else None,
        }
