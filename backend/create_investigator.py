#!/usr/bin/env python
"""
ForensicAI Platform - Investigator Account Creation & Management CLI
Usage:
    python create_investigator.py --username investigator --password Password@123 --name "Dr. Sarah Jenkins"
Or run without arguments to create the default initial investigator or prompt interactively.
"""
import os
import sys
import argparse
import uuid
from datetime import datetime

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app import create_app, db
from app.models.models import User, AuditLog
from app.utils.helpers import log_audit


def create_or_update_investigator(username, password, full_name="Dr. Sarah Jenkins", email=None, role="investigator", badge="DF-001"):
    app = create_app()
    with app.app_context():
        # Ensure database tables exist
        db.create_all()

        if not email:
            email = f"{username}@forensic.internal"

        existing = User.query.filter_by(username=username).first()
        if existing:
            print(f"[*] Updating existing account: {username}")
            existing.set_password(password)
            existing.full_name = full_name
            existing.role = role
            existing.status = 'active'
            db.session.commit()
            print(f"[+] Password and role updated successfully for investigator: {username}")
            return existing

        user = User(
            id=str(uuid.uuid4()),
            username=username,
            email=email,
            full_name=full_name,
            badge_number=badge,
            role=role,
            status='active',
            created_at=datetime.utcnow()
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        log_audit(
            action='create_investigator_cli',
            actor='cli_admin',
            target_type='user',
            target_id=user.id,
            details={'username': username, 'role': role, 'full_name': full_name}
        )

        print(f"[+] Successfully created investigator account:")
        print(f"    - Username:     {user.username}")
        print(f"    - Investigator: {user.full_name}")
        print(f"    - Role:         {user.role}")
        print(f"    - Badge ID:     {user.badge_number}")
        print(f"    - Status:       {user.status}")
        return user


def main():
    parser = argparse.ArgumentParser(description="Manage ForensicAI Investigator Accounts")
    parser.add_argument("--username", "-u", default=os.environ.get("INITIAL_INVESTIGATOR_USER", "investigator"), help="Investigator login username")
    parser.add_argument("--password", "-p", default=os.environ.get("INITIAL_INVESTIGATOR_PASS", "Password@123"), help="Investigator secure password")
    parser.add_argument("--name", "-n", default="Dr. Sarah Jenkins", help="Full name of investigator")
    parser.add_argument("--email", "-e", default=None, help="Email address")
    parser.add_argument("--role", "-r", default="investigator", choices=["investigator", "lead_investigator", "admin"], help="Access control role")
    parser.add_argument("--badge", "-b", default="DF-001", help="Investigator badge number")

    args = parser.parse_args()

    if len(args.password) < 6:
        print("[!] Error: Password must be at least 6 characters long for digital forensics compliance.")
        sys.exit(1)

    create_or_update_investigator(
        username=args.username,
        password=args.password,
        full_name=args.name,
        email=args.email,
        role=args.role,
        badge=args.badge
    )


if __name__ == '__main__':
    main()
