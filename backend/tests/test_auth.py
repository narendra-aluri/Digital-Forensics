import os
import sys
import pytest

# Ensure backend directory is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app, db
from app.models.models import User
from app.utils.auth import generate_auth_token, verify_auth_token


@pytest.fixture(scope='module')
def auth_app():
    app = create_app()
    app.config.update({
        'TESTING': True,
        'SQLALCHEMY_DATABASE_URI': 'sqlite:///:memory:',
    })
    with app.app_context():
        db.create_all()
        # Create test investigator
        user = User(
            username='test_investigator',
            full_name='Agent Alex Cross',
            role='investigator',
            status='active'
        )
        user.set_password('SecretPass@123')
        db.session.add(user)
        db.session.commit()
        yield app
        db.drop_all()


@pytest.fixture
def auth_client(auth_app):
    return auth_app.test_client()


def test_auth_login_invalid_credentials(auth_client):
    """Test login rejected with wrong password."""
    res = auth_client.post('/api/auth/login', json={
        'username': 'test_investigator',
        'password': 'WrongPassword999'
    })
    assert res.status_code == 401
    data = res.get_json()
    assert data['success'] is False


def test_auth_login_success(auth_client):
    """Test valid investigator credentials return token and user info."""
    res = auth_client.post('/api/auth/login', json={
        'username': 'test_investigator',
        'password': 'SecretPass@123'
    })
    assert res.status_code == 200
    data = res.get_json()
    assert data['success'] is True
    assert 'token' in data
    assert data['user']['username'] == 'test_investigator'
    assert data['user']['role'] == 'investigator'


def test_protected_endpoint_without_token(auth_client):
    """Test direct access to protected endpoint is rejected with 401."""
    res = auth_client.get('/api/investigations/')
    assert res.status_code == 401
    data = res.get_json()
    assert data['code'] == 'AUTH_REQUIRED'


def test_protected_endpoint_with_valid_token(auth_client):
    """Test access allowed with Bearer token."""
    login_res = auth_client.post('/api/auth/login', json={
        'username': 'test_investigator',
        'password': 'SecretPass@123'
    })
    token = login_res.get_json()['token']

    res = auth_client.get('/api/investigations/', headers={
        'Authorization': f'Bearer {token}'
    })
    assert res.status_code == 200


def test_protected_endpoint_with_tampered_token(auth_client):
    """Test request with forged token is rejected with 401."""
    res = auth_client.get('/api/investigations/', headers={
        'Authorization': 'Bearer forged.token.payload'
    })
    assert res.status_code == 401
    data = res.get_json()
    assert data['code'] == 'INVALID_TOKEN'


def test_health_check_unauthenticated(auth_client):
    """Test health check remains public."""
    res = auth_client.get('/api/health')
    assert res.status_code == 200
    data = res.get_json()
    assert data['status'] == 'healthy'
    assert data['database'] == 'connected'
