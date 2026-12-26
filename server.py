#!/usr/bin/env python3
"""Vidalio AI local MVP server (Python stdlib only).

Demo/local use only: SQLite auth with PBKDF2-hashed passwords and hashed
session tokens. No external APIs, no payments, no social posting.
Run:  python3 backend/server.py   ->  http://localhost:8765
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
import uuid
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = BASE
DB_PATH = os.environ.get("VIDALIO_DB", os.path.normpath(os.path.join(BASE, "..", "database", "vidalio.db")))
PORT = int(os.environ.get("PORT", "8765"))
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

AGENTS = [
    {"id": "video", "name": "Video Agent", "icon": "🎬", "task": "Edit/create Shorts, Reels and long videos", "status": "ready"},
    {"id": "youtube", "name": "YouTube Agent", "icon": "▶️", "task": "Titles, descriptions, upload & schedule queue", "status": "demo queue"},
    {"id": "social", "name": "Social Agent", "icon": "📱", "task": "Instagram / Facebook / TikTok content queue", "status": "demo queue"},
    {"id": "voice", "name": "Voice Agent", "icon": "🎙️", "task": "Voice commands that create agent tasks", "status": "ready"},
    {"id": "business", "name": "Business Agent", "icon": "💼", "task": "Research, writing and digital business tasks", "status": "ready"},
    {"id": "growth", "name": "Growth Agent", "icon": "📈", "task": "Hooks, captions, hashtags and content ideas", "status": "ready"},
]

PLANS = [
    {"id": "free", "name": "Free", "price": 0, "period": "forever",
     "features": ["5 agent tasks / month", "Video editor UI", "1 social queue", "Community support"]},
    {"id": "pro", "name": "Pro", "price": 12, "period": "month",
     "features": ["200 agent tasks / month", "Shorts + Reels templates", "Scheduler queue", "Voice assistant", "Priority support"]},
    {"id": "business", "name": "Business", "price": 39, "period": "month",
     "features": ["Unlimited* agent tasks", "Team workspace", "All platform queues", "Brand kits", "Dedicated support"]},
]


def db():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), 200_000).hex()
    return f"pbkdf2${salt}${digest}"


def check_password(password, stored):
    try:
        _, salt, _ = stored.split("$", 2)
    except ValueError:
        return False
    return hmac.compare_digest(hash_password(password, salt), stored)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def now():
    return int(time.time())


def init_db():
    with db() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users(
              id TEXT PRIMARY KEY, name TEXT, email TEXT UNIQUE NOT NULL,
              password_hash TEXT NOT NULL, plan TEXT DEFAULT 'free', created_at INTEGER);
            CREATE TABLE IF NOT EXISTS sessions(
              token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL, created_at INTEGER);
            CREATE TABLE IF NOT EXISTS tasks(
              id TEXT PRIMARY KEY, user_id TEXT NOT NULL, agent TEXT, type TEXT DEFAULT 'task',
              title TEXT NOT NULL, details TEXT DEFAULT '', platform TEXT DEFAULT '',
              scheduled_for TEXT DEFAULT '', status TEXT DEFAULT 'queued',
              created_at INTEGER, updated_at INTEGER);
            """
        )
        # Demo account (documented in README; local demo only).
        if not conn.execute("SELECT 1 FROM users WHERE email=?", ("demo@vidalio.ai",)).fetchone():
            uid = uuid.uuid4().hex
            conn.execute(
                "INSERT INTO users VALUES (?,?,?,?,?,?)",
                (uid, "Demo Creator", "demo@vidalio.ai", hash_password("demo1234"), "pro", now()),
            )
            seed = [
                ("video", "render", "Make a 30s discipline Short", "Hook first 2 seconds, captions, 1080x1920", "YouTube", "", "queued"),
                ("social", "schedule", "Save Money poster + reel", "Yellow-man pattern, caption ready", "Instagram", "", "scheduled"),
                ("growth", "task", "10 hooks for business vs job", "English, comment question at end", "", "", "done"),
            ]
            for agent, typ, title, details, platform, sched, status in seed:
                conn.execute(
                    "INSERT INTO tasks VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (uuid.uuid4().hex, uid, agent, typ, title, details, platform, sched, status, now(), now()),
                )


def public_user(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"], "plan": row["plan"]}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def log_message(self, fmt, *args):  # quieter logs
        pass

    # ---------- helpers ----------
    def send_json(self, obj, code=200):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_json(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 1_000_000:
            raise ValueError("body too large")
        raw = self.rfile.read(length) if length else b"{}"
        return json.loads(raw or b"{}")

    def current_user(self):
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return None
        with db() as conn:
            return conn.execute(
                "SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?",
                (token_hash(auth[7:].strip()),),
            ).fetchone()

    def require_user(self):
        user = self.current_user()
        if not user:
            self.send_json({"ok": False, "error": "Login required"}, 401)
        return user

    def new_session(self, user_id):
        token = secrets.token_urlsafe(32)
        with db() as conn:
            conn.execute("INSERT INTO sessions VALUES (?,?,?)", (token_hash(token), user_id, now()))
        return token

    # ---------- routes ----------
    def do_GET(self):
        path = urlparse(self.path).path
        try:
            if path == "/api/health":
                return self.send_json({"ok": True, "app": "Vidalio AI", "version": "0.2-mvp", "mode": "local-demo"})
            if path == "/api/agents":
                return self.send_json({"ok": True, "agents": AGENTS})
            if path == "/api/plans":
                return self.send_json({"ok": True, "plans": PLANS, "note": "Demo checkout only - no real payment"})
            if path == "/api/me":
                user = self.require_user()
                if user:
                    return self.send_json({"ok": True, "user": public_user(user)})
                return
            if path == "/api/tasks":
                user = self.require_user()
                if not user:
                    return
                with db() as conn:
                    rows = conn.execute(
                        "SELECT * FROM tasks WHERE user_id=? ORDER BY created_at DESC", (user["id"],)
                    ).fetchall()
                return self.send_json({"ok": True, "tasks": [dict(r) for r in rows]})
            if path == "/api/stats":
                user = self.require_user()
                if not user:
                    return
                with db() as conn:
                    rows = conn.execute(
                        "SELECT status, COUNT(*) c FROM tasks WHERE user_id=? GROUP BY status", (user["id"],)
                    ).fetchall()
                stats = {r["status"]: r["c"] for r in rows}
                stats["total"] = sum(stats.values())
                return self.send_json({"ok": True, "stats": stats, "plan": user["plan"]})
            if path.startswith("/api/"):
                return self.send_json({"ok": False, "error": "Not found"}, 404)
            if path == "/":
                self.path = "/index.html"
            return super().do_GET()
        except Exception as exc:  # keep API errors JSON-shaped
            return self.send_json({"ok": False, "error": str(exc)}, 500)

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            data = self.read_json()
            if path == "/api/auth/register":
                name = str(data.get("name", "")).strip()[:80]
                email = str(data.get("email", "")).strip().lower()
                password = str(data.get("password", ""))
                if not EMAIL_RE.match(email):
                    return self.send_json({"ok": False, "error": "Valid email likho"}, 400)
                if len(password) < 6:
                    return self.send_json({"ok": False, "error": "Password kam az kam 6 characters"}, 400)
                uid = uuid.uuid4().hex
                try:
                    with db() as conn:
                        conn.execute(
                            "INSERT INTO users VALUES (?,?,?,?,?,?)",
                            (uid, name or "Creator", email, hash_password(password), "free", now()),
                        )
                except sqlite3.IntegrityError:
                    return self.send_json({"ok": False, "error": "Ye email pehle se registered hai"}, 409)
                with db() as conn:
                    user = conn.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                return self.send_json({"ok": True, "token": self.new_session(uid), "user": public_user(user)}, 201)

            if path == "/api/auth/login":
                email = str(data.get("email", "")).strip().lower()
                password = str(data.get("password", ""))
                with db() as conn:
                    user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
                if not user or not check_password(password, user["password_hash"]):
                    return self.send_json({"ok": False, "error": "Email ya password ghalat hai"}, 401)
                return self.send_json({"ok": True, "token": self.new_session(user["id"]), "user": public_user(user)})

            if path == "/api/auth/logout":
                auth = self.headers.get("Authorization", "")
                if auth.startswith("Bearer "):
                    with db() as conn:
                        conn.execute("DELETE FROM sessions WHERE token_hash=?", (token_hash(auth[7:].strip()),))
                return self.send_json({"ok": True})

            if path == "/api/tasks":
                user = self.require_user()
                if not user:
                    return
                title = str(data.get("title", "")).strip()
                if not title:
                    return self.send_json({"ok": False, "error": "Task title lazmi hai"}, 400)
                task = {
                    "id": uuid.uuid4().hex, "user_id": user["id"],
                    "agent": str(data.get("agent", "business"))[:40],
                    "type": str(data.get("type", "task"))[:40],
                    "title": title[:200], "details": str(data.get("details", ""))[:2000],
                    "platform": str(data.get("platform", ""))[:40],
                    "scheduled_for": str(data.get("scheduled_for", ""))[:60],
                    "status": "scheduled" if data.get("scheduled_for") else "queued",
                    "created_at": now(), "updated_at": now(),
                }
                with db() as conn:
                    conn.execute(
                        "INSERT INTO tasks VALUES (:id,:user_id,:agent,:type,:title,:details,:platform,:scheduled_for,:status,:created_at,:updated_at)",
                        task,
                    )
                return self.send_json({"ok": True, "task": task}, 201)

            if path == "/api/subscribe":
                user = self.require_user()
                if not user:
                    return
                plan = str(data.get("plan", "free"))
                if plan not in {p["id"] for p in PLANS}:
                    return self.send_json({"ok": False, "error": "Unknown plan"}, 400)
                with db() as conn:
                    conn.execute("UPDATE users SET plan=? WHERE id=?", (plan, user["id"]))
                return self.send_json({"ok": True, "plan": plan, "note": "Demo only - no real payment was processed"})

            if path == "/api/voice/command":
                user = self.require_user()
                if not user:
                    return
                text = str(data.get("text", "")).strip()
                if not text:
                    return self.send_json({"ok": False, "error": "Command khali hai"}, 400)
                lowered = text.lower()
                agent = "business"
                for key in ("video", "youtube", "instagram", "facebook", "tiktok", "schedule"):
                    if key in lowered:
                        agent = {"instagram": "social", "facebook": "social", "tiktok": "social", "schedule": "social"}.get(key, key)
                        break
                task_id = uuid.uuid4().hex
                with db() as conn:
                    conn.execute(
                        "INSERT INTO tasks VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                        (task_id, user["id"], agent, "voice", text[:200], "Voice command se bana", "", "", "queued", now(), now()),
                    )
                return self.send_json({"ok": True, "reply": f"Done. {agent} agent ko task de diya hai.", "task_id": task_id})

            return self.send_json({"ok": False, "error": "Not found"}, 404)
        except (ValueError, json.JSONDecodeError) as exc:
            return self.send_json({"ok": False, "error": f"Bad request: {exc}"}, 400)
        except Exception as exc:
            return self.send_json({"ok": False, "error": str(exc)}, 500)

    def do_PATCH(self):
        path = urlparse(self.path).path
        try:
            user = self.require_user()
            if not user:
                return
            m = re.match(r"^/api/tasks/([a-f0-9]+)$", path)
            if not m:
                return self.send_json({"ok": False, "error": "Not found"}, 404)
            data = self.read_json()
            status = str(data.get("status", ""))
            if status not in {"queued", "scheduled", "running", "done", "failed"}:
                return self.send_json({"ok": False, "error": "Invalid status"}, 400)
            with db() as conn:
                cur = conn.execute(
                    "UPDATE tasks SET status=?, updated_at=? WHERE id=? AND user_id=?",
                    (status, now(), m.group(1), user["id"]),
                )
            if cur.rowcount == 0:
                return self.send_json({"ok": False, "error": "Task not found"}, 404)
            return self.send_json({"ok": True, "id": m.group(1), "status": status})
        except Exception as exc:
            return self.send_json({"ok": False, "error": str(exc)}, 500)

    def do_DELETE(self):
        path = urlparse(self.path).path
        user = self.require_user()
        if not user:
            return
        m = re.match(r"^/api/tasks/([a-f0-9]+)$", path)
        if not m:
            return self.send_json({"ok": False, "error": "Not found"}, 404)
        with db() as conn:
            cur = conn.execute("DELETE FROM tasks WHERE id=? AND user_id=?", (m.group(1), user["id"]))
        if cur.rowcount == 0:
            return self.send_json({"ok": False, "error": "Task not found"}, 404)
        return self.send_json({"ok": True, "deleted": m.group(1)})


if __name__ == "__main__":
    init_db()
    print(f"Vidalio AI MVP: http://localhost:{PORT}  (demo login: demo@vidalio.ai / demo1234)")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
