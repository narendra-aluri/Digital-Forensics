import logging
from functools import wraps
from datetime import datetime
from flask import request, jsonify, current_app, g
from itsdangerous import URLSafeTimedSerializer, SignatureExpired, BadSignature
from app.models.models import User

logger = logging.getLogger(__name__)

TOKEN_SALT = 'investigator-forensic-auth-salt'
TOKEN_MAX_AGE = 86400 * 7  # 7 days session lifetime


def get_serializer(secret_key: str = None) -> URLSafeTimedSerializer:
    secret = secret_key or current_app.config.get('SECRET_KEY', 'forensics-dev-secret-key-2024')
    return URLSafeTimedSerializer(secret, salt=TOKEN_SALT)


def generate_auth_token(user: User, secret_key: str = None) -> str:
    """Generate a signed cryptographic session token for an authenticated user."""
    s = get_serializer(secret_key)
    payload = {
        'user_id': user.id,
        'username': user.username,
        'role': user.role,
        'issued_at': datetime.utcnow().isoformat()
    }
    return s.dumps(payload)


def verify_auth_token(token: str, secret_key: str = None) -> User:
    """Verify the signed auth token and return the User instance if valid."""
    if not token:
        return None
    s = get_serializer(secret_key)
    try:
        data = s.loads(token, max_age=TOKEN_MAX_AGE)
        user_id = data.get('user_id')
        user = User.query.get(user_id)
        if user and user.status == 'active':
            return user
        return None
    except (SignatureExpired, BadSignature, Exception) as e:
        logger.debug(f"Auth token validation failed: {e}")
        return None


def get_token_from_request() -> str:
    """Extract auth token from Authorization header or cookies."""
    auth_header = request.headers.get('Authorization', '')
    if auth_header.startswith('Bearer '):
        return auth_header.split(' ', 1)[1].strip()
    # Fallback to query parameter or cookie
    token = request.cookies.get('auth_token') or request.args.get('token')
    return token


def auth_required(f):
    """
    Decorator requiring valid investigator authentication for protected API routes.
    Rejects unauthorized requests with HTTP 401 Unauthorized.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # OPTIONS preflight requests for CORS must be allowed through
        if request.method == 'OPTIONS':
            return f(*args, **kwargs)

        token = get_token_from_request()
        if not token:
            return jsonify({
                'success': False,
                'error': 'Unauthorized',
                'message': 'Authentication required. Please sign in with your Investigator credentials.',
                'code': 'AUTH_REQUIRED'
            }), 401

        user = verify_auth_token(token)
        if not user:
            return jsonify({
                'success': False,
                'error': 'Unauthorized',
                'message': 'Invalid, tampered, or expired session. Please re-authenticate.',
                'code': 'INVALID_TOKEN'
            }), 401

        g.current_user = user
        return f(*args, **kwargs)
    return decorated_function


def role_required(*allowed_roles):
    """Decorator requiring a specific role (e.g. investigator, admin)."""
    def decorator(f):
        @wraps(f)
        @auth_required
        def decorated_function(*args, **kwargs):
            user = getattr(g, 'current_user', None)
            if not user or user.role not in allowed_roles:
                return jsonify({
                    'success': False,
                    'error': 'Forbidden',
                    'message': f'Access restricted. Requires one of the following roles: {", ".join(allowed_roles)}',
                    'code': 'INSUFFICIENT_PERMISSIONS'
                }), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator
