"""
ForensicAI — Settings & Investigator Preferences Blueprint
Fully integrated with SQLAlchemy, SQLite, Audit Service, and Role-Based Authorization.
"""
import os
import sys
import uuid
import platform
from datetime import datetime, timedelta
from flask import Blueprint, request, jsonify, g, current_app
from sqlalchemy import text

from app import db
from app.models.models import User, UserPreference, AuditLog, Investigation, Evidence
from app.utils.auth import auth_required, role_required, TOKEN_MAX_AGE
from app.services.audit_service import AuditService

settings_bp = Blueprint('settings', __name__, url_prefix='/api/settings')

# Recognized timezones for validation and clean display
VALID_TIMEZONES = [
    'UTC',
    'America/New_York',
    'America/Chicago',
    'America/Denver',
    'America/Los_Angeles',
    'Europe/London',
    'Europe/Paris',
    'Europe/Berlin',
    'Asia/Kolkata',
    'Asia/Dubai',
    'Asia/Singapore',
    'Asia/Tokyo',
    'Australia/Sydney',
    'Pacific/Auckland',
]

VALID_DATE_FORMATS = ['YYYY-MM-DD', 'DD/MM/YYYY', 'MM/DD/YYYY', 'DD-MM-YYYY']
VALID_THEMES = ['cyber-dark', 'dark-navy', 'high-contrast-dark']
VALID_PAGE_SIZES = [10, 25, 50, 100]


def get_or_create_preferences(user_id: str) -> UserPreference:
    """Safely retrieves or instantiates default user preferences."""
    pref = UserPreference.query.filter_by(user_id=user_id).first()
    if not pref:
        pref = UserPreference(
            id=str(uuid.uuid4()),
            user_id=user_id,
            theme='cyber-dark',
            date_format='YYYY-MM-DD',
            timezone='UTC',
            page_size=25,
            notifications_enabled=True,
            sound_alerts=False,
            export_notifications=True,
            default_dashboard_view='all'
        )
        db.session.add(pref)
        db.session.commit()
    return pref


# ---------------------------------------------------------------------------
# 1. Profile Settings
# ---------------------------------------------------------------------------

@settings_bp.route('/profile', methods=['GET'])
@auth_required
def get_profile():
    """Retrieve the authenticated investigator's profile and permissions."""
    user = g.current_user
    pref = get_or_create_preferences(user.id)

    # Derive role permissions
    is_admin = (user.role == 'admin')
    permissions = [
        "case_read",
        "case_write",
        "evidence_upload",
        "file_carving",
        "artifact_extraction",
        "ai_classification",
        "evidence_correlation",
        "timeline_view",
        "report_generation",
        "audit_view"
    ]
    if is_admin:
        permissions.extend([
            "admin_user_management",
            "admin_system_diagnostics",
            "admin_security_override"
        ])

    return jsonify({
        'success': True,
        'user': user.to_dict(),
        'profile': {
            'id': user.id,
            'username': user.username,
            'full_name': user.full_name,
            'email': user.email,
            'badge_number': user.badge_number,
            'role': user.role,
            'status': user.status,
            'created_at': user.created_at.isoformat() if user.created_at else None,
            'last_login': user.last_login.isoformat() if user.last_login else None,
            'permissions': permissions,
            'is_admin': is_admin,
            'preferences': pref.to_dict(),
        }
    }), 200


@settings_bp.route('/profile', methods=['PUT'])
@auth_required
def update_profile():
    """
    Update authenticated investigator profile.
    Strictly forbids ordinary users from changing their own role or status.
    """
    try:
        user = g.current_user
        data = request.get_json() or {}

        # Anti-privilege escalation check
        if 'role' in data and data['role'] != user.role:
            AuditService.log_audit(
                action='unauthorized_privilege_escalation_attempt',
                event_category='security',
                actor=user.username,
                target_type='user',
                target_id=user.id,
                status='FAILURE',
                details={'attempted_role': data['role'], 'actual_role': user.role}
            )
            return jsonify({
                'success': False,
                'error': 'Forbidden',
                'message': 'Modifying role or administrative privileges through profile settings is forbidden.'
            }), 403

        if 'status' in data and data['status'] != user.status:
            return jsonify({
                'success': False,
                'error': 'Forbidden',
                'message': 'Account status cannot be altered through profile settings.'
            }), 403

        updated_fields = {}

        if 'full_name' in data:
            name_val = str(data['full_name']).strip()
            if name_val:
                user.full_name = name_val
                updated_fields['full_name'] = name_val

        if 'email' in data:
            email_val = str(data['email']).strip().lower()
            if email_val and '@' in email_val:
                user.email = email_val
                updated_fields['email'] = email_val

        if 'badge_number' in data:
            badge_val = str(data['badge_number']).strip()
            user.badge_number = badge_val
            updated_fields['badge_number'] = badge_val

        db.session.commit()

        AuditService.log_audit(
            action='user_profile_updated',
            event_category='user_management',
            actor=user.username,
            target_type='user',
            target_id=user.id,
            status='SUCCESS',
            details=updated_fields
        )

        return jsonify({
            'success': True,
            'message': 'Investigator profile updated successfully.',
            'profile': user.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Profile update failed: {str(e)}'}), 500


# ---------------------------------------------------------------------------
# 2. Preferences Settings
# ---------------------------------------------------------------------------

@settings_bp.route('/preferences', methods=['GET'])
@auth_required
def get_preferences():
    """Retrieve preferences for the authenticated investigator."""
    user = g.current_user
    pref = get_or_create_preferences(user.id)
    return jsonify({
        'success': True,
        'preferences': pref.to_dict(),
        'available_options': {
            'themes': VALID_THEMES,
            'date_formats': VALID_DATE_FORMATS,
            'timezones': VALID_TIMEZONES,
            'page_sizes': VALID_PAGE_SIZES,
        }
    }), 200


@settings_bp.route('/preferences', methods=['PUT'])
@auth_required
def update_preferences():
    """Update preferences for the authenticated investigator."""
    try:
        user = g.current_user
        pref = get_or_create_preferences(user.id)
        data = request.get_json() or {}

        if 'theme' in data:
            val = str(data['theme']).strip()
            if val in VALID_THEMES:
                pref.theme = val

        if 'date_format' in data:
            val = str(data['date_format']).strip()
            if val in VALID_DATE_FORMATS:
                pref.date_format = val

        if 'timezone' in data:
            val = str(data['timezone']).strip()
            if val in VALID_TIMEZONES or val == 'UTC' or '/' in val:
                pref.timezone = val

        if 'page_size' in data:
            try:
                val = int(data['page_size'])
                if val in VALID_PAGE_SIZES or (5 <= val <= 200):
                    pref.page_size = val
            except (ValueError, TypeError):
                pass

        if 'notifications_enabled' in data:
            pref.notifications_enabled = bool(data['notifications_enabled'])

        if 'sound_alerts' in data:
            pref.sound_alerts = bool(data['sound_alerts'])

        if 'export_notifications' in data:
            pref.export_notifications = bool(data['export_notifications'])

        if 'default_dashboard_view' in data:
            val = str(data['default_dashboard_view']).strip()
            if val in ['all', 'recent', 'active']:
                pref.default_dashboard_view = val

        pref.updated_at = datetime.utcnow()
        db.session.commit()

        AuditService.log_audit(
            action='user_preferences_updated',
            event_category='user_management',
            actor=user.username,
            target_type='user_preference',
            target_id=pref.id,
            status='SUCCESS',
            details={
                'theme': pref.theme,
                'timezone': pref.timezone,
                'date_format': pref.date_format,
                'page_size': pref.page_size,
            }
        )

        return jsonify({
            'success': True,
            'message': 'Investigator preferences saved successfully.',
            'preferences': pref.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Preferences update failed: {str(e)}'}), 500


# ---------------------------------------------------------------------------
# 3. Security & Password Settings
# ---------------------------------------------------------------------------

@settings_bp.route('/password', methods=['PUT', 'POST'])
@auth_required
def change_password():
    """Change investigator passphrase with verification and validation."""
    try:
        user = g.current_user
        data = request.get_json() or {}

        current_password = data.get('current_password') or ''
        new_password = data.get('new_password') or ''
        confirm_password = data.get('confirm_password') or new_password

        if not current_password:
            return jsonify({
                'success': False,
                'message': 'Current password is required to authorize the change.'
            }), 400

        if not new_password:
            return jsonify({
                'success': False,
                'message': 'New password cannot be empty.'
            }), 400

        if new_password != confirm_password:
            return jsonify({
                'success': False,
                'message': 'New password and confirmation password do not match.'
            }), 400

        if len(new_password) < 8:
            return jsonify({
                'success': False,
                'message': 'New password must be at least 8 characters long.'
            }), 400

        if not user.check_password(current_password):
            AuditService.log_audit(
                action='user_password_change_failed',
                event_category='user_management',
                actor=user.username,
                target_type='user',
                target_id=user.id,
                status='FAILURE',
                details={'reason': 'Incorrect current password'}
            )
            return jsonify({
                'success': False,
                'message': 'Current password verification failed. Please try again.'
            }), 401

        # Securely hash and update password
        user.set_password(new_password)
        db.session.commit()

        AuditService.log_audit(
            action='user_password_changed',
            event_category='user_management',
            actor=user.username,
            target_type='user',
            target_id=user.id,
            status='SUCCESS',
            details={'status': 'Password successfully changed and re-hashed'}
        )

        return jsonify({
            'success': True,
            'message': 'Password has been successfully updated and re-encrypted.'
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Password change failed: {str(e)}'}), 500


@settings_bp.route('/security', methods=['GET'])
@auth_required
def get_security_info():
    """
    Retrieve current session info and password-change audit history.
    Never exposes passwords, password hashes, or token secrets.
    """
    try:
        user = g.current_user
        ip_addr = request.remote_addr or '127.0.0.1'
        user_agent = request.headers.get('User-Agent', 'Unknown Client')

        # Session validity lifetime
        expires_at = datetime.utcnow() + timedelta(seconds=TOKEN_MAX_AGE)

        # Retrieve password change history from AuditLog
        audit_events = AuditLog.query.filter(
            AuditLog.actor_username == user.username,
            AuditLog.action.in_(['user_password_changed', 'user_password_change_failed'])
        ).order_by(AuditLog.sequence_number.desc()).limit(10).all()

        history = []
        for a in audit_events:
            history.append({
                'id': a.id,
                'action': a.action,
                'status': a.status,
                'timestamp': a.timestamp.isoformat() if a.timestamp else None,
                'ip_address': a.ip_address,
                'sequence_number': a.sequence_number,
                'record_hash': a.record_hash[:16] + '...' if a.record_hash else None
            })

        return jsonify({
            'success': True,
            'session': {
                'username': user.username,
                'role': user.role,
                'status': user.status,
                'client_ip': ip_addr,
                'user_agent': user_agent,
                'session_max_age_days': TOKEN_MAX_AGE // 86400,
                'session_valid_until': expires_at.isoformat(),
                'last_login': user.last_login.isoformat() if user.last_login else None,
            },
            'password_history': history,
            'account_info': {
                'id': user.id,
                'username': user.username,
                'created_at': user.created_at.isoformat() if user.created_at else None,
                'badge_number': user.badge_number,
            }
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# ---------------------------------------------------------------------------
# 4. System Diagnostics & Operational Status
# ---------------------------------------------------------------------------

@settings_bp.route('/system-status', methods=['GET'])
@auth_required
def get_system_status():
    """
    Returns application configuration and backend subsystem diagnostic overview.
    Strictly redacts sensitive configuration values, passwords, and secret keys.
    """
    try:
        # Check SQLite DB connection
        db_connected = False
        db_err = None
        try:
            db.session.execute(text("SELECT 1"))
            db_connected = True
        except Exception as dbe:
            db_err = str(dbe)

        # Directory status check
        folders = {
            'upload': current_app.config.get('UPLOAD_FOLDER'),
            'processed': current_app.config.get('PROCESSED_FOLDER'),
            'recovered': current_app.config.get('RECOVERED_FOLDER'),
            'models': current_app.config.get('MODELS_FOLDER'),
        }
        storage_status = {}
        for name, path in folders.items():
            if path and os.path.exists(path):
                storage_status[name] = {
                    'exists': True,
                    'file_count': len(os.listdir(path)) if os.path.isdir(path) else 0,
                    'writable': os.access(path, os.W_OK)
                }
            else:
                storage_status[name] = {'exists': False, 'file_count': 0, 'writable': False}

        # DB file size check
        db_uri = current_app.config.get('SQLALCHEMY_DATABASE_URI', '')
        db_path = db_uri.replace('sqlite:///', '') if 'sqlite:///' in db_uri else ''
        db_size_kb = 0
        if db_path and os.path.exists(db_path):
            db_size_kb = round(os.path.getsize(db_path) / 1024, 2)

        total_users = User.query.count()
        total_inv = Investigation.query.count()
        total_ev = Evidence.query.count()
        total_aud = AuditLog.query.count()

        return jsonify({
            'success': True,
            'service': {
                'name': 'ForensicAI Backend Core',
                'version': '2.0.0',
                'python_version': platform.python_version(),
                'platform': platform.platform(),
                'server_time_utc': datetime.utcnow().isoformat(),
            },
            'database': {
                'type': 'SQLite 3 / SQLAlchemy',
                'connected': db_connected,
                'file_size_kb': db_size_kb,
                'error': db_err,
                'counts': {
                    'investigators': total_users,
                    'investigations': total_inv,
                    'evidence_files': total_ev,
                    'audit_logs': total_aud,
                }
            },
            'storage': {
                'max_upload_size_mb': current_app.config.get('MAX_CONTENT_LENGTH', 0) // (1024 * 1024),
                'allowed_extensions': sorted(list(current_app.config.get('ALLOWED_EXTENSIONS', []))),
                'directories': storage_status,
            }
        }), 200
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500


# ---------------------------------------------------------------------------
# 5. Administrative Settings & User Management
# ---------------------------------------------------------------------------

@settings_bp.route('/admin/users', methods=['GET'])
@auth_required
def admin_get_users():
    """Retrieve all investigator user accounts (Admin Only)."""
    user = g.current_user
    if user.role != 'admin':
        AuditService.log_audit(
            action='unauthorized_admin_access_attempt',
            event_category='security',
            actor=user.username,
            target_type='admin_panel',
            status='FAILURE',
            details={'endpoint': '/api/settings/admin/users', 'required_role': 'admin', 'actual_role': user.role}
        )
        return jsonify({
            'success': False,
            'error': 'Forbidden',
            'message': 'Access restricted. Administrator privileges required.'
        }), 403

    users = User.query.order_by(User.created_at.asc()).all()
    return jsonify({
        'success': True,
        'users': [u.to_dict() for u in users]
    }), 200


@settings_bp.route('/admin/users', methods=['POST'])
@auth_required
def admin_create_user():
    """Register a new investigator account (Admin Only)."""
    current_admin = g.current_user
    if current_admin.role != 'admin':
        AuditService.log_audit(
            action='unauthorized_admin_access_attempt',
            event_category='security',
            actor=current_admin.username,
            target_type='admin_panel',
            status='FAILURE',
            details={'endpoint': 'POST /api/settings/admin/users', 'required_role': 'admin'}
        )
        return jsonify({
            'success': False,
            'error': 'Forbidden',
            'message': 'Administrator privileges required.'
        }), 403

    try:
        data = request.get_json() or {}
        username = (data.get('username') or '').strip()
        password = data.get('password') or ''
        full_name = (data.get('full_name') or '').strip() or 'Forensic Investigator'
        email = (data.get('email') or '').strip().lower()
        badge_number = (data.get('badge_number') or '').strip() or 'DF-INV'
        role = data.get('role', 'investigator')

        if not username or not password:
            return jsonify({
                'success': False,
                'message': 'Username and password are required credentials.'
            }), 400

        if len(password) < 8:
            return jsonify({
                'success': False,
                'message': 'Password must be at least 8 characters long.'
            }), 400

        if User.query.filter_by(username=username).first():
            return jsonify({
                'success': False,
                'message': f'Username "{username}" is already assigned to another investigator.'
            }), 409

        new_user = User(
            id=str(uuid.uuid4()),
            username=username,
            email=email or f"{username}@forensics.internal",
            full_name=full_name,
            badge_number=badge_number,
            role=role if role in ['investigator', 'admin', 'analyst'] else 'investigator',
            status='active',
            created_at=datetime.utcnow()
        )
        new_user.set_password(password)
        db.session.add(new_user)
        db.session.commit()

        # Seed initial preferences
        get_or_create_preferences(new_user.id)

        AuditService.log_audit(
            action='admin_user_created',
            event_category='user_management',
            actor=current_admin.username,
            target_type='user',
            target_id=new_user.id,
            status='SUCCESS',
            details={'username': username, 'role': new_user.role, 'badge_number': badge_number}
        )

        return jsonify({
            'success': True,
            'message': f'Investigator account "{username}" created successfully.',
            'user': new_user.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Failed to create investigator: {str(e)}'}), 500


@settings_bp.route('/admin/users/<user_id>/status', methods=['PUT'])
@auth_required
def admin_set_user_status(user_id: str):
    """Activate or suspend an investigator account (Admin Only)."""
    current_admin = g.current_user
    if current_admin.role != 'admin':
        AuditService.log_audit(
            action='unauthorized_admin_access_attempt',
            event_category='security',
            actor=current_admin.username,
            target_type='admin_panel',
            status='FAILURE',
            details={'endpoint': f'/api/settings/admin/users/{user_id}/status', 'required_role': 'admin'}
        )
        return jsonify({
            'success': False,
            'error': 'Forbidden',
            'message': 'Administrator privileges required.'
        }), 403

    try:
        target_user = User.query.get(user_id)
        if not target_user:
            return jsonify({'success': False, 'message': 'Investigator not found.'}), 404

        # Prevent admin self-deactivation
        if target_user.id == current_admin.id:
            return jsonify({
                'success': False,
                'message': 'Administrators cannot suspend their own active account.'
            }), 400

        data = request.get_json() or {}
        new_status = data.get('status')
        if new_status not in ['active', 'suspended']:
            return jsonify({
                'success': False,
                'message': 'Invalid status. Must be "active" or "suspended".'
            }), 400

        old_status = target_user.status
        target_user.status = new_status
        db.session.commit()

        AuditService.log_audit(
            action='admin_user_status_changed',
            event_category='user_management',
            actor=current_admin.username,
            target_type='user',
            target_id=target_user.id,
            status='SUCCESS',
            details={
                'username': target_user.username,
                'old_status': old_status,
                'new_status': new_status
            }
        )

        return jsonify({
            'success': True,
            'message': f'Investigator "{target_user.username}" status changed to {new_status}.',
            'user': target_user.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Failed to update user status: {str(e)}'}), 500
