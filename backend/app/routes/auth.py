import uuid
from datetime import datetime
from flask import Blueprint, request, jsonify, g
from app import db
from app.models.models import User, AuditLog
from app.utils.auth import generate_auth_token, auth_required, role_required
from app.utils.helpers import log_audit

auth_bp = Blueprint('auth', __name__, url_prefix='/api/auth')


@auth_bp.route('/login', methods=['POST'])
def login():
    try:
        data = request.get_json() or {}
        username = (data.get('username') or '').strip()
        password = data.get('password') or ''

        if not username or not password:
            return jsonify({
                'success': False,
                'message': 'Username and password are required credentials.'
            }), 400

        user = User.query.filter_by(username=username).first()

        # Constant-time comparison logic / verify password hash
        if not user or not user.check_password(password):
            log_audit(
                action='auth_login_failed',
                event_category='authentication',
                actor=username,
                target_type='auth',
                status='FAILURE',
                details={'username': username, 'reason': 'Invalid credentials'}
            )
            return jsonify({
                'success': False,
                'message': 'Invalid investigator credentials. Please verify your username and passphrase.'
            }), 401

        if user.status != 'active':
            log_audit(
                action='auth_login_failed',
                event_category='authentication',
                actor=user.username,
                target_type='auth',
                target_id=user.id,
                status='FAILURE',
                details={'username': user.username, 'reason': 'Account suspended or inactive'}
            )
            return jsonify({
                'success': False,
                'message': 'Your investigator account is suspended or inactive. Contact lead examiner.'
            }), 403

        # Update last login
        user.last_login = datetime.utcnow()
        db.session.commit()

        token = generate_auth_token(user)

        log_audit(
            action='auth_login_success',
            event_category='authentication',
            actor=user.username,
            target_type='auth',
            target_id=user.id,
            status='SUCCESS',
            details={'role': user.role, 'full_name': user.full_name}
        )

        return jsonify({
            'success': True,
            'message': f'Authentication successful. Welcome, {user.full_name}.',
            'token': token,
            'user': user.to_dict()
        }), 200

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': f'Authentication service error: {str(e)}'}), 500


@auth_bp.route('/me', methods=['GET'])
@auth_required
def get_current_user():
    """Retrieve the currently authenticated investigator's profile."""
    return jsonify({
        'success': True,
        'user': g.current_user.to_dict()
    }), 200


@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Invalidate session and log audit record."""
    user = getattr(g, 'current_user', None)
    if user:
        log_audit(
            action='auth_logout',
            event_category='authentication',
            actor=user.username,
            target_type='auth',
            target_id=user.id,
            details={'username': user.username, 'role': user.role}
        )
    return jsonify({
        'success': True,
        'message': 'Investigator session terminated successfully.'
    }), 200


@auth_bp.route('/profile', methods=['PUT'])
@auth_required
def update_profile():
    """Update current investigator profile details."""
    try:
        user = g.current_user
        data = request.get_json() or {}

        if 'full_name' in data and data['full_name'].strip():
            user.full_name = data['full_name'].strip()
        if 'email' in data and data['email'].strip():
            user.email = data['email'].strip()
        if 'badge_number' in data and data['badge_number'].strip():
            user.badge_number = data['badge_number'].strip()

        db.session.commit()

        log_audit(
            action='user_profile_updated',
            event_category='user_management',
            actor=user.username,
            target_type='user',
            target_id=user.id,
            details={'full_name': user.full_name, 'email': user.email, 'badge_number': user.badge_number}
        )

        return jsonify({
            'success': True,
            'message': 'Profile updated successfully.',
            'user': user.to_dict()
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@auth_bp.route('/change-password', methods=['POST'])
@auth_required
def change_password():
    """Update investigator account password."""
    try:
        user = g.current_user
        data = request.get_json() or {}
        current_password = data.get('current_password') or ''
        new_password = data.get('new_password') or ''

        if not current_password or not new_password:
            return jsonify({
                'success': False,
                'message': 'Both current_password and new_password are required.'
            }), 400

        if not user.check_password(current_password):
            log_audit(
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
                'message': 'Incorrect current password.'
            }), 401

        user.set_password(new_password)
        db.session.commit()

        log_audit(
            action='user_password_changed',
            event_category='user_management',
            actor=user.username,
            target_type='user',
            target_id=user.id,
            details={'status': 'Password successfully changed'}
        )

        return jsonify({
            'success': True,
            'message': 'Passphrase changed successfully.'
        }), 200
    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500


@auth_bp.route('/setup-initial', methods=['POST'])
def setup_initial():
    """
    Allows creating the first initial investigator account if the database contains no users.
    Once any user exists, this endpoint is permanently locked.
    """
    try:
        user_count = User.query.count()
        if user_count > 0:
            return jsonify({
                'success': False,
                'message': 'Initial setup is already locked. Use an admin account to register additional investigators.'
            }), 403

        data = request.get_json() or {}
        username = (data.get('username') or '').strip()
        password = data.get('password') or ''
        full_name = data.get('full_name') or 'Lead Forensic Examiner'

        if not username or not password:
            return jsonify({
                'success': False,
                'message': 'Username and password are required to initialize the investigator account.'
            }), 400

        user = User(
            id=str(uuid.uuid4()),
            username=username,
            email=data.get('email', f"{username}@forensics.local"),
            full_name=full_name,
            badge_number=data.get('badge_number', 'DF-LEAD-001'),
            role='investigator',
            status='active',
            created_at=datetime.utcnow()
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        token = generate_auth_token(user)

        log_audit(
            action='initial_investigator_created',
            actor=username,
            target_type='user',
            target_id=user.id,
            details={'role': 'investigator', 'username': username}
        )

        return jsonify({
            'success': True,
            'message': 'Initial investigator vault created successfully.',
            'token': token,
            'user': user.to_dict()
        }), 201

    except Exception as e:
        db.session.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
