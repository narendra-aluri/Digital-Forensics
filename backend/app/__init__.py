from flask import Flask, jsonify, request
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from sqlalchemy import text
from datetime import datetime
import logging

db = SQLAlchemy()

def create_app():
    app = Flask(__name__)
    from config import Config
    app.config.from_object(Config)
    Config.init_app(app)

    db.init_app(app)

    # Allow CORS from frontend on localhost and 127.0.0.1 on any port
    CORS(
        app,
        resources={r"/*": {"origins": "*"}},
        supports_credentials=False,
        methods=["GET", "POST", "PUT", "DELETE", "OPTIONS", "HEAD"],
        allow_headers=["Content-Type", "Authorization", "X-Requested-With", "Accept"]
    )

    logging.basicConfig(level=getattr(logging, app.config.get('LOG_LEVEL', 'INFO')))

    # Central authentication guard for all sensitive API endpoints
    @app.before_request
    def enforce_api_authentication():
        # Allow preflight CORS OPTIONS requests
        if request.method == 'OPTIONS':
            return None

        # Whitelist public unauthenticated endpoints
        public_paths = ['/health', '/api/health', '/api/auth/login', '/api/auth/setup-initial']
        if request.path in public_paths or request.path.startswith('/static/'):
            return None

        # Enforce authentication on all /api/ endpoints
        if request.path.startswith('/api/'):
            from app.utils.auth import get_token_from_request, verify_auth_token
            from flask import g
            token = get_token_from_request()
            if not token:
                try:
                    from app.services.audit_service import AuditService
                    AuditService.log_audit(
                        action='unauthorized_access_attempt',
                        event_category='authentication',
                        actor='unauthenticated_client',
                        target_type='api_endpoint',
                        target_id=request.path,
                        status='FAILURE',
                        details={'path': request.path, 'method': request.method, 'reason': 'Missing authorization token'}
                    )
                except Exception:
                    pass
                return jsonify({
                    'success': False,
                    'error': 'Unauthorized',
                    'message': 'Authentication required. Please sign in with authorized investigator credentials.',
                    'code': 'AUTH_REQUIRED'
                }), 401

            user = verify_auth_token(token)
            if not user:
                try:
                    from app.services.audit_service import AuditService
                    AuditService.log_audit(
                        action='session_expired_or_invalid',
                        event_category='authentication',
                        actor='unauthenticated_client',
                        target_type='api_endpoint',
                        target_id=request.path,
                        status='FAILURE',
                        details={'path': request.path, 'method': request.method, 'reason': 'Invalid or expired token'}
                    )
                except Exception:
                    pass
                return jsonify({
                    'success': False,
                    'error': 'Unauthorized',
                    'message': 'Session expired or invalid. Please re-authenticate.',
                    'code': 'INVALID_TOKEN'
                }), 401

            g.current_user = user

    # Health check endpoint for verifying backend status and SQLite database connectivity
    @app.route('/health', methods=['GET'])
    @app.route('/api/health', methods=['GET'])
    def health_check():
        db_status = "connected"
        db_error = None
        try:
            db.session.execute(text("SELECT 1"))
        except Exception as e:
            db_status = "disconnected"
            db_error = str(e)

        return jsonify({
            "status": "healthy" if db_status == "connected" else "unhealthy",
            "backend": "online",
            "database": db_status,
            "database_type": "SQLite 3",
            "database_uri": app.config.get("SQLALCHEMY_DATABASE_URI"),
            "timestamp": datetime.utcnow().isoformat(),
            "error": db_error
        }), 200 if db_status == "connected" else 503

    from app.routes.investigations import investigations_bp
    from app.routes.evidence import evidence_bp
    from app.routes.recovery import recovery_bp
    from app.routes.extraction import extraction_bp
    from app.routes.classification import classification_bp
    from app.routes.correlation import correlation_bp
    from app.routes.timeline import timeline_bp
    from app.routes.activity import activity_bp
    from app.routes.explainability import explainability_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.reports import reports_bp
    from app.routes.audit import audit_bp
    from app.routes.auth import auth_bp
    from app.routes.settings import settings_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(settings_bp)
    app.register_blueprint(investigations_bp)
    app.register_blueprint(evidence_bp)
    app.register_blueprint(recovery_bp)
    app.register_blueprint(extraction_bp)
    app.register_blueprint(classification_bp)
    app.register_blueprint(correlation_bp)
    app.register_blueprint(timeline_bp)
    app.register_blueprint(activity_bp)
    app.register_blueprint(explainability_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(audit_bp)
    app.register_blueprint(audit_bp, url_prefix='/api/audit-logs', name='audit_logs_alias')

    with app.app_context():
        db.create_all()
        try:
            from app.services.audit_service import AuditService
            AuditService.ensure_schema(db.engine)
        except Exception as schema_err:
            app.logger.warning(f"Audit schema migration: {schema_err}")
        # Seed initial investigator account if none exists
        try:
            import os, uuid
            from app.models.models import User
            if User.query.count() == 0:
                init_user = os.environ.get('INITIAL_INVESTIGATOR_USER', 'investigator')
                init_pass = os.environ.get('INITIAL_INVESTIGATOR_PASS', 'Password@123')
                u = User(
                    id=str(uuid.uuid4()),
                    username=init_user,
                    email=f"{init_user}@forensics.internal",
                    full_name='Dr. Sarah Jenkins',
                    badge_number='DF-001',
                    role='investigator',
                    status='active'
                )
                u.set_password(init_pass)
                db.session.add(u)
                db.session.commit()
                app.logger.info(f"Default investigator account initialized: {init_user}")
        except Exception as seed_err:
            app.logger.warning(f"User initialization check: {seed_err}")

    return app
