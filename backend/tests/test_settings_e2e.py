"""
ForensicAI — End-to-End Settings & Preferences Verification Suite
Validates:
TEST A – Profile Update & Persistence
TEST B – Password Changes (Success & Failure)
TEST C – Application Preferences (Theme, Timezone, Date Format)
TEST D – User Isolation
TEST E – Role-Based Authorization (Admin vs Investigator)
TEST F – Session Management & Token Expiration
TEST G – Audit Log Cryptographic Integration
TEST H – SQLite Persistence across context restarts
TEST I – Error Handling & Input Validation
TEST J – Frontend API Contract & Security Redaction
"""
import os
import sys
import json
import uuid
import pytest
from datetime import datetime

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app import create_app, db
from app.models.models import User, UserPreference, AuditLog
from app.services.audit_service import AuditService
from app.utils.auth import generate_auth_token


@pytest.fixture(scope='session')
def app():
    """Application configured for settings E2E testing."""
    test_app = create_app()
    test_app.config['TESTING'] = True
    with test_app.app_context():
        # Ensure default investigator exists
        u = User.query.filter_by(username='investigator').first()
        if not u:
            u = User(
                id=str(uuid.uuid4()),
                username='investigator',
                email='investigator@forensics.internal',
                full_name='Dr. Sarah Jenkins',
                badge_number='DF-001',
                role='investigator',
                status='active'
            )
            u.set_password('Password@123')
            db.session.add(u)
            db.session.commit()

        # Ensure admin user exists for authorization tests
        admin = User.query.filter_by(username='sysadmin').first()
        if not admin:
            admin = User(
                id=str(uuid.uuid4()),
                username='sysadmin',
                email='admin@forensics.internal',
                full_name='Chief Forensic Administrator',
                badge_number='DF-ADMIN-001',
                role='admin',
                status='active'
            )
            admin.set_password('AdminSecurePass123!')
            db.session.add(admin)
            db.session.commit()

    return test_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def investigator_headers(app):
    with app.app_context():
        u = User.query.filter_by(username='investigator').first()
        token = generate_auth_token(u)
        return {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }


@pytest.fixture
def admin_headers(app):
    with app.app_context():
        admin = User.query.filter_by(username='sysadmin').first()
        token = generate_auth_token(admin)
        return {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json'
        }


def test_settings_test_a_profile(client, investigator_headers):
    """
    TEST A – Profile:
    Update the investigator profile and verify persistence after refresh.
    Also verify privilege escalation attempt is rejected.
    """
    # 1. Update profile
    update_res = client.put('/api/settings/profile', headers=investigator_headers, json={
        'full_name': 'Dr. Sarah Jenkins, Lead Examiner',
        'email': 'sarah.jenkins@forensics.gov',
        'badge_number': 'DF-LEAD-777'
    })
    assert update_res.status_code == 200
    assert update_res.json.get('success') is True

    # 2. Verify persistence on GET
    get_res = client.get('/api/settings/profile', headers=investigator_headers)
    assert get_res.status_code == 200
    profile = get_res.json.get('profile')
    assert profile['full_name'] == 'Dr. Sarah Jenkins, Lead Examiner'
    assert profile['email'] == 'sarah.jenkins@forensics.gov'
    assert profile['badge_number'] == 'DF-LEAD-777'
    assert profile['role'] == 'investigator'

    # 3. Attempt privilege escalation (ordinary user cannot change role)
    escalate_res = client.put('/api/settings/profile', headers=investigator_headers, json={
        'role': 'admin'
    })
    assert escalate_res.status_code == 403


def test_settings_test_b_password(client, investigator_headers):
    """
    TEST B – Password:
    Test successful and unsuccessful password changes.
    """
    # 1. Incorrect current password -> 401
    fail_res1 = client.put('/api/settings/password', headers=investigator_headers, json={
        'current_password': 'WrongPasswordXYZ',
        'new_password': 'BrandNewPassphrase123!',
        'confirm_password': 'BrandNewPassphrase123!'
    })
    assert fail_res1.status_code == 401

    # 2. Mismatched confirmation password -> 400
    fail_res2 = client.put('/api/settings/password', headers=investigator_headers, json={
        'current_password': 'Password@123',
        'new_password': 'BrandNewPassphrase123!',
        'confirm_password': 'MismatchedPassword'
    })
    assert fail_res2.status_code == 400

    # 3. Too short password (< 8 chars) -> 400
    fail_res3 = client.put('/api/settings/password', headers=investigator_headers, json={
        'current_password': 'Password@123',
        'new_password': 'short',
        'confirm_password': 'short'
    })
    assert fail_res3.status_code == 400

    # 4. Successful password change
    succ_res = client.put('/api/settings/password', headers=investigator_headers, json={
        'current_password': 'Password@123',
        'new_password': 'UpdatedPassphrase456!',
        'confirm_password': 'UpdatedPassphrase456!'
    })
    assert succ_res.status_code == 200
    assert succ_res.json.get('success') is True

    # 5. Verify login with new password
    login_succ = client.post('/api/auth/login', json={
        'username': 'investigator',
        'password': 'UpdatedPassphrase456!'
    })
    assert login_succ.status_code == 200

    # 6. Restore original password for idempotency
    restore_res = client.put('/api/settings/password', headers=investigator_headers, json={
        'current_password': 'UpdatedPassphrase456!',
        'new_password': 'Password@123',
        'confirm_password': 'Password@123'
    })
    assert restore_res.status_code == 200


def test_settings_test_c_preferences(client, investigator_headers):
    """
    TEST C – Preferences:
    Change theme, timezone, and date format; verify persistence.
    """
    # 1. Update preferences
    pref_res = client.put('/api/settings/preferences', headers=investigator_headers, json={
        'theme': 'cyber-dark',
        'timezone': 'America/New_York',
        'date_format': 'DD/MM/YYYY',
        'page_size': 50,
        'notifications_enabled': True,
        'sound_alerts': False,
        'export_notifications': True
    })
    assert pref_res.status_code == 200
    assert pref_res.json.get('success') is True

    # 2. Verify preferences retrieval
    get_res = client.get('/api/settings/preferences', headers=investigator_headers)
    assert get_res.status_code == 200
    prefs = get_res.json.get('preferences')
    assert prefs['timezone'] == 'America/New_York'
    assert prefs['date_format'] == 'DD/MM/YYYY'
    assert prefs['page_size'] == 50
    assert prefs['theme'] == 'cyber-dark'


def test_settings_test_d_user_isolation(app, client, investigator_headers):
    """
    TEST D – User Isolation:
    Attempt to read or update another user's settings. Verify that access is denied / isolated.
    """
    with app.app_context():
        # Create second user
        other_user = User.query.filter_by(username='analyst_isolated').first()
        if not other_user:
            other_user = User(
                id=str(uuid.uuid4()),
                username='analyst_isolated',
                email='analyst@forensics.internal',
                full_name='Isolated Forensic Analyst',
                role='investigator',
                status='active'
            )
            other_user.set_password('AnalystPass123!')
            db.session.add(other_user)
            db.session.commit()

        other_token = generate_auth_token(other_user)
        other_headers = {
            'Authorization': f'Bearer {other_token}',
            'Content-Type': 'application/json'
        }

    # Set distinct preferences for analyst
    client.put('/api/settings/preferences', headers=other_headers, json={
        'timezone': 'Asia/Tokyo',
        'date_format': 'YYYY-MM-DD',
        'page_size': 10
    })

    # Investigator updates preferences with spoofed user_id
    spoof_res = client.put('/api/settings/preferences', headers=investigator_headers, json={
        'user_id': other_user.id,
        'timezone': 'Europe/London'
    })
    assert spoof_res.status_code == 200

    # Verify other_user's preferences remain UNTOUCHED (Asia/Tokyo)
    other_get = client.get('/api/settings/preferences', headers=other_headers)
    assert other_get.json['preferences']['timezone'] == 'Asia/Tokyo'

    # Verify investigator's preferences were the ones updated
    inv_get = client.get('/api/settings/preferences', headers=investigator_headers)
    assert inv_get.json['preferences']['timezone'] == 'Europe/London'


def test_settings_test_e_authorization(client, investigator_headers, admin_headers):
    """
    TEST E – Authorization:
    Verify that ordinary investigators cannot access administrator-only settings.
    Verify that admins CAN access administrator-only settings.
    """
    # 1. Investigator attempts to list users -> 403
    inv_list_res = client.get('/api/settings/admin/users', headers=investigator_headers)
    assert inv_list_res.status_code == 403

    # 2. Investigator attempts to create user -> 403
    inv_create_res = client.post('/api/settings/admin/users', headers=investigator_headers, json={
        'username': 'rogue_examiner',
        'password': 'Password123!'
    })
    assert inv_create_res.status_code == 403

    # 3. Admin lists users -> 200
    admin_list_res = client.get('/api/settings/admin/users', headers=admin_headers)
    assert admin_list_res.status_code == 200
    assert 'users' in admin_list_res.json
    assert len(admin_list_res.json['users']) >= 2

    # 4. Admin creates a new investigator -> 201
    unique_user = f"new_agent_{uuid.uuid4().hex[:6]}"
    admin_create_res = client.post('/api/settings/admin/users', headers=admin_headers, json={
        'username': unique_user,
        'password': 'TempAgentPass123!',
        'full_name': 'Agent Smith',
        'email': f"{unique_user}@forensics.internal",
        'role': 'investigator',
        'badge_number': 'DF-AGT-909'
    })
    assert admin_create_res.status_code == 201
    new_uid = admin_create_res.json['user']['id']

    # 5. Admin suspends the new investigator -> 200
    suspend_res = client.put(f'/api/settings/admin/users/{new_uid}/status', headers=admin_headers, json={
        'status': 'suspended'
    })
    assert suspend_res.status_code == 200
    assert suspend_res.json['user']['status'] == 'suspended'

    # 6. Admin cannot suspend themselves -> 400
    with client.application.app_context():
        admin_obj = User.query.filter_by(username='sysadmin').first()
        self_suspend_res = client.put(f'/api/settings/admin/users/{admin_obj.id}/status', headers=admin_headers, json={
            'status': 'suspended'
        })
        assert self_suspend_res.status_code == 400


def test_settings_test_f_session(client, investigator_headers):
    """
    TEST F – Session:
    Test logout and expired/invalid session handling.
    """
    # 1. Successful logout
    logout_res = client.post('/api/auth/logout', headers=investigator_headers)
    assert logout_res.status_code == 200

    # 2. Request with invalid / forged token -> 401
    bad_headers = {
        'Authorization': 'Bearer forged-invalid-token-xyz',
        'Content-Type': 'application/json'
    }
    unauth_res = client.get('/api/settings/profile', headers=bad_headers)
    assert unauth_res.status_code == 401

    # 3. Request without token -> 401
    no_token_res = client.get('/api/settings/profile')
    assert no_token_res.status_code == 401


def test_settings_test_g_audit_integration(client, investigator_headers):
    """
    TEST G – Audit Integration:
    Verify that settings changes appear in Audit Logs under the correct authenticated actor.
    """
    # Perform profile and preferences updates
    client.put('/api/settings/profile', headers=investigator_headers, json={
        'full_name': 'Dr. Sarah Jenkins - Audit Verified'
    })
    client.put('/api/settings/preferences', headers=investigator_headers, json={
        'timezone': 'UTC'
    })

    # Retrieve audit records for user_management filtered by investigator
    audit_res = client.get('/api/audit/?category=user_management&actor=investigator', headers=investigator_headers)
    assert audit_res.status_code == 200
    logs = audit_res.json.get('logs', [])
    actions = [l['action'] for l in logs]

    assert 'user_profile_updated' in actions
    assert 'user_preferences_updated' in actions

    # Verify actor username is strictly 'investigator'
    for l in logs:
        assert l['actor_username'] == 'investigator'
        assert l['record_hash'] is not None

    # Verify cryptographic hash chain remains valid
    verify_res = client.get('/api/audit/verify', headers=investigator_headers)
    assert verify_res.status_code == 200
    assert verify_res.json.get('status') == 'VALID'


def test_settings_test_h_persistence(app):
    """
    TEST H – Persistence:
    Restart the application context and verify settings remain intact in SQLite.
    """
    # Create an independent fresh application instance
    fresh_app = create_app()
    with fresh_app.app_context():
        u = User.query.filter_by(username='investigator').first()
        assert u is not None
        assert 'Dr. Sarah Jenkins' in u.full_name

        # Verify user preferences persistence
        pref = UserPreference.query.filter_by(user_id=u.id).first()
        assert pref is not None
        assert pref.timezone is not None
        assert pref.date_format is not None


def test_settings_test_i_error_handling(client, investigator_headers, admin_headers):
    """
    TEST I – Error Handling:
    Test invalid inputs, missing fields, and unauthorized requests.
    """
    # 1. Missing password fields -> 400
    res1 = client.put('/api/settings/password', headers=investigator_headers, json={})
    assert res1.status_code == 400

    # 2. Invalid admin user status -> 400
    with client.application.app_context():
        u = User.query.filter_by(username='investigator').first()
        res2 = client.put(f'/api/settings/admin/users/{u.id}/status', headers=admin_headers, json={
            'status': 'invalid_status_enum'
        })
        assert res2.status_code == 400

    # 3. Status change on non-existent user -> 404
    fake_uid = str(uuid.uuid4())
    res3 = client.put(f'/api/settings/admin/users/{fake_uid}/status', headers=admin_headers, json={
        'status': 'active'
    })
    assert res3.status_code == 404


def test_settings_test_j_frontend_contract(client, investigator_headers):
    """
    TEST J – Frontend Integration Contract:
    Verify that security and system-status payloads supply the required UI fields
    without leaking sensitive environment secrets.
    """
    # 1. Security info endpoint
    sec_res = client.get('/api/settings/security', headers=investigator_headers)
    assert sec_res.status_code == 200
    sec_data = sec_res.json
    assert 'session' in sec_data
    assert 'password_history' in sec_data
    assert 'account_info' in sec_data
    assert 'client_ip' in sec_data['session']
    assert 'session_valid_until' in sec_data['session']

    # 2. System status endpoint
    sys_res = client.get('/api/settings/system-status', headers=investigator_headers)
    assert sys_res.status_code == 200
    sys_data = sys_res.json
    assert 'service' in sys_data
    assert 'database' in sys_data
    assert 'storage' in sys_data
    assert sys_data['database']['connected'] is True
    assert 'counts' in sys_data['database']

    # 3. Verify NO sensitive credentials leaked
    raw_text = json.dumps(sys_data)
    assert 'SECRET_KEY' not in raw_text
    assert 'password_hash' not in raw_text
    assert 'forensics-dev-secret-key-2024' not in raw_text
