"""Local account, role, and revocable bearer-session operations."""

import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta, timezone
from uuid import UUID

from docmind import db

USERNAME = re.compile(r"^[a-z][a-z0-9_.-]{2,39}$")
ROLE = re.compile(r"^[a-z][a-z0-9_-]{2,39}$")
SESSION_HOURS = 8


def password_hash(password: str) -> str:
    if not 12 <= len(password) <= 128:
        raise ValueError("Password must be 12 to 128 characters")
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1)
    return f"scrypt:16384:8:1:{salt.hex()}:{digest.hex()}"


def verify_password(password: str, stored: str | None) -> bool:
    if not stored:
        return False
    try:
        algorithm, n, r, p, salt, digest = stored.split(":")
        if algorithm != "scrypt":
            return False
        actual = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt),
                                n=int(n), r=int(r), p=int(p))
        return hmac.compare_digest(actual, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def _username(value: str) -> str:
    value = value.strip().lower()
    if not USERNAME.fullmatch(value):
        raise ValueError("Username must be 3 to 40 lowercase letters, numbers, dots, or dashes")
    return value


def create_user(connection, username: str, password: str, roles: list[str]) -> dict:
    username = _username(username)
    if not roles:
        raise ValueError("At least one role is required")
    hashed = password_hash(password)
    found = connection.execute("SELECT id, name FROM roles WHERE name = ANY(%s)",
                               (roles,)).fetchall()
    if {row["name"] for row in found} != set(roles):
        raise ValueError("Unknown role")
    user = connection.execute(
        "INSERT INTO users (external_subject, password_hash) VALUES (%s, %s) "
        "RETURNING id, external_subject, active", (username, hashed)
    ).fetchone()
    for row in found:
        connection.execute("INSERT INTO user_roles (user_id, role_id) VALUES (%s, %s)",
                           (user["id"], row["id"]))
    return {**user, "roles": sorted(roles)}


def get_user(connection, user_id: UUID) -> dict | None:
    user = connection.execute(
        "SELECT id, external_subject, active FROM users WHERE id = %s", (user_id,)
    ).fetchone()
    if user is None:
        return None
    roles = connection.execute(
        """SELECT r.name FROM user_roles ur JOIN roles r ON r.id = ur.role_id
           WHERE ur.user_id = %s ORDER BY r.name""", (user_id,)
    ).fetchall()
    return {**user, "roles": [row["name"] for row in roles]}


def login(connection, username: str, password: str) -> tuple[str, dict] | None:
    user = connection.execute(
        "SELECT id, password_hash, active FROM users WHERE external_subject = %s",
        (username.strip().lower(),),
    ).fetchone()
    if not user or not user["active"] or not verify_password(password, user["password_hash"]):
        return None
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    expires = datetime.now(timezone.utc) + timedelta(hours=SESSION_HOURS)
    connection.execute(
        "INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (%s, %s, %s)",
        (token_hash, user["id"], expires),
    )
    return token, get_user(connection, user["id"])


def user_for_token(connection, token: str) -> dict | None:
    if len(token) > 128:
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    row = connection.execute(
        """SELECT s.user_id FROM sessions s JOIN users u ON u.id = s.user_id
           WHERE s.token_hash = %s AND s.revoked_at IS NULL
             AND s.expires_at > now() AND u.active""",
        (digest,),
    ).fetchone()
    return get_user(connection, row["user_id"]) if row else None


def logout(connection, token: str) -> None:
    connection.execute("UPDATE sessions SET revoked_at = now() WHERE token_hash = %s",
                       (hashlib.sha256(token.encode()).hexdigest(),))


def create_role(connection, name: str) -> dict:
    name = name.strip().lower()
    if not ROLE.fullmatch(name) or name in {"admin", "viewer"}:
        raise ValueError("Role must be a new 3 to 40 character lowercase name")
    return connection.execute("INSERT INTO roles (name) VALUES (%s) RETURNING id, name",
                              (name,)).fetchone()


def add_user_role(connection, user_id: UUID, role_name: str) -> bool:
    return bool(connection.execute(
        """INSERT INTO user_roles (user_id, role_id)
           SELECT u.id, r.id FROM users u CROSS JOIN roles r
           WHERE u.id = %s AND r.name = %s
           ON CONFLICT DO NOTHING RETURNING role_id""", (user_id, role_name)
    ).fetchone())


def grant_document_role(connection, document_id: UUID, role_name: str) -> bool:
    return bool(connection.execute(
        """INSERT INTO document_permissions (document_id, role_id)
           SELECT %s, id FROM roles WHERE name = %s AND name <> 'admin'
           ON CONFLICT DO NOTHING RETURNING role_id""", (document_id, role_name)
    ).fetchone())


def revoke_document_role(connection, document_id: UUID, role_name: str) -> bool:
    return bool(connection.execute(
        """DELETE FROM document_permissions dp USING roles r
           WHERE dp.role_id = r.id AND dp.document_id = %s AND r.name = %s
           RETURNING dp.role_id""", (document_id, role_name)
    ).fetchone())


def list_roles(connection) -> list[dict]:
    return connection.execute("SELECT id, name FROM roles ORDER BY name").fetchall()


def list_document_roles(connection, document_id: UUID) -> list[str]:
    return [row["name"] for row in connection.execute(
        """SELECT r.name FROM document_permissions dp JOIN roles r ON r.id = dp.role_id
           WHERE dp.document_id = %s ORDER BY r.name""", (document_id,)
    ).fetchall()]
