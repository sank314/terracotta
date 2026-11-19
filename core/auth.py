"""
Invite-only login.

Invites live in the INVITES environment variable, never in the repo:

    INVITES="alice@lab.com:7f3k-29dq,bob@bio.co:x81m-0pza"

Each person signs in with their email + their own code. Remove someone by
deleting their pair and redeploying. ADMIN_EMAILS (comma-separated) can
see the query log at /admin/queries.

For local development only, TERRACOTTA_DEV=1 skips login.
"""

import functools
import hmac
import os

from flask import jsonify, redirect, request, session, url_for


def _parse_invites(raw):
    invites = {}
    for pair in (raw or "").split(","):
        if ":" in pair:
            email, code = pair.split(":", 1)
            email, code = email.strip().lower(), code.strip()
            if email and code:
                invites[email] = code
    return invites


def invites():
    return _parse_invites(os.environ.get("INVITES", ""))


def admin_emails():
    return {e.strip().lower() for e in os.environ.get("ADMIN_EMAILS", "").split(",") if e.strip()}


def dev_mode():
    return os.environ.get("TERRACOTTA_DEV") == "1"


def check_invite(email, code):
    expected = invites().get((email or "").strip().lower())
    if not expected or not code:
        return False
    return hmac.compare_digest(expected.encode(), code.strip().encode())


def current_user():
    if dev_mode():
        return session.get("email") or "dev@localhost"
    email = session.get("email")
    # If an invite is revoked, the session stops working on the next request.
    if email and email in invites():
        return email
    return None


def is_admin():
    user = current_user()
    return bool(user) and (dev_mode() or user in admin_emails())


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login", next=request.path))
        if not is_admin():
            return "Not allowed", 403
        return view(*args, **kwargs)
    return wrapped


def require_login_api():
    """before_request hook for API blueprints (the engines)."""
    if not current_user():
        return jsonify({"error": "login required"}), 401
    return None
