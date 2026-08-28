"""
ResQ-AI: Authentication & Role-Based Access Control Module (STEP 13A)
---------------------------------------------------------------------
Provides secure session-based authentication and role enforcement for:
1. MISSION OPERATOR (mission_operator) - Edge perception & drone AI monitoring.
2. RESCUE COORDINATOR (rescue_coordinator) - Search-and-rescue incident dispatch console.

SECURITY HIGHLIGHTS:
- Uses Werkzeug password hashing (PBKDF2/SHA256) - never stores plaintext passwords.
- Validates roles against strict whitelist.
- Prevents session exposure of sensitive credentials.
"""

from functools import wraps
from typing import Dict, Any, Optional
from flask import session, redirect, url_for, abort, request, render_template
from werkzeug.security import generate_password_hash, check_password_hash


ALLOWED_ROLES = {
    "mission_operator": "Mission Operator",
    "rescue_coordinator": "Rescue Coordinator",
}

DEMO_USERS = [
    {
        "username": "operator",
        "password": "operator123",
        "role": "mission_operator",
        "display_name": "Mission Operator",
    },
    {
        "username": "rescuer",
        "password": "rescuer123",
        "role": "rescue_coordinator",
        "display_name": "Rescue Coordinator",
    },
]


def validate_role(role: str) -> bool:
    """
    Check if a provided role string is an authorized system role.
    """
    return bool(role and role in ALLOWED_ROLES)


def create_demo_users(db_manager) -> None:
    """
    Populate demo accounts in SQLite if they do not exist.
    Passwords are strictly hashed before insertion.
    """
    if db_manager is None:
        return

    for demo in DEMO_USERS:
        existing = db_manager.get_user_by_username(demo["username"])
        if not existing:
            pw_hash = generate_password_hash(demo["password"])
            db_manager.create_user(
                username=demo["username"],
                password_hash=pw_hash,
                role=demo["role"],
                display_name=demo["display_name"],
            )


def authenticate_user(username: str, password: str, db_manager) -> Optional[Dict[str, Any]]:
    """
    Verify user credentials against stored password hashes.
    Returns user dict on success, None on invalid credentials.
    """
    if not username or not password or db_manager is None:
        return None

    user = db_manager.get_user_by_username(username.strip())
    if not user:
        return None

    if check_password_hash(user["password_hash"], password):
        return {
            "id": user["id"],
            "username": user["username"],
            "role": user["role"],
            "display_name": user["display_name"],
        }

    return None


def login_required(f):
    """
    Decorator requiring an active Flask session before accessing protected endpoints.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id"):
            return redirect(url_for("login", next=request.url))
        return f(*args, **kwargs)
    return decorated_function


def role_required(required_role: str):
    """
    Decorator restricting route access to a specific role (e.g. mission_operator or rescue_coordinator).
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login", next=request.url))
            
            user_role = session.get("role")
            if user_role != required_role:
                # Return HTTP 403 Forbidden with clean unauthorized template
                return render_template("unauthorized.html", 
                                       user_role=user_role, 
                                       required_role=required_role), 403
            return f(*args, **kwargs)
        return decorated_function
    return decorator
