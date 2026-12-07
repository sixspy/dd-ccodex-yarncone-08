from __future__ import annotations

import secrets
from typing import Any

from fastapi import HTTPException, Request, Response

from backend.config import LOGIN_PASS, LOGIN_USER, SESSION_COOKIE
from backend.db import row_to_dict, session

_sessions: dict[str, dict[str, Any]] = {}

# 种子账号：络筒一线 + 两名营业（营业账号同样受试样闸约束，不得绕过）。
SEED_USERS: list[tuple[str, str, str]] = [
    (LOGIN_USER, LOGIN_PASS, "络筒一线"),
    ("sales01", "sales01", "营业·赵"),
    ("sales02", "sales02", "营业·钱"),
]


def ensure_seed_user() -> None:
    with session() as conn:
        for username, password, display_name in SEED_USERS:
            row = conn.execute(
                "SELECT id FROM users WHERE username=?", (username,)
            ).fetchone()
            if row:
                continue
            conn.execute(
                "INSERT INTO users(username,password,display_name) VALUES(?,?,?)",
                (username, password, display_name),
            )


def login(username: str, password: str, response: Response) -> dict[str, Any]:
    with session() as conn:
        row = conn.execute(
            "SELECT username,password,display_name FROM users WHERE username=?",
            (username,),
        ).fetchone()
    if not row or row["password"] != password:
        raise HTTPException(status_code=401, detail="账号或口令不符")
    display_name = row["display_name"]
    token = secrets.token_urlsafe(24)
    _sessions[token] = {"username": row["username"], "display_name": display_name}
    response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="lax")
    return {"ok": True, "display_name": display_name}


def logout(response: Response) -> dict[str, bool]:
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


def current_user(request: Request) -> dict[str, Any]:
    token = request.cookies.get(SESSION_COOKIE)
    if not token or token not in _sessions:
        raise HTTPException(status_code=401, detail="请先登录")
    return _sessions[token]


def require_user(request: Request) -> dict[str, Any]:
    return current_user(request)
